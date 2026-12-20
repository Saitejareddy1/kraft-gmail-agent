import os
from dotenv import load_dotenv
from notion_client import Client

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID")

notion = Client(auth=NOTION_TOKEN) if NOTION_TOKEN else None


def _truncate(text: str, limit: int = 1900) -> str:
    if not text:
        return ""
    return text[:limit]


def log_email_to_notion(
    subject: str,
    sender: str,
    priority: str,
    status: str,
    summary: str,
    action: str,
    thread_id: str,
    message_id: str,
    follow_up_due: str = None,
) -> str | None:
    if not notion or not NOTION_DATABASE_ID:
        return None

    valid_priorities = {"Urgent", "VIP", "Medium", "Low"}
    valid_statuses = {"Unread", "Drafted", "Sent", "Snoozed", "Ignored"}

    properties = {
        "Subject": {"title": [{"text": {"content": _truncate(subject, 200) or "(No Subject)"}}]},
        "Sender": {"rich_text": [{"text": {"content": _truncate(sender, 200)}}]},
        "Priority": {"select": {"name": priority if priority in valid_priorities else "Medium"}},
        "Status": {"select": {"name": status if status in valid_statuses else "Unread"}},
        "Summary": {"rich_text": [{"text": {"content": _truncate(summary)}}]},
        "Action": {"rich_text": [{"text": {"content": _truncate(action)}}]},
        "Thread ID": {"rich_text": [{"text": {"content": _truncate(thread_id, 200)}}]},
        "Message ID": {"rich_text": [{"text": {"content": _truncate(message_id, 200)}}]},
    }

    if follow_up_due:
        properties["Follow-Up Due"] = {"date": {"start": follow_up_due}}

    page = notion.pages.create(
        parent={"database_id": NOTION_DATABASE_ID},
        properties=properties,
    )
    return page.get("id")


def update_notion_status(page_id: str, status: str, follow_up_due: str = None):
    if not notion or not page_id:
        return

    properties = {"Status": {"select": {"name": status}}}
    if follow_up_due:
        properties["Follow-Up Due"] = {"date": {"start": follow_up_due}}

    notion.pages.update(page_id=page_id, properties=properties)