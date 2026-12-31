# KRISHIV ATS Checker

Python (FastAPI) backend, HTML/CSS/JavaScript frontend, SQLite database.

## Folder structure

    krishiv-ats/
    ├── app/                  backend
    │   ├── main.py           starts FastAPI and serves the website
    │   ├── config.py         reads .env
    │   ├── database.py       SQLite tables
    │   ├── auth.py           sign up, login, Google, password reset
    │   ├── scans.py          upload, screening, history
    │   ├── engine.py         scoring rules
    │   ├── extract.py        reads PDF, DOCX and TXT
    │   ├── extras.py         saved job descriptions, shortlist emails
    │   └── mailer.py         sends email
    ├── static/               frontend
    │   ├── index.html
    │   ├── styles.css
    │   ├── app.js            screening screens
    │   ├── auth.js           login screens
    │   └── helpers.js
    ├── tests/test_api.py
    ├── manage.py             make a user a recruiter
    ├── requirements.txt
    └── .env.example

The database file `krishiv.db` is created on first start.

## Run it (Python 3.10 or newer)

Windows (PowerShell):

    cd krishiv-ats
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    copy .env.example .env
    .venv\Scripts\python -m uvicorn app.main:app --reload --port 8080

Mac or Linux:

    cd krishiv-ats
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    cp .env.example .env
    .venv/bin/uvicorn app.main:app --reload --port 8080

Open http://localhost:8080 and sign up.

## Recruiter / HR account

Sign up first, then run (check that the person really owns that email):

    python manage.py make-recruiter hr@company.com

Log in again and choose "Recruiter / HR". Recruiters see and can delete all scans.

## Features added

- Skill synonyms (Postgres = PostgreSQL, ADF = Azure Data Factory). The list is `SKILLS` in `app/engine.py`.
- Scanned PDFs, JPG and PNG are read in the browser (tesseract.js, downloaded when first used; first 5 pages).
- Saved job descriptions.
- Search and filters in Previous Screened Candidates.
- Shortlist emails: approved recruiters only, needs the SMTP settings.

## Google login

1. Google Cloud Console > APIs & Services > Credentials > Create OAuth client ID > Web application.
2. Authorised JavaScript origins: add `http://localhost` and `http://localhost:8080`.
3. Put the client ID in `.env` as `GOOGLE_CLIENT_ID` and restart.

## Password reset

Without SMTP settings the reset link is printed in the terminal (for testing only).
Add the SMTP settings in `.env` to send real emails.

## Going live

Use HTTPS, set `SECURE_COOKIES=1` and `APP_URL=https://your-domain`, run without `--reload`,
and back up `krishiv.db`. It holds personal data, so keep it private.

## Tests

    pip install pytest httpx
    python -m pytest
