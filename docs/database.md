# MySQL 8 Database Plan — `esg_intelligence_db`

All structured application data is stored locally in MySQL 8 (`esg_intelligence_db`, `utf8mb4_unicode_ci`) via SQLAlchemy ORM and Flask-Migrate. All timestamps are stored in UTC (`DATETIME(6)`). Vector embeddings live in local persistent ChromaDB (`./vector_store/chroma`) keyed by `document_chunks.chroma_id`.

## Normalized Tables (25 Core Tables)

| # | Table | Purpose & Key Relationships |
|---|---|---|
| 1 | `users` | Local user accounts, bcrypt password hashes, active flag |
| 2 | `roles` | `Administrator`, `Sustainability Manager`, `Reviewer`, `Viewer` |
| 3 | `user_roles` | M:N user-to-role assignment with optional `company_id` scope |
| 4 | `companies` | Legal entity, industry, HQ location, reporting period, selected frameworks |
| 5 | `facilities` | Factory/site details, facility type, production output, reporting boundary |
| 6 | `documents` | Uploaded/scraped files, SHA-256 hash, MIME type, storage path, status |
| 7 | `document_chunks` | Extracted text chunks, page/sheet/cell metadata, `chroma_id`, duplicate hash |
| 8 | `extracted_metrics` | Normalized ESG metrics (original/normalized values & units, year, confidence) |
| 9 | `evidence` | Traceable evidence records linking `document_id`, `chunk_id`, exact location |
| 10 | `questionnaires` | Questionnaire headers, source file, reporting year, `company_id` |
| 11 | `questions` | Individual questions (supports 300–1,000+ rows), ESG category, semantic tags |
| 12 | `answers` | Grounded answers, status (`Not Started`..`Approved`/`Rejected`), evidence links |
| 13 | `agents` | Registry metadata for the 12 autonomous agents, schemas, status |
| 14 | `agent_tools` | Tool definitions registered to each agent |
| 15 | `workflow_runs` | LangGraph workflow executions, status, checkpoints JSON, start/end, cost |
| 16 | `agent_logs` | Per-step execution logs, duration, tokens, retries, errors, tool calls |
| 17 | `calculations` | Deterministic emissions calculations (`activity_data * factor_value`), lineage |
| 18 | `emission_factors` | Versioned emission factors (value, unit, geography, source, effective dates) |
| 19 | `compliance_frameworks` | Versioned frameworks (`BRSR`, `GRI`, `IFRS S1`, `IFRS S2`, `ESRS`, `GHG Protocol`) |
| 20 | `framework_requirements` | Authoritative requirement IDs, descriptions, applicability rules |
| 21 | `compliance_results` | Per-company/year requirement evaluation, materiality, disclosure status |
| 22 | `conflicts` | Side-by-side conflicting evidence records, delta, reason, resolution status |
| 23 | `approvals` | Human reviewer approvals/rejections, mandatory rejection reason, reviewer ID |
| 24 | `audit_logs` | Immutable end-to-end lineage (`Question -> Workflow -> Agent -> Source -> Final`) |
| 25 | `reports` | Generated PDF/Excel report metadata, file paths, reporting period, version |

## Security Support Tables

| Table | Purpose |
|---|---|
| `auth_sessions` | Revocable browser sessions with refresh-token hashes and expiry |
| `security_audit_events` | Authentication events and authenticated API mutation audit trail |
