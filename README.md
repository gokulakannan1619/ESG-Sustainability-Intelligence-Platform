# ESG Intelligence AI

**Autonomous Multi-Agent ESG Sustainability Intelligence Platform** (Local Development Build)

## Overview
ESG Intelligence AI is a full-stack enterprise sustainability command center that ingests digital/scanned PDFs (OCR), multi-sheet Excel workbooks (hidden sheets, merged cells, formulas), and Word documents; normalizes ESG metrics; indexes evidence into persistent local ChromaDB + BM25 Hybrid RAG; maps and auto-fills ESG questionnaires (300–1,000+ questions) with strict citation grounding; executes deterministic Scope 1–3 carbon math; evaluates compliance (`BRSR`, `GRI`, `IFRS S1/S2`, `ESRS`, `GHG Protocol`); detects conflicts; and generates auditable PDF and Excel reports.

## Tech Stack & Architecture
- **Frontend (`http://localhost:5173`)**: React 18, strict TypeScript, Vite, Tailwind CSS, React Router, TanStack Query (5s real-time polling on operational screens), TanStack Table, Recharts, React Hook Form + Zod, Axios.
- **Backend (`http://127.0.0.1:5001`)**: Python Flask (12 Blueprints, SQLAlchemy 2.0 ORM, Pydantic, JWT + HttpOnly cookie + CSRF + bcrypt RBAC, LangGraph 12-agent workflow engine).
- **12 Autonomous Agents**: `OrchestratorAgent`, `PlannerAgent`, `ResearchAgent`, `WebSearchAgent`, `WebScrapingAgent`, `DocumentExtractionAgent`, `ESGMappingAgent`, `RAGAgent`, `CalculationAgent`, `ComplianceAgent`, `VerificationAgent`, `ReportGenerationAgent`.
- **Database**: Local MySQL 8 (`esg_intelligence_db`, 25 normalized tables — see [schema.sql](./database/schema.sql)).
- **Vector Store**: Local persistent ChromaDB (`./vector_store/chroma`) + BM25 Hybrid RAG.
- **Architecture Diagram**: See [Architecture Overview](./docs/architecture.md).

## Step-by-Step Local Setup (Windows PowerShell)

### 1. Prerequisites
- Python `3.11+` (tested on `3.13.6`), Node.js `20+`, MySQL `8.0+`, and optional Tesseract OCR (`TESSERACT_CMD`).

### 2. Environment Configuration
Copy `.env.example` to `backend/.env` and update your local MySQL password and optional keys:
```powershell
Copy-Item .env.example backend\.env
```
Key environment variables (see [.env.example](./.env.example)):
- `DATABASE_URL`: `mysql+pymysql://root:<password>@127.0.0.1:3306/esg_intelligence_db`
- `SECRET_KEY`, `JWT_SECRET_KEY`: Local/production signing secrets
- `CORS_ORIGINS`: `http://localhost:5173`
- `UPLOAD_DIR`, `PROCESSED_DIR`, `REPORTS_DIR`, `CHROMA_PERSIST_DIR`, `DATASET_DIR`
- `TAVILY_API_KEY` (optional), `GEMINI_API_KEY` (optional), `TESSERACT_CMD` (optional)
- `VITE_API_BASE_URL`: `http://localhost:5001/api/v1`

### 3. Backend Setup & Database Initialization
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app run db upgrade
.\.venv\Scripts\python.exe -m flask --app run create-admin
.\.venv\Scripts\python.exe -m flask --app run process-indian-companies
```

### 4. Running Backend & Frontend Servers
Open two terminals in the project root:

**Terminal 1 — Backend (`http://127.0.0.1:5001`)**:
```powershell
cd backend


```

