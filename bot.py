import logging
import os
import re
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import ai_brain
import db
import google_services
import notion_sync

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ALLOWED_USER_ID = int(os.getenv("ALLOWED_USER_ID", "0"))
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL_SECONDS", "600"))  # 10 minutes

# Tracks which email the user is currently replying to via voice/text
ACTIVE_REPLY_MAP: dict[int, str] = {}


def _is_authorized(user_id: int) -> bool:
    return user_id == ALLOWED_USER_ID


def _extract_email_address(sender: str) -> str:
    match = re.search(r"<([^>]+)>", sender)
    return match.group(1) if match else sender


def _build_keyboard(message_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Send Draft", callback_data=f"send:{message_id}"),
                InlineKeyboardButton("Edit (Voice/Text)", callback_data=f"edit:{message_id}"),
            ],
            [
                InlineKeyboardButton("Snooze 1d", callback_data=f"snooze:{message_id}"),
                InlineKeyboardButton("Ignore", callback_data=f"ignore:{message_id}"),
            ],
        ]
    )


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authorized(update.effective_user.id):
        return
    await update.message.reply_text(
        "Gmail-Telegram-Notion Agent is live!\n"
        f"Polling Gmail every {POLL_INTERVAL}s ({POLL_INTERVAL // 60} min).\n\n"
        "Commands:\n"
        "/check - Check unread emails right now\n"
        "/calendar - View upcoming 48h calendar events"
    )


async def calendar_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authorized(update.effective_user.id):
        return
    events = google_services.get_upcoming_events(hours=48)
    await update.message.reply_text(f"Upcoming 48h:\n{events}")


async def process_and_notify(context: ContextTypes.DEFAULT_TYPE):
    try:
        emails = google_services.fetch_unread_emails(max_results=5)
        calendar_ctx = google_services.get_upcoming_events(hours=48)

        for em in emails:
            msg_id = em["message_id"]
            if db.is_processed(msg_id):
                continue

            analysis = ai_brain.analyze_email(
                sender=em["sender"],
                subject=em["subject"],
                body=em["body"],
                calendar_context=calendar_ctx,
            )

            priority = analysis.get("priority", "Medium")
            summary = analysis.get("summary", "")
            action = analysis.get("action", "Review")
            draft = analysis.get("draft_reply", "")

            notion_page_id = None
            try:
                notion_page_id = notion_sync.log_email_to_notion(
                    subject=em["subject"],
                    sender=em["sender"],
                    priority=priority,
                    status="Unread",
                    summary=summary,
                    action=action,
                    thread_id=em["thread_id"],
                    message_id=msg_id,
                )
            except Exception as e:
                logger.warning(f"Notion sync failed: {e}")

            db.save_email(
                message_id=msg_id,
                thread_id=em["thread_id"],
                sender=em["sender"],
                subject=em["subject"],
                priority=priority,
                summary=summary,
                action=action,
                draft_reply=draft,
                status="Unread",
                notion_page_id=notion_page_id,
            )

            text = (
                f"[{priority}] {em['subject']}\n"
                f"From: {em['sender']}\n\n"
                f"Summary: {summary}\n"
                f"Action: {action}\n"
            )
            if draft:
                text += f"\nDraft Reply:\n{draft}"

            await context.bot.send_message(
                chat_id=ALLOWED_USER_ID,
                text=text[:4000],
                reply_markup=_build_keyboard(msg_id),
            )

        # Remind snoozed emails that are due
        for row in db.get_due_snoozed():
            await context.bot.send_message(
                chat_id=ALLOWED_USER_ID,
                text=f"Snooze Reminder:\n{row['subject']}\nFrom: {row['sender']}\n\n{row['summary']}",
                reply_markup=_build_keyboard(row["message_id"]),
            )
            db.update_status(row["message_id"], "Unread", snooze_until=None)

    except Exception as e:
        logger.error(f"Polling error: {e}")


