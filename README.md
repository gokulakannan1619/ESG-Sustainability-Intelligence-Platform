# ESG Intelligence AI

**Autonomous Multi-Agent ESG Sustainability Intelligence Platform** (Local Development Build)

## Overview
ESG Intelligence AI is a full-stack local enterprise sustainability command center that ingests PDFs, scanned documents (OCR), Excel workbooks (including hidden sheets, merged cells, and formulas), and Word documents; normalizes ESG metrics; indexes evidence into persistent local ChromaDB + BM25 Hybrid RAG; maps and auto-fills 300–1,000+ question ESG questionnaires with strict citation grounding; executes deterministic Scope 1–3 carbon math; evaluates compliance (`BRSR`, `GRI`, `IFRS S1/S2`, `ESRS`, `GHG Protocol`); detects conflicts; and generates auditable PDF and Excel reports.

## Architecture
- **Frontend (`http://localhost:5173`)**: React 18, strict TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, TanStack Table, Recharts, React Hook Form + Zod, Axios.
- **Backend (`http://127.0.0.1:5001`)**: Python Flask (Application Factory, 12 Blueprints, SQLAlchemy 2.0 ORM, Pydantic, JWT + bcrypt RBAC, LangGraph 12-agent workflow engine).
- **Database**: Local MySQL 8 (`esg_intelligence_db`, 25 normalized tables).
- **Vector Store**: Local persistent ChromaDB (`./vector_store/chroma`) + BM25 Hybrid RAG.

## Live CSV Data Explorer
- Open **CSV Data Explorer** in the frontend to browse CSV files in the project `data/` directory.
- The explorer shows each file's columns and row count, supports paged browsing and search, and refreshes the file list and visible rows every 10 seconds.
- CSV files are read directly from disk; they are not copied into MySQL or automatically converted into normalized ESG metrics.

## Public Web Research and Data Freshness
- The workflow searches public web disclosures with Tavily when `TAVILY_API_KEY` is configured; without it, it tries DuckDuckGo HTML search. Search terms are sent to the selected provider. Do not include confidential data in a search objective. If automated search is challenged, supplied URLs are still scraped; if no URLs were supplied, the workflow reports the search failure instead of claiming research succeeded.
- Public pages are fetched only after URL, public-IP, same-origin pagination, and `robots.txt` checks. The scraper parses static HTML (not JavaScript-rendered content), follows at most five same-origin pages per URL, and captures up to 1,000 text blocks per page. Its response reports when blocks were truncated.
- Scraped text is persisted as source-linked evidence and indexed for retrieval. The dashboard distinguishes **API Connected** from external-source freshness and shows when evidence was last saved. Public sources refresh only when a scrape or workflow is run.
- A successful scraper result is evidence capture, not verified ESG metric extraction. Accuracy scores stay blank until an authorized user submits independently checked ground-truth labels in the dashboard. The synthetic-PDF extraction test is a parser regression test, not a real-world accuracy benchmark.

## Measured Local Verification
Run the bounded, repeatable checks from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_apple_public_source
.\.venv\Scripts\python.exe -m scripts.health_stress --requests 100 --workers 10
```

Observed local run (2026-12-06):
- Apple Environment page: 920/920 text blocks captured without truncation; 920 evidence records persisted in an in-memory SQLite database; 601 evidence chunks submitted to a stub RAG index; all 5/5 named claim-presence checks passed. This verifies live retrieval and the persistence path only—not ESG metric accuracy, production-database writes, or a real Chroma write.
- API health probe: 100/100 localhost requests returned HTTP 200 with 10 workers; 144.89 requests/second, 44.78 ms median, 120.69 ms p95, and 295.62 ms maximum latency. This covers the health route only, not the full workflow or database under load.

These are measurements from one run, not service guarantees. DuckDuckGo HTML search returned an anti-automation challenge in this environment; automated search therefore requires a locally configured `TAVILY_API_KEY` here, or users can provide public source URLs directly.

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
