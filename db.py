import sqlite3
import re
from datetime import datetime, timezone

DB_PATH = "agent_state.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    # Core emails table (compatible with existing agent_state.db)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS emails (
            message_id TEXT PRIMARY KEY,
            thread_id TEXT,
            sender TEXT,
            subject TEXT,
            snippet TEXT,
            body TEXT,
            priority TEXT DEFAULT 'Medium',
            category TEXT DEFAULT 'General',
            summary TEXT,
            draft_reply TEXT,
            status TEXT DEFAULT 'Unread',
            notion_page_id TEXT,
            snooze_until TEXT,
            received_at TEXT
        )
    """)

    # Card 5: Self-learning sender ignore tracker
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sender_stats (
            sender_email TEXT PRIMARY KEY,
            ignore_count INTEGER DEFAULT 0,
            engage_count INTEGER DEFAULT 0,
            auto_ignored INTEGER DEFAULT 0,
            last_updated TEXT
        )
    """)

    # Card 6: Live Settings Drawer storage
    cur.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # Default settings if not set yet
    defaults = {
        "poll_interval": "600",
        "max_results": "5",
        "auto_ignore_threshold": "3",
        "windows_notifications": "true",
    }
    for k, v in defaults.items():
        cur.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)", (k, v)
        )

    conn.commit()
    conn.close()


def extract_email(sender: str) -> str:
    if not sender:
        return ""
    match = re.search(r"<([^>]+)>", sender)
    return (match.group(1) if match else sender).strip().lower()


def get_email(message_id: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM emails WHERE message_id = ?", (message_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_emails(limit: int = 100):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM emails ORDER BY rowid DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_draft(message_id: str, draft: str):
    conn = get_conn()
    conn.execute(
        "UPDATE emails SET draft_reply = ?, status = 'Drafted' WHERE message_id = ?",
        (draft, message_id),
    )
    conn.commit()
    conn.close()


def update_status(message_id: str, status: str, snooze_until: str = None):
    conn = get_conn()
    if snooze_until is not None:
        conn.execute(
            "UPDATE emails SET status = ?, snooze_until = ? WHERE message_id = ?",
            (status, snooze_until, message_id),
        )
    else:
        conn.execute(
            "UPDATE emails SET status = ? WHERE message_id = ?",
            (status, message_id),
        )
    conn.commit()
    conn.close()


# --- Card 5: Self-Learning Ignore Helpers ---

def get_auto_ignore_threshold() -> int:
    val = get_setting("auto_ignore_threshold", "3")
    try:
        return max(1, int(val))
    except ValueError:
        return 3


def record_sender_ignore(sender: str) -> dict:
    email_addr = extract_email(sender)
    if not email_addr:
        return {}
    threshold = get_auto_ignore_threshold()
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    row = conn.execute(
        "SELECT ignore_count, engage_count FROM sender_stats WHERE sender_email = ?",
        (email_addr,),
    ).fetchone()
    ignore_count = (row["ignore_count"] if row else 0) + 1
    engage_count = row["engage_count"] if row else 0
    auto_ignored = 1 if ignore_count >= threshold else 0

    conn.execute(
        """
        INSERT INTO sender_stats (sender_email, ignore_count, engage_count, auto_ignored, last_updated)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(sender_email) DO UPDATE SET
            ignore_count = excluded.ignore_count,
            auto_ignored = excluded.auto_ignored,
            last_updated = excluded.last_updated
        """,
        (email_addr, ignore_count, engage_count, auto_ignored, now),
    )
    conn.commit()
    conn.close()
    return {
        "sender_email": email_addr,
        "ignore_count": ignore_count,
        "auto_ignored": bool(auto_ignored),
    }


def record_sender_engage(sender: str):
    """If you reply to or un-ignore a sender, reset their ignore streak."""
    email_addr = extract_email(sender)
    if not email_addr:
        return
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    conn.execute(
        """
        INSERT INTO sender_stats (sender_email, ignore_count, engage_count, auto_ignored, last_updated)
        VALUES (?, 0, 1, 0, ?)
        ON CONFLICT(sender_email) DO UPDATE SET
            ignore_count = 0,
            engage_count = engage_count + 1,
            auto_ignored = 0,
            last_updated = excluded.last_updated
        """,
        (email_addr, now),
    )
    conn.commit()
    conn.close()


def is_sender_auto_ignored(sender: str) -> bool:
    email_addr = extract_email(sender)
    if not email_addr:
        return False
    conn = get_conn()
    row = conn.execute(
        "SELECT auto_ignored FROM sender_stats WHERE sender_email = ?",
        (email_addr,),
    ).fetchone()
    conn.close()
    return bool(row and row["auto_ignored"] == 1)


def get_learned_senders():
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM sender_stats ORDER BY auto_ignored DESC, ignore_count DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def reset_sender_ignore(sender_email: str):
    conn = get_conn()
    conn.execute(
        "UPDATE sender_stats SET ignore_count = 0, auto_ignored = 0 WHERE sender_email = ?",
        (sender_email.strip().lower(),),
    )
    conn.commit()
    conn.close()


# --- Card 6: Settings Helpers ---

def get_setting(key: str, default: str = "") -> str:
    conn = get_conn()
    row = conn.execute(
        "SELECT value FROM app_settings WHERE key = ?", (key,)
    ).fetchone()
    conn.close()
    return row["value"] if row else default


def get_all_settings() -> dict:
    conn = get_conn()
    rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def save_settings(settings: dict):
    conn = get_conn()
    for k, v in settings.items():
        conn.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (str(k), str(v)),
        )
    conn.commit()
    conn.close()