async def check_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authorized(update.effective_user.id):
        return
    await update.message.reply_text("Checking unread emails...")
    await process_and_notify(context)


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not _is_authorized(query.from_user.id):
        await query.answer()
        return

    await query.answer()
    action, msg_id = query.data.split(":", 1)
    record = db.get_email(msg_id)
    if not record:
        await query.edit_message_text("Email record not found in local database.")
        return

    if action == "send":
        draft = record.get("draft_reply")
        if not draft:
            await query.message.reply_text("No draft available. Tap 'Edit (Voice/Text)' to create one.")
            return
        to_addr = _extract_email_address(record["sender"])
        google_services.send_reply(to_addr, record["subject"], draft, record["thread_id"])
        google_services.mark_as_read(msg_id)
        db.update_status(msg_id, "Sent")
        if record.get("notion_page_id"):
            notion_sync.update_notion_status(record["notion_page_id"], "Sent")
        await query.edit_message_text(f"Sent reply to {to_addr}!\nSubject: {record['subject']}")

    elif action == "edit":
        ACTIVE_REPLY_MAP[query.from_user.id] = msg_id
        await query.message.reply_text(
            f"Send a voice note or text message with your reply instructions for:\n{record['subject']}"
        )

    elif action == "snooze":
        due = datetime.now(timezone.utc) + timedelta(days=1)
        db.update_status(msg_id, "Snoozed", snooze_until=due.isoformat())
        if record.get("notion_page_id"):
            notion_sync.update_notion_status(
                record["notion_page_id"], "Snoozed", follow_up_due=due.date().isoformat()
            )
        await query.edit_message_text(f"Snoozed for 24h: {record['subject']}")

    elif action == "ignore":
        google_services.mark_as_read(msg_id)
        db.update_status(msg_id, "Ignored")
        if record.get("notion_page_id"):
            notion_sync.update_notion_status(record["notion_page_id"], "Ignored")
        await query.edit_message_text(f"Ignored & marked read: {record['subject']}")


async def voice_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authorized(update.effective_user.id):
        return
    msg_id = ACTIVE_REPLY_MAP.get(update.effective_user.id)
    if not msg_id:
        await update.message.reply_text("Tap 'Edit (Voice/Text)' on an email first.")
        return

    record = db.get_email(msg_id)
    voice_file = await update.message.voice.get_file()
    audio_bytes = await voice_file.download_as_bytearray()

    draft = ai_brain.draft_from_voice(bytes(audio_bytes), "audio/ogg", record)
    db.update_draft(msg_id, draft)
    if record and record.get("notion_page_id"):
        notion_sync.update_notion_status(record["notion_page_id"], "Drafted")

    await update.message.reply_text(
        f"Updated Draft for '{record['subject']}':\n\n{draft}",
        reply_markup=_build_keyboard(msg_id),
    )


async def text_reply_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_authorized(update.effective_user.id):
        return
    msg_id = ACTIVE_REPLY_MAP.get(update.effective_user.id)
    if not msg_id:
        return

    record = db.get_email(msg_id)
    draft = update.message.text.strip()
    db.update_draft(msg_id, draft)
    if record and record.get("notion_page_id"):
        notion_sync.update_notion_status(record["notion_page_id"], "Drafted")

    await update.message.reply_text(
        f"Updated Draft for '{record['subject']}':\n\n{draft}",
        reply_markup=_build_keyboard(msg_id),
    )


def main():
    db.init_db()
    # Trigger Google OAuth on startup so token.json is ready
    google_services.get_google_creds()

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("check", check_cmd))
    app.add_handler(CommandHandler("calendar", calendar_cmd))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.VOICE, voice_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_reply_handler))

    app.job_queue.run_repeating(process_and_notify, interval=POLL_INTERVAL, first=5)

    logger.info(f"Starting Gmail-Telegram-Notion agent (polling every {POLL_INTERVAL}s)...")
    app.run_polling()


if __name__ == "__main__":
    main()