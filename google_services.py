import base64
import os
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar.events",
]


def get_google_creds() -> Credentials:
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    return creds


def get_gmail_service():
    return build("gmail", "v1", credentials=get_google_creds())


def get_calendar_service():
    return build("calendar", "v3", credentials=get_google_creds())


def _extract_body(payload) -> str:
    if "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain" and "data" in part.get("body", {}):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="ignore")
        for part in payload["parts"]:
            nested = _extract_body(part)
            if nested:
                return nested
    elif "data" in payload.get("body", {}):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="ignore")
    return ""


def fetch_unread_emails(max_results: int = 5) -> list[dict]:
    service = get_gmail_service()
    res = service.users().messages().list(userId="me", q="is:unread in:inbox", maxResults=max_results).execute()
    messages = res.get("messages", [])
    results = []

    for msg in messages:
        detail = service.users().messages().get(userId="me", id=msg["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in detail.get("payload", {}).get("headers", [])}
        body = _extract_body(detail.get("payload", {})) or detail.get("snippet", "")
        results.append(
            {
                "message_id": detail["id"],
                "thread_id": detail["threadId"],
                "sender": headers.get("from", "Unknown"),
                "subject": headers.get("subject", "(No Subject)"),
                "body": body[:4000],
            }
        )
    return results


def send_reply(to_email: str, subject: str, body: str, thread_id: str = None):
    service = get_gmail_service()
    msg = EmailMessage()
    msg.set_content(body)
    msg["To"] = to_email
    msg["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    payload = {"raw": raw}
    if thread_id:
        payload["threadId"] = thread_id

    return service.users().messages().send(userId="me", body=payload).execute()


def mark_as_read(message_id: str):
    service = get_gmail_service()
    service.users().messages().modify(
        userId="me", id=message_id, body={"removeLabelIds": ["UNREAD"]}
    ).execute()


def get_upcoming_events(hours: int = 48) -> str:
    service = get_calendar_service()
    now = datetime.now(timezone.utc)
    end = now + timedelta(hours=hours)
    events_res = (
        service.events()
        .list(
            calendarId="primary",
            timeMin=now.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
            maxResults=10,
        )
        .execute()
    )
    items = events_res.get("items", [])
    if not items:
        return "No upcoming events in the next 48 hours."
    lines = []
    for ev in items:
        start = ev["start"].get("dateTime", ev["start"].get("date", ""))
        lines.append(f"- {start}: {ev.get('summary', 'Busy')}")
    return "\n".join(lines)