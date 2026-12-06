# ESG Intelligence AI

**Autonomous Multi-Agent ESG Sustainability Intelligence Platform** (Local Development Build)

## Overview
ESG Intelligence AI is a full-stack local enterprise sustainability command center that ingests PDFs, scanned documents (OCR), Excel workbooks (including hidden sheets, merged cells, and formulas), and Word documents; normalizes ESG metrics; indexes evidence into persistent local ChromaDB + BM25 Hybrid RAG; maps and auto-fills 300–1,000+ question ESG questionnaires with strict citation grounding; executes deterministic Scope 1–3 carbon math; evaluates compliance (`BRSR`, `GRI`, `IFRS S1/S2`, `ESRS`, `GHG Protocol`); detects conflicts; and generates auditable PDF and Excel reports.

## Architecture
- **Frontend (`http://localhost:5173`)**: React 18, strict TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, TanStack Table, Recharts, React Hook Form + Zod, Axios.
- **Backend (`http://127.0.0.1:5000`)**: Python Flask (Application Factory, 9 Blueprints, SQLAlchemy 2.0 ORM, Pydantic, JWT + bcrypt RBAC, LangGraph 12-agent workflow engine).
- **Database**: Local MySQL 8 (`esg_intelligence_db`, 25 normalized tables).
- **Vector Store**: Local persistent ChromaDB (`./vector_store/chroma`) + BM25 Hybrid RAG.

## Documentation
- [Architecture Overview](./docs/architecture.md)
- [Database Schema Plan](./docs/database.md)
- [API Reference](./docs/api.md)
- [Local Setup & User Guide (Windows PowerShell)](./docs/user_guide.md)
- [Testing & Accuracy Evaluation](./docs/testing.md)
# ESG-Sustainability-Intelligence-Platform
