# Local User & Installation Guide (Windows PowerShell)

## 1. Prerequisites
- Node.js 20+ (`npm`)
- Python 3.12+ (`venv`, `pip`)
- Local MySQL 8 Server (`esg_intelligence_db`)
- Optional for OCR on scanned PDFs/images: Tesseract OCR (`C:\Program Files\Tesseract-OCR\tesseract.exe`)

## 2. Database Setup
1. Copy `.env.example` to `.env` and set your local `MYSQL_PASSWORD` in `DATABASE_URL` and `JWT_SECRET_KEY`.
2. Initialize the 25 MySQL tables:
```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < database\schema.sql
```
3. Optional: Load the labelled demonstration roles and emission factors:
```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < database\seed_demo.sql
```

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
