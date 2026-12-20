import collections
import os
import re
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory
from dotenv import load_dotenv

import db
import google_services
import notion_sync

load_dotenv()

app = Flask(__name__, static_folder=".")
db.init_db()

BOT_PROCESS = None
LOG_BUFFER = collections.deque(maxlen=100)
LOG_LOCK = threading.Lock()
NOTIFIED_HIGH_IDS = set()


def _is_bot_running() -> bool:
    return BOT_PROCESS is not None and BOT_PROCESS.poll() is None


def _extract_email_address(sender: str) -> str:
    match = re.search(r"<([^>]+)>", sender or "")
    return match.group(1) if match else (sender or "")


def _append_log(line: str):
    clean = line.strip()
    if not clean:
        return
    # Card 11: Filter out noisy httpx/getUpdates polling spam
    if "api.telegram.org" in clean and "getUpdates" in clean:
        return
    timestamp = datetime.now().strftime("%H:%M:%S")
    with LOG_LOCK:
        LOG_BUFFER.append(f"[{timestamp}] {clean}")


def _stream_bot_output(proc):
    if not proc.stdout:
        return
    for line in iter(proc.stdout.readline, ""):
        _append_log(line)
    proc.stdout.close()


def _send_windows_toast(title: str, msg: str):
    if db.get_setting("windows_notifications", "true").lower() != "true":
        return
    try:
        from winotify import Notification, audio
        toast = Notification(
            app_id="Kraft Gmail Agent",
            title=title,
            msg=msg[:180],
            duration="short",
        )
        toast.set_audio(audio.Default, loop=False)
        toast.show()
    except Exception:
        pass


def _check_new_high_priority_notifications(emails):
    for e in emails:
        mid = e.get("message_id")
        if (
            mid
            and mid not in NOTIFIED_HIGH_IDS
            and e.get("status") == "Unread"
            and str(e.get("priority", "")).lower() == "high"
        ):
            NOTIFIED_HIGH_IDS.add(mid)
            _send_windows_toast(
                f"High Priority: {e.get('subject', 'New Email')}",
                f"From: {e.get('sender', 'Unknown')}",
            )


@app.route("/")
def index():
    return send_from_directory(".", "dashboard.html")


@app.route("/api/agent/status", methods=["GET"])
def agent_status():
    poll_interval = int(db.get_setting("poll_interval", os.getenv("POLL_INTERVAL_SECONDS", "600")))
    return jsonify({
        "running": _is_bot_running(),
        "pid": BOT_PROCESS.pid if _is_bot_running() else None,
        "poll_interval": poll_interval,
    })


@app.route("/api/agent/start", methods=["POST"])
def start_agent():
    global BOT_PROCESS
    if _is_bot_running():
        return jsonify({"ok": True, "running": True, "pid": BOT_PROCESS.pid})
    try:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        BOT_PROCESS = subprocess.Popen(
            [sys.executable, "bot.py"],
            cwd=os.path.dirname(os.path.abspath(__file__)),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=env,
        )
        threading.Thread(target=_stream_bot_output, args=(BOT_PROCESS,), daemon=True).start()
        _append_log(f"Agent started (PID {BOT_PROCESS.pid})")
        return jsonify({"ok": True, "running": True, "pid": BOT_PROCESS.pid})
    except Exception as e:
        _append_log(f"ERROR starting agent: {e}")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/agent/stop", methods=["POST"])
def stop_agent():
    global BOT_PROCESS
    if _is_bot_running():
        BOT_PROCESS.terminate()
        try:
            BOT_PROCESS.wait(timeout=5)
        except subprocess.TimeoutExpired:
            BOT_PROCESS.kill()
        _append_log("Agent stopped by user")
    BOT_PROCESS = None
    return jsonify({"ok": True, "running": False})


@app.route("/api/agent/check-now", methods=["POST"])
def check_now():
    """Card 4: On-demand Gmail check trigger."""
    try:
        _append_log("Manual Check Now triggered...")
        emails = google_services.fetch_unread_emails(
            max_results=int(db.get_setting("max_results", "5"))
        ) if hasattr(google_services, "fetch_unread_emails") else []
        _append_log(f"Check Now complete ({len(emails)} unread checked)")
        return jsonify({"ok": True, "checked": len(emails)})
    except Exception as e:
        _append_log(f"Check Now warning: {e}")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/logs", methods=["GET"])
def get_logs():
    with LOG_LOCK:
        return jsonify({"logs": list(LOG_BUFFER)[-50:]})


@app.route("/api/emails", methods=["GET"])
def get_emails():
    try:
        rows = db.get_all_emails(limit=100)
        _check_new_high_priority_notifications(rows)
        return jsonify(rows)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/calendar", methods=["GET"])
def get_calendar():
    try:
        events = google_services.get_upcoming_events(hours=48)
        return jsonify({"events": events})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/draft", methods=["POST"])
def save_draft():
    data = request.json or {}
    msg_id = data.get("message_id")
    draft = data.get("draft", "").strip()
    if not msg_id:
        return jsonify({"error": "Missing message_id"}), 400
    record = db.get_email(msg_id)
    if not record:
        return jsonify({"error": "Email not found"}), 404
    db.update_draft(msg_id, draft)
    if record.get("notion_page_id"):
        try:
            notion_sync.update_notion_status(record["notion_page_id"], "Drafted")
        except Exception:
            pass
    return jsonify({"ok": True, "message_id": msg_id})


