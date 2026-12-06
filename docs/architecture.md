# Architecture Overview — ESG Intelligence AI

## 1. System Design Principles
- **Local-Only Execution:** All services run locally (`http://localhost:5173` frontend, `http://127.0.0.1:5001` backend, local MySQL 8, local ChromaDB, local filesystem storage).
- **Evidence-First Traceability:** Every extracted metric, calculation, compliance finding, and questionnaire answer links back to a persistent `evidence` and `document` source record (page, paragraph, sheet/cell, or URL).
- **Deterministic Calculations & Strict Validation:** Carbon emissions are computed deterministically in Python (`Activity Data × Emission Factor`) using versioned emission factors. LLMs never invent official emissions values, citations, or resolutions for conflicting evidence.
- **Non-Blocking Agent Workflows:** Long-running document extraction, RAG indexing, and LangGraph multi-agent workflows run asynchronously in a background worker with MySQL-persisted checkpoints so Flask HTTP threads remain responsive.

## 2. Layered Architecture

```
+-------------------------------------------------------------------------+
| React + TypeScript Frontend (http://localhost:5173)                     |
| - Industrial Intelligence Design System (#101B2D / #0F766E / #F5F7FA)   |
| - Pages (18 screens), Reusable Components, React Query, Typed Services  |
+------------------------------------+------------------------------------+
                                     | REST JSON + SSE (/api/v1/*)
+------------------------------------v------------------------------------+
| Flask Backend (http://127.0.0.1:5001)                                   |
| - Blueprints (Auth, Companies, Facilities, Docs, RAG, Agents, Calc...)  |
| - Pydantic Schemas & Centralized Exception Handling                     |
| - Service Layer & Repository Layer                                      |
+-------------------+-----------------------------+-----------------------+
                    |                             |
        +-----------v-----------+     +-----------v-----------+
        | Local MySQL 8         |     | Background Worker     |
        | esg_intelligence_db   |     | & LangGraph Engine    |
        | (25 normalized tables)|     | (12 Autonomous Agents)|
        +-----------------------+     +-----------+-----------+
                                                  |
                        +-------------------------+-------------------------+
                        |                                                   |
            +-----------v-----------+                           +-----------v-----------+
            | Persistent ChromaDB   |                           | Local Filesystem        |
            | + BM25 Hybrid RAG     |                           | ./storage/{uploads,     |
            | ./vector_store/chroma |                           |  processed, reports}    |
            +-----------------------+                           +-----------------------+
```

## 3. Twelve Autonomous AI Agents (LangGraph)
1. **OrchestratorAgent** — Coordinates workflow graph, shared state, failure recovery, and checkpoint resume.
2. **PlannerAgent** — Decomposes ESG objectives into evidence-backed subtasks and tool plans.
3. **ResearchAgent** — Synthesizes ESG research findings with strict source attribution.
4. **WebSearchAgent** — Queries permitted public sources for sustainability disclosures.
5. **WebScrapingAgent** — Extracts permitted web pages (respecting `robots.txt` and rate limits).
6. **DocumentExtractionAgent** — Parses digital/scanned PDFs (PyMuPDF, pdfplumber, Tesseract OCR), Excel (hidden sheets, merged cells, formulas), Word, and images.
7. **ESGMappingAgent** — Classifies E/S/G metrics and maps disclosures to questionnaires and frameworks.
8. **RAGAgent** — Chunks, embeds (Sentence Transformers), indexes (ChromaDB + BM25), deduplicates, and retrieves grounded context.
9. **CalculationAgent** — Executes deterministic Scope 1, Scope 2 (location & market), Scope 3, and intensity math.
10. **ComplianceAgent** — Evaluates BRSR, GRI, IFRS S1/S2, ESRS, and GHG Protocol applicability and disclosure status.
11. **VerificationAgent** — Cross-checks units, reporting periods, boundaries, actual vs. estimated flags, and detects conflicts.
12. **ReportGenerationAgent** — Produces traceable PDF (ReportLab) and Excel (openpyxl) ESG reports.
