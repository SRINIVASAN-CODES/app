# PRD — AI-Powered Article Generator & User Interaction Analysis

## Original problem statement
Build a free, local website for students, bloggers and content writers to generate
real-world articles with AI (Claude), save them in a database, edit/download, and
analyze user interactions with charts. User strictly required Flask + MySQL +
Bootstrap and wants to run on their laptop only (not deployed).

## User personas
- **Students / bloggers / content writers** — Need fast, free article generation and
  insight into how their work is consumed.

## Tech stack (locked, per user)
- **Backend**: Python 3.9+, Flask 3, SQLAlchemy, PyMySQL
- **Database**: MySQL 8+
- **Frontend**: Server-rendered Jinja2 + Bootstrap 5 + Chart.js + jsPDF
- **AI**: Anthropic Claude Sonnet 4.5 (`claude-sonnet-4-5-20250929`) via `anthropic` Python SDK
- **Auth**: Flask-Login sessions, bcrypt-style hashing via Werkzeug

## Core modules (all implemented)
1. **Auth** — register, login, logout, forgot-password (on-screen reset token, no email service).
2. **AI Article Generator** — enter topic, choose article type (10 types), generate + regenerate + edit.
3. **Article Management** — save, update, delete, search, archive/unarchive, download as PDF (jsPDF).
4. **User Interaction Analysis** — tracks articles created, downloads, reading time per article,
   top searched topics, generation history, count-by-category. Displayed with **bar**, **pie/doughnut**,
   and **line** charts (Chart.js).
5. **Dashboard & System Management** — overview stats, recent articles, all-articles view with
   archive/delete, analytics dashboard, activity logs.

## What's been implemented (Feb 2026)
- Complete Flask project at `/app/flask_article_app/`
- 8 backend files: `app.py`, `config.py`, `models.py`, `ai_service.py`, `requirements.txt`,
  `database.sql`, `.env.example`, `README.md`
- 11 templates (base + auth flows + dashboard + generate + articles + view + analytics + logs)
- 1 CSS + 1 JS bundle (custom markdown renderer, jsPDF exporter, reading-time tracker)
- Auto table creation via SQLAlchemy on first run (no manual SQL required)
- 21 end-to-end route tests all passing (auth, CRUD, search, archive, regenerate, analytics, logs)
- Design: warm cream + electric-lime aesthetic with Fraunces (display) + Instrument Sans (body),
  pill buttons, glassy stat cards, no purple/violet gradients

## Prioritized backlog
- **P1**: Rich-text editor (TinyMCE / Quill) for the edit view instead of markdown textarea.
- **P1**: Multi-language article generation (dropdown for output language).
- **P2**: ~~Export analytics as CSV / PDF report.~~ ✅ Done (Feb 2026) — analytics page has "Export as PDF" button that generates a branded multi-page report with totals, all 3 charts (embedded as PNG via `chart.toBase64Image`) and generation history table.
- **P2**: Team workspaces (share/collaborate on articles).
- **P2**: SEO score meter after generation.
- **P2**: Public read-only share links for articles.
