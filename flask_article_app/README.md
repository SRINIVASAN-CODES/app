# AI-Powered Article Generator & User Interaction Analysis

A **fully free, local-first** web app that lets students, bloggers, and content writers
generate real-world articles using **Claude Sonnet 4.5**, save them to a **MySQL** database,
edit and download as PDF, and analyze reading interactions with **beautiful charts**.

Tech stack: **Python · Flask · MySQL · Bootstrap 5 · Chart.js · jsPDF · Anthropic Claude**

---

## Features (5 Modules)

1. **User Authentication** — Register, login, logout, forgot password (on-screen reset token).
2. **AI Article Generator** — Enter topic + article type, generate/regenerate/edit articles.
3. **Article Management** — Save, update, delete, search, archive, download as PDF.
4. **User Interaction Analysis** — Tracks generations, downloads, reading time, top searches, category counts; visualized with bar & pie charts.
5. **Dashboard & System Management** — View all articles, statistics, manage saved articles, activity logs.

---

## Prerequisites

- **Python 3.9+** — https://www.python.org/downloads/
- **MySQL 8.0+** — https://dev.mysql.com/downloads/mysql/
  - Or use **XAMPP** / **WAMP** / **MAMP** which include MySQL.
- An **Anthropic API key** — sign up at https://console.anthropic.com/ (free credits available for new accounts).

---

## Setup (one-time)

### 1. Extract the project

Unzip / copy the `flask_article_app` folder somewhere on your laptop.

### 2. Create a Python virtual environment

Open a terminal in the `flask_article_app` folder and run:

**Windows (Command Prompt):**
```bat
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create the MySQL database

Log into MySQL (via MySQL Workbench, phpMyAdmin, or CLI) and run:

```sql
CREATE DATABASE ai_article_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

> The Flask app auto-creates all tables on first run. You do **not** need to run `database.sql` manually
> unless you want to inspect the schema.

### 5. Configure environment variables

Copy `.env.example` to `.env`:

**Windows:**
```bat
copy .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` in any editor and fill in:

```
SECRET_KEY=any-long-random-string
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DB=ai_article_db
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxxxxxxxxxxx
```

---

## Run the app

```bash
python app.py
```

Open your browser at: **http://127.0.0.1:5000**

Register a new account and start generating articles.

---

## Project structure

```
flask_article_app/
├── app.py               # Main Flask application + routes
├── config.py            # Config loaded from .env
├── models.py            # SQLAlchemy models
├── ai_service.py        # Claude Sonnet 4.5 integration
├── requirements.txt     # Python dependencies
├── database.sql         # (Optional) manual MySQL schema
├── .env.example         # Environment variable template
├── templates/           # Jinja2 HTML templates (Bootstrap 5)
│   ├── base.html
│   ├── login.html / register.html / forgot.html / reset.html
│   ├── dashboard.html
│   ├── generate.html
│   ├── articles.html / article_view.html
│   ├── analytics.html
│   └── logs.html
└── static/
    ├── css/style.css
    └── js/app.js
```

---

## Notes

- **PDF download** works offline via jsPDF (bundled via CDN).
- **Analytics charts** use Chart.js (Bar + Pie + Line via CDN).
- **Reading time** is tracked automatically when you open an article page.
- **Forgot password** is fully offline: after submitting your email, the reset link + token
  are shown right on the screen (no email service needed).
- All data stays on **your machine** in your **local MySQL** database.

---

## Troubleshooting

**`Access denied for user 'root'@'localhost'`** — Wrong MySQL password. Fix in `.env`.

**`Unknown database 'ai_article_db'`** — Run the `CREATE DATABASE` step above.

**`ModuleNotFoundError`** — Activate your virtualenv, then `pip install -r requirements.txt`.

**Article generation fails with `ANTHROPIC_API_KEY is not set`** — Add your key to `.env` and restart.

**Port 5000 in use** — Edit the last line of `app.py` and change `port=5000` to e.g. `port=5050`.

**Upgrading an existing database** — This release added a `is_favorite` column to the `articles` table.
The app will attempt to add it automatically on startup. If for any reason it doesn't, run:
```sql
ALTER TABLE articles ADD COLUMN is_favorite BOOLEAN NOT NULL DEFAULT 0;
```

---

Enjoy! Everything runs 100% on your laptop.
