# ESG Intelligence AI

**Autonomous Multi-Agent ESG Sustainability Intelligence Platform** (Local Development Build)

## Overview
ESG Intelligence AI is a full-stack local enterprise sustainability command center that ingests PDFs, scanned documents (OCR), Excel workbooks (including hidden sheets, merged cells, and formulas), and Word documents; normalizes ESG metrics; indexes evidence into persistent local ChromaDB + BM25 Hybrid RAG; maps and auto-fills 300–1,000+ question ESG questionnaires with strict citation grounding; executes deterministic Scope 1–3 carbon math; evaluates compliance (`BRSR`, `GRI`, `IFRS S1/S2`, `ESRS`, `GHG Protocol`); detects conflicts; and generates auditable PDF and Excel reports.

## Architecture
- **Frontend (`http://localhost:5173`)**: React 18, strict TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, TanStack Table, Recharts, React Hook Form + Zod, Axios.
- **Backend (`http://127.0.0.1:5000`)**: Python Flask (Application Factory, 9 Blueprints, SQLAlchemy 2.0 ORM, Pydantic, JWT + bcrypt RBAC, LangGraph 12-agent workflow engine).
- **Database**: Local MySQL 8 (`esg_intelligence_db`, 25 normalized tables).
- **Vector Store**: Local persistent ChromaDB (`./vector_store/chroma`) + BM25 Hybrid RAG.

## Live CSV Data Explorer
- Open **CSV Data Explorer** in the frontend to browse CSV files in the project `data/` directory.
- The explorer shows each file's columns and row count, supports paged browsing and search, and refreshes the file list and visible rows every 10 seconds.
- CSV files are read directly from disk; they are not copied into MySQL or automatically converted into normalized ESG metrics.

## Security Setup
- Browser authentication uses short-lived HttpOnly access cookies, rotating refresh cookies, a CSRF double-submit token, session revocation, and protected routes. The API never returns browser tokens in production; older bearer tokens are not accepted without an active server-side session.
- Public registration always creates a Viewer with no company assignment. To create the first administrator, run `python -m flask --app run create-admin` from `backend/` before registering any users; the command prompts for a password.
- Apply migrations on a new database with `python -m flask --app run db upgrade` from `backend/`. For a database that already contains the original ESG tables but has no Alembic history, first stamp the existing schema with `python -m flask --app run db stamp 85688f61a35f`, then run `python -m flask --app run db upgrade` to add managed sessions and security audit tables.
- For production, set unique `SECRET_KEY` and `JWT_SECRET_KEY` values (at least 32 characters), `FLASK_ENV=production`, `COOKIE_SECURE=1`, `FORCE_HTTPS=1`, a shared `RATELIMIT_STORAGE_URI` such as Redis, and `TRUSTED_PROXY_HOPS` to the actual trusted TLS proxy count. Use `COOKIE_SAMESITE=None` only with secure cookies when frontend and API are cross-site.
- Set `DOCUMENT_ENCRYPTION_KEY` to a stable, secret-manager-managed Fernet key to encrypt uploaded documents at rest; existing plaintext documents are encrypted when first read after enabling it. Set `MYSQL_SSL_CA` to the database CA certificate to enable TLS for MySQL connections. MySQL database-file encryption at rest must also be enabled and key-managed by the database host; application DB TLS alone does not encrypt stored database files.
- The default development rate-limit store is process-local memory. Production startup rejects that default; configure shared storage so limits apply across workers.
- The frontend applies a build-time CSP for scripts, styles, fonts, images, and the configured API origin. The production static web host must also emit response headers for `Content-Security-Policy` (including `frame-ancestors 'none'`) and `X-Frame-Options`.

## Documentation
- [Architecture Overview](./docs/architecture.md)
- [Database Schema Plan](./docs/database.md)
- [API Reference](./docs/api.md)
- [Local Setup & User Guide (Windows PowerShell)](./docs/user_guide.md)
- [Testing & Accuracy Evaluation](./docs/testing.md)
# ESG-Sustainability-Intelligence-Platform