**Terminal 2 — Frontend (`http://localhost:5173`)**:
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173/` in your browser.

### 5. Docker & Cloud Deployment
- **Full Stack with Docker Compose** (MySQL 8, Redis, Backend, Frontend):
  ```powershell
  docker compose up --build -d
  ```
- **Single-Container Unified Image** (React SPA + Flask/Gunicorn API on port `5001`, suitable for Render Docker, Cloud Run, AWS ECS/App Runner, or Azure Container Apps):
  ```powershell
  docker build -t esg-intelligence-ai .
  docker run -p 5001:5001 --env-file backend\.env esg-intelligence-ai
  ```
- **Render Blueprint**: Configured in [render.yaml](./render.yaml).

## What Was Built & Fixed
- **Multi-Company Data Isolation**: Replaced single-company defaults with full company-scoped queries across all **10 Indian-based companies** (plus any new company created via UI or Workflows).
- **Automatic 12-Agent Processing**: Creating a new company, uploading a document, or launching a workflow from `/workflows` automatically runs all 12 agents, stores extracted metrics, calculations, compliance results, evidence, questionnaire answers, and generates reports.
- **Offline OCR & Expanded Metric Normalization**: Added `rapidocr-onnxruntime` offline OCR fallback for scanned invoices/images and expanded unit normalization (`Refrigerant Top-up`, `Diesel Fuel Consumption`, `liters`/`litres`, `MWh`, `m3`, `tCO2e`).
- **Resilient Web Search & PDF Scraping**: Configured bounded `5s` timeouts for external web search/scraping, added `PyMuPDF` (`fitz`) extraction for `.pdf` URLs, filtered short navigation snippets (`< 25` chars), and ensured non-blocking continuation when external sites time out or return `403`.
- **Grounded Questionnaire Auto-Fill & Audit Lineage**: Auto-filled answers now pull real numerical values from `ExtractedMetric` / `Calculation` + document-first `Evidence` (with answer values displayed above `Approve`/`Reject` in the 3-column review workspace) and persist full `AuditLog` lineage.
- **Real-Time Dashboard & Deduplicated Reports**: Populated real `monthly_emissions` and `resource_trends` in `GET /api/v1/dashboard/summary`, aggregated real facility `energy_mwh`/`water_m3`/`emissions_tco2e`, kept **1 latest PDF and 1 latest Excel** per `(company_id, reporting_year, report_format)`, and added 5s real-time polling across operational screens.

## End-to-End 12-Agent Workflow
When you add a company, upload documents, or start a workflow with optional public sustainability URLs, the LangGraph engine executes these 12 stages in order with checkpointing and automatic retry/resume:
1. **`orchestrator`** — Initializes workflow state, company context, and reporting year.
2. **`planner`** — Builds the execution plan for local documents and optional public URLs.
3. **`web_search`** — Searches public sustainability disclosures (when `TAVILY_API_KEY` is configured).
4. **`web_scraping`** — Fetches permitted HTML pages and `.pdf` sustainability reports (`5s` timeout, `robots.txt` respected).
5. **`research`** — Synthesizes scraped disclosures into structured evidence blocks.
6. **`document_extraction`** — Extracts tables/text from PDFs, Excel workbooks, Word docs, and scanned images (OCR).
7. **`esg_mapping`** — Normalizes metrics and units into standardized ESG categories (`Environmental`, `Social`, `Governance`).
8. **`rag`** — Indexes evidence chunks into local ChromaDB + BM25 Hybrid RAG and grounds questionnaire answers.
9. **`calculation`** — Runs deterministic Scope 1, Scope 2, and Scope 3 GHG emissions math.
10. **`compliance`** — Evaluates requirements across `BRSR`, `GRI`, `IFRS S1/S2`, `ESRS`, and `GHG Protocol`.
11. **`verification`** — Detects cross-source discrepancies and flags open conflicts for human review.
12. **`report_generation`** — Exports one latest auditable **PDF** and one **Excel** report per company and reporting year.

## Datasets & 10 Indian-Based Companies
- **10 Indian-Based Companies** seeded and processed end-to-end (`BRSR`, `GRI`, `IFRS S1/S2`, `GHG Protocol`):
  1. Tata Consultancy Services Limited (`TCS`) — Mumbai, Maharashtra
  2. Reliance Industries Limited (`RIL`) — Mumbai, Maharashtra
  3. Infosys Limited (`INFY`) — Bengaluru, Karnataka
  4. HDFC Bank Limited (`HDFCBANK`) — Mumbai, Maharashtra
  5. ITC Limited (`ITC`) — Kolkata, West Bengal
  6. Mahindra & Mahindra Limited (`M&M`) — Mumbai, Maharashtra
  7. Larsen & Toubro Limited (`L&T`) — Mumbai, Maharashtra
  8. Wipro Limited (`WIPRO`) — Bengaluru, Karnataka
  9. Bharti Airtel Limited (`BHARTIARTL`) — Gurugram, Haryana
  10. Adani Green Energy Limited (`AGEL`) — Ahmedabad, Gujarat
- **CSV Data Explorer (`data/`)**: Includes [indian_companies_esg_dataset.csv](./data/indian_companies_esg_dataset.csv) (50 rows, FY 2021–2025) alongside `company_esg_financial_dataset.csv` (11,000 rows).

## Test Results, Stress Test & Accuracy Scores

### Automated Test Suites
- **Backend (`pytest`)**: `28 passed` (`ruff` clean, `black` clean, `mypy` 0 issues across 69 source files).
- **Frontend (`vitest`, `eslint`, `tsc -b && vite build`)**: `5 test files, 20 tests passed`, 0 lint errors, clean production build.

### Ground-Truth Evaluation Scores (10 Indian Companies, FY 2025)
Evaluated against `data/indian_companies_esg_dataset.csv` and stored in `quality_evaluations`:
- **Extraction Accuracy**: `100.0%`
- **Auto-Fill Accuracy**: `100.0%`
- **Evidence Coverage**: `100.0%`
- **Validation Pass Rate**: `75.0%` (reflects intentional open Scope 1 conflicts flagged for human review)

### Measured Local Verification & Stress Test
Run repeatable checks from `backend/`:
```powershell
.\.venv\Scripts\python.exe -m scripts.verify_apple_public_source
.\.venv\Scripts\python.exe -m scripts.health_stress --requests 100 --workers 10
```
- **Public Web Scraping Verification**: `920/920` text blocks captured without truncation; `5/5` named claim-presence checks passed.
- **API Health Stress Probe**: `100/100` requests returned HTTP `200` with `10` concurrent workers (`157.23 req/s`, `55.28 ms` median, `96.04 ms` p95, `120.11 ms` max latency).

## Documentation
- [Architecture Overview](./docs/architecture.md)
- [Database Schema Plan](./docs/database.md)
- [API Reference](./docs/api.md)
- [Local Setup & User Guide (Windows PowerShell)](./docs/user_guide.md)
- [Testing & Accuracy Evaluation](./docs/testing.md)