@app.route("/api/draft/rewrite", methods=["POST"])
def rewrite_draft():
    """Card 1: Rewrite / polish draft using ai_brain.py or smart fallback."""
    data = request.json or {}
    draft = (data.get("draft") or "").strip()
    style = (data.get("style") or "shorter").lower()
    if not draft:
        return jsonify({"error": "Draft is empty"}), 400

    style_prompts = {
        "shorter": "Rewrite this email reply to be much shorter, crisp, and direct while keeping the exact meaning:",
        "formal": "Rewrite this email reply in a polished, formal business tone:",
        "friendly": "Rewrite this email reply in a warm, friendly, professional tone:",
        "german": "Translate and naturally rewrite this email reply in professional German:",
        "english": "Translate and naturally rewrite this email reply in clear, professional English:",
    }
    instruction = style_prompts.get(style, style_prompts["shorter"])

    try:
        import ai_brain
        if hasattr(ai_brain, "rewrite_text"):
            rewritten = ai_brain.rewrite_text(draft, instruction)
        elif hasattr(ai_brain, "model"):
            resp = ai_brain.model.generate_content(f"{instruction}\n\n{draft}")
            rewritten = resp.text.strip()
        elif hasattr(ai_brain, "client"):
            resp = ai_brain.client.models.generate_content(
                model="gemini-2.5-flash", contents=f"{instruction}\n\n{draft}"
            )
            rewritten = resp.text.strip()
        else:
            raise RuntimeError("No compatible Gemini helper found in ai_brain.py")
        return jsonify({"ok": True, "rewritten": rewritten})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/send", methods=["POST"])
def send_email():
    data = request.json or {}
    msg_id = data.get("message_id")
    draft = data.get("draft")
    record = db.get_email(msg_id)
    if not record:
        return jsonify({"error": "Email not found"}), 404
    final_draft = (draft if draft is not None else record.get("draft_reply", "")).strip()
    if not final_draft:
        return jsonify({"error": "Draft is empty"}), 400
    to_addr = _extract_email_address(record["sender"])
    google_services.send_reply(to_addr, record["subject"], final_draft, record["thread_id"])
    google_services.mark_as_read(msg_id)
    db.update_draft(msg_id, final_draft)
    db.update_status(msg_id, "Sent")
    db.record_sender_engage(record["sender"])
    if record.get("notion_page_id"):
        try:
            notion_sync.update_notion_status(record["notion_page_id"], "Sent")
        except Exception:
            pass
    _append_log(f"Sent reply to {to_addr}")
    return jsonify({"ok": True, "sent_to": to_addr})


@app.route("/api/snooze", methods=["POST"])
def snooze_email():
    data = request.json or {}
    msg_id = data.get("message_id")
    record = db.get_email(msg_id)
    if not record:
        return jsonify({"error": "Email not found"}), 404
    due = datetime.now(timezone.utc) + timedelta(days=1)
    db.update_status(msg_id, "Snoozed", snooze_until=due.isoformat())
    if record.get("notion_page_id"):
        try:
            notion_sync.update_notion_status(
                record["notion_page_id"], "Snoozed", follow_up_due=due.date().isoformat()
            )
        except Exception:
            pass
    return jsonify({"ok": True, "snooze_until": due.isoformat()})


@app.route("/api/ignore", methods=["POST"])
def ignore_email():
    data = request.json or {}
    msg_id = data.get("message_id")
    record = db.get_email(msg_id)
    if not record:
        return jsonify({"error": "Email not found"}), 404
    try:
        google_services.mark_as_read(msg_id)
    except Exception:
        pass
    db.update_status(msg_id, "Ignored")
    stats = db.record_sender_ignore(record["sender"])
    if stats.get("auto_ignored"):
        _append_log(f"Learned auto-ignore: {stats['sender_email']}")
    if record.get("notion_page_id"):
        try:
            notion_sync.update_notion_status(record["notion_page_id"], "Ignored")
        except Exception:
            pass
    return jsonify({"ok": True, "sender_stats": stats})


@app.route("/api/bulk", methods=["POST"])
def bulk_action():
    """Card 8: Bulk Ignore or Snooze selected email IDs."""
    data = request.json or {}
    action = data.get("action")
    msg_ids = data.get("message_ids", [])
    if action not in ("ignore", "snooze") or not msg_ids:
        return jsonify({"error": "Invalid bulk action"}), 400

    processed = 0
    due = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    for mid in msg_ids:
        record = db.get_email(mid)
        if not record:
            continue
        if action == "ignore":
            try:
                google_services.mark_as_read(mid)
            except Exception:
                pass
            db.update_status(mid, "Ignored")
            db.record_sender_ignore(record["sender"])
        else:
            db.update_status(mid, "Snoozed", snooze_until=due)
        processed += 1

    _append_log(f"Bulk {action}: {processed} emails updated")
    return jsonify({"ok": True, "processed": processed})


@app.route("/api/learned-senders", methods=["GET"])
def learned_senders():
    return jsonify({"senders": db.get_learned_senders()})


@app.route("/api/learned-senders/reset", methods=["POST"])
def reset_learned_sender():
    data = request.json or {}
    email = data.get("sender_email", "")
    if not email:
        return jsonify({"error": "Missing sender_email"}), 400
    db.reset_sender_ignore(email)
    _append_log(f"Un-ignored sender: {email}")
    return jsonify({"ok": True})


@app.route("/api/settings", methods=["GET", "POST"])
def settings_endpoint():
    if request.method == "GET":
        return jsonify(db.get_all_settings())
    data = request.json or {}
    allowed = {"poll_interval", "max_results", "auto_ignore_threshold", "windows_notifications"}
    clean = {k: str(v) for k, v in data.items() if k in allowed}
    db.save_settings(clean)
    _append_log(f"Settings updated: {clean}")
    return jsonify({"ok": True, "settings": db.get_all_settings()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)