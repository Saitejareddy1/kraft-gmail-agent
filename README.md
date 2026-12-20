# Kraft. — Gmail Agent

A standalone Windows desktop AI command center for **Gmail, Telegram, and Notion** automation. Instead of a traditional inbox list, **Kraft.** organizes your emails into a fast, distraction-free **4-column Kanban Triage Board** with AI summaries, one-click drafting/rewriting, voice dictation, and self-learning auto-ignore rules.

---

## Features

- **Native Desktop App:** Runs in its own borderless window via `pywebview` with system tray integration (`pystray`)—no browser tabs or address bar.
- **Kanban Triage Board:** Emails move through four columns: **Needs Reply**, **Drafted**, **Snoozed**, and **Done**.
- **AI Summaries & Priority Triage:** Uses Gemini AI (`ai_brain.py`) to summarize threads and tag priority (`High`, `Medium`, `Low`).
- **Slide-Over Reply Drawer:** View original email text, jump directly to **Gmail** or **Notion**, edit drafts, and send replies without leaving the board.
- **AI Rewrite & Voice-to-Draft:** One-click rewrite pills (*Shorter, Formal, Friendly, German, English*) plus built-in microphone dictation.
- **Self-Learning Auto-Ignore:** Tracks ignored senders in SQLite and automatically ignores them after your configured threshold (default: `3`).
- **Bulk Actions & Filters:** Filter by priority, search by sender/subject, and bulk-snooze or bulk-ignore selected cards.
- **Settings Drawer & Live Logs:** Adjust poll interval, max emails per check, auto-ignore threshold, and Windows toast notifications on the fly, with a collapsible live activity log.
- **Multi-Service Sync:** Connects Gmail (`google_services.py`), Notion (`notion_sync.py`), and Telegram (`bot.py`).

---

## Tech Stack

- **Backend:** Python, Flask, SQLite
- **Desktop & Tray:** `pywebview`, `pystray`, Pillow
- **Frontend:** Vanilla HTML/CSS/JS (custom **Kraft.** white/orange/black theme)
- **Integrations:** Gmail API, Google Gemini API, Notion API, Telegram Bot API

---

## Project Structure

```text
kraft-gmail-agent/
├── tray_app.py          # Native desktop window (pywebview) + system tray launcher
├── server.py            # Flask backend API & agent controller
├── dashboard.html       # Kraft. Kanban Triage Board UI
├── bot.py               # Background polling & Telegram bot integration
├── ai_brain.py          # Gemini AI summarization, priority & draft rewriting
├── google_services.py   # Gmail API authentication, fetch, and send helpers
├── notion_sync.py       # Notion database sync
├── setup_notion.py      # One-time Notion database setup script
├── db.py                # SQLite state management & self-learning ignore rules
├── start_app.bat        # Windows one-click launcher
├── env.example          # Environment variable template
└── requirements.txt     # Python dependencies


## Architecture

```mermaid
flowchart LR
    G[Gmail API] --> B[bot.py]
    B --> AI[ai_brain.py<br/>Gemini AI]
    AI --> DB[(SQLite<br/>agent_state.db)]
    B --> N[notion_sync.py]
    B --> T[Telegram Bot]
    DB --> S[server.py<br/>Flask API]
    S --> UI[dashboard.html<br/>Kanban UI]
    UI --> APP[tray_app.py<br/>pywebview + pystray]
