import json
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

client = genai.Client(api_key=GEMINI_API_KEY)


def analyze_email(sender: str, subject: str, body: str, calendar_context: str = "") -> dict:
    prompt = f"""
You are a personal AI email assistant. Analyze the email below and respond ONLY with valid JSON.

Calendar context (next 48h):
{calendar_context}

Email:
From: {sender}
Subject: {subject}
Body:
{body}

Return JSON with these exact keys:
- "priority": one of "Urgent", "VIP", "Medium", "Low"
- "summary": concise 1-2 sentence summary
- "action": recommended next action (e.g. "Reply", "Schedule", "Archive", "None")
- "draft_reply": polite, concise reply draft (empty string if no reply is needed)
"""
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    try:
        return json.loads(response.text)
    except Exception:
        return {
            "priority": "Medium",
            "summary": response.text[:300],
            "action": "Review",
            "draft_reply": "",
        }


def draft_from_voice(audio_bytes: bytes, mime_type: str, email_context: dict = None) -> str:
    instruction = "Transcribe the user's voice instruction and turn it into a clear, polite email reply."
    if email_context:
        instruction += (
            f"\n\nReplying to:\nFrom: {email_context.get('sender')}\n"
            f"Subject: {email_context.get('subject')}\n"
            f"Summary: {email_context.get('summary')}"
        )

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
            instruction,
        ],
    )
    return response.text.strip()