# Kraft. — Gmail Agent

![Python](https://img.shields.io/badge/Python-3.10%2B-black?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Backend-Flask-f95700?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-0f0f0f?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-f95700)

A standalone Windows desktop AI command center for **Gmail, Telegram, and Notion** automation. Instead of a traditional inbox list, **Kraft.** organizes your emails into a fast, distraction-free **4-column Kanban Triage Board** with AI summaries, one-click drafting/rewriting, voice dictation, and self-learning auto-ignore rules.

---

## Preview

| Command Center | Kanban Triage Board |
| :---: | :---: |
| ![Kraft Hero Screen](assets/hero.png) | ![Kraft Kanban Board](assets/kanban.png) |

---

## Architecture

```mermaid
flowchart LR
    G[Gmail API] --> B[bot.py<br/>Background Poller]
    B --> AI[ai_brain.py<br/>Gemini AI]
    AI --> DB[(SQLite<br/>agent_state.db)]
    B --> N[notion_sync.py<br/>Notion Database]
    B --> T[Telegram Bot<br/>Alerts & Actions]
    DB --> S[server.py<br/>Flask API]
    S --> UI[dashboard.html<br/>Kraft. Kanban UI]
    UI --> APP[tray_app.py<br/>pywebview + pystray]

    Key FeaturesNative Desktop App: Runs in its own borderless window via pywebview with system tray integration (pystray)—no browser tabs or address bar.4-Column Kanban Triage Board: Emails flow cleanly from Needs Reply → Drafted → Snoozed → Done.AI Summaries & Priority Triage: Uses Gemini AI (ai_brain.py) to summarize threads and tag priority (High, Medium, Low).Slide-Over Reply Drawer: Read original email text, jump directly to Gmail or Notion, edit drafts, and send replies without leaving the board.AI Rewrite & Voice-to-Draft: One-click rewrite pills (Shorter, Formal, Friendly, German, English) plus built-in microphone dictation via Web Speech API.Self-Learning Auto-Ignore: Tracks ignored senders in SQLite and automatically suppresses them after your configured threshold (default: 3).Bulk Actions & Filtering: Search by sender/subject, filter by priority, and bulk-snooze or bulk-ignore selected cards.Live Settings & Activity Logs: Adjust poll interval, max emails per check, auto-ignore threshold, and Windows toast notifications on the fly, with a collapsible live activity log.Multi-Service Sync: Keeps Gmail (google_services.py), Notion (notion_sync.py), and Telegram (bot.py) synchronized in one place.Tech StackLayerTechnologiesBackend & StatePython, Flask, SQLiteDesktop & Traypywebview, pystray, PillowFrontend UIVanilla HTML, CSS, JavaScript (custom Kraft. white/orange/black theme)External APIsGmail API, Google Gemini API, Notion API, Telegram Bot APIProject Structurekraft-gmail-agent/
├── assets/              # Screenshots for README preview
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
├── .env.example         # Environment variable template
├── requirements.txt     # Python dependencies
└── LICENSE              # MIT License
PrerequisitesBefore you start, make sure you have:Windows 10/11 (for pywebview, pystray, and start_app.bat)Python 3.10+ installed and added to PATHA Google Cloud Project with the Gmail API enabled (to download credentials.json)A Google Gemini API Key (from Google AI Studio)(Optional) A Telegram Bot Token (from @BotFather)(Optional) A Notion Integration Token and Database IDComplete Setup & Configuration1. Clone the repositoryBashgit clone [https://github.com/Saitejareddy1/kraft-gmail-agent.git](https://github.com/Saitejareddy1/kraft-gmail-agent.git)
cd kraft-gmail-agent
2. Create a virtual environment & install dependenciesBashpython -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
3. Configure Environment Variables (.env)Copy .env.example (or env.example) to a new file named .env in the project root:Bashcopy .env.example .env
Open .env and fill in your keys:VariableRequiredDefaultDescriptionGEMINI_API_KEYYes—API key from Google AI Studio for email summaries, priority tagging, and draft rewriting.TELEGRAM_BOT_TOKENOptional—Bot token from @BotFather to receive email alerts and quick actions in Telegram.NOTION_API_KEYOptional—Internal integration secret from Notion Developers to sync emails to your workspace.NOTION_DATABASE_IDOptional—The ID of the target Notion database where triaged emails are logged.POLL_INTERVAL_SECONDSOptional600How often the background agent checks Gmail for new messages (in seconds).4. Add Google OAuth Credentials (credentials.json)Go to the Google Cloud Console → APIs & Services → Library and enable the Gmail API.Go to Credentials → Create Credentials → OAuth client ID → select Desktop app.Download the JSON file, rename it to credentials.json, and place it in the root folder (kraft-gmail-agent/credentials.json).On your first run, a browser window will open asking you to sign in and grant Gmail permissions. This automatically generates token.json locally.5. (Optional) Initialize the Notion DatabaseIf you are using Notion sync, run the one-time setup script to prepare your database schema:Bashpython setup_notion.py
6. Launch Kraft.Double-click start_app.bat or run from your activated terminal:Bashpython tray_app.py
Click START AGENT on the hero screen to launch the Kanban Triage Board and begin background polling.Troubleshootingcredentials.json not found: Ensure the file is placed directly in the project root folder (same level as server.py and tray_app.py) and is named exactly credentials.json.Gmail auth error / expired token: Delete token.json and restart the app to re-authenticate via browser.Port already in use / blank window: Make sure no previous instance of tray_app.py or server.py is still running in the Windows system tray or Task Manager.SecurityAll sensitive files (.env, credentials.json, token.json, agent_state.db, and local PDFs) are excluded via .gitignore so API keys, OAuth tokens, and personal email data remain strictly local.LicenseThis project is licensed under the MIT License — see the LICENSE file for details.
