# Local User & Installation Guide (Windows PowerShell)

## 1. Prerequisites
- Node.js 20+ (`npm`)
- Python 3.12+ (`venv`, `pip`)
- Local MySQL 8 Server (`esg_intelligence_db`)
- Optional for OCR on scanned PDFs/images: Tesseract OCR (`C:\Program Files\Tesseract-OCR\tesseract.exe`)

## 2. Database Setup
1. Copy `.env.example` to `.env` and set `DATABASE_URL`, `SECRET_KEY`, and `JWT_SECRET_KEY`.
2. Create the local database if it does not exist:
```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p -e "CREATE DATABASE IF NOT EXISTS esg_intelligence_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```
3. From `backend/`, apply the schema and session migrations:
```powershell
python -m flask --app run db upgrade
```
For a database that already has the original ESG tables but no migration history, stamp that schema first, then upgrade:
```powershell
python -m flask --app run db stamp 85688f61a35f
python -m flask --app run db upgrade
```
Optional: load the labelled demonstration roles and emission factors from `database\seed_demo.sql`.

## 3. Start Backend (`http://127.0.0.1:5000`)
```powershell
cd C:\Users\GOKULAKANNAN\OneDrive\Desktop\ESG\backend
.\.venv\Scripts\python.exe run.py
```

## 4. Start Frontend (`http://localhost:5173`)
```powershell
cd C:\Users\GOKULAKANNAN\OneDrive\Desktop\ESG\frontend
npm run dev
```

## 5. Bootstrap and Sign In
Before public registration, create the initial Administrator from `backend/`:
```powershell
python -m flask --app run create-admin
```
The CLI prompts for the admin name, email, and password. Public registration only creates Viewer accounts with no company access. Sign in at `http://localhost:5173`; the browser uses HttpOnly cookies, restores the session on reload, and refreshes access automatically. Use **Sign out** to revoke the server-side session.

## 6. Production Security
Production startup requires unique 32+ character app/JWT secrets, HTTPS with secure cookies, a shared rate-limit backend such as Redis, a Fernet document-encryption key, a MySQL CA certificate, and a configured MySQL `DATABASE_URL`. Set `TRUSTED_PROXY_HOPS` only to the number of trusted reverse proxies in front of Flask. Manage encryption keys outside the repository and keep them stable for existing encrypted uploads.
