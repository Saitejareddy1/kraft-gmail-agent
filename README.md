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

> *Add your screenshots to `assets/hero.png` and `assets/kanban.png` (or remove this section until ready).*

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
