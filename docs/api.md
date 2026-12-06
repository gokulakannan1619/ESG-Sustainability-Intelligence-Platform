# API Reference — ESG Intelligence AI (`/api/v1`)

All endpoints return JSON and use JWT Bearer authentication (`Authorization: Bearer <token>`) except `/health`, `/auth/register`, and `/auth/login`.

## Health & Authentication
- `GET /api/v1/health` — Backend and database connectivity check.
- `POST /api/v1/auth/register` — Register user with RBAC role (`Administrator`, `Sustainability Manager`, `Reviewer`, `Viewer`).
- `POST /api/v1/auth/login` — Authenticate and receive JWT access token.
- `GET /api/v1/auth/me` — Current user profile.
- `GET /api/v1/users` — List users (Administrator only).

## Companies & Facilities
- `GET /api/v1/companies`, `POST /api/v1/companies`, `PUT /api/v1/companies/<id>`
- `GET /api/v1/facilities`, `POST /api/v1/facilities`

## Documents, Metrics & Hybrid RAG Evidence
- `GET /api/v1/documents`, `POST /api/v1/documents/upload` (multipart)
- `POST /api/v1/documents/<id>/retry`, `GET /api/v1/documents/<id>/metrics`, `GET /api/v1/documents/<id>/file`
- `GET /api/v1/metrics?company_id=&category=&year=`
- `GET /api/v1/evidence/search?company_id=&year=&query=&source_type=`

## Questionnaires & Review
- `GET /api/v1/questionnaires`, `POST /api/v1/questionnaires`, `POST /api/v1/questionnaires/import`
- `GET /api/v1/questionnaires/<id>/questions?page=1&page_size=25`
- `POST /api/v1/questionnaires/<id>/auto-fill`
- `POST /api/v1/answers/<id>/approve`, `POST /api/v1/answers/<id>/reject` (mandatory `reason`), `PUT /api/v1/answers/<id>`, `POST /api/v1/answers/<id>/reevaluate`

## Carbon Calculator, Compliance & Conflicts
- `GET /api/v1/calculations/emission-factors`, `GET /api/v1/calculations`, `POST /api/v1/calculations/run`
- `GET /api/v1/compliance?company_id=&year=&framework=`
- `GET /api/v1/conflicts`, `POST /api/v1/conflicts/<id>/resolve`

## AI Agents, Workflows, Logs, Reports, Audit & Dashboard
- `GET /api/v1/agents`, `POST /api/v1/agents/<id>/run`
- `GET /api/v1/workflows`, `POST /api/v1/workflows/start`, `POST /api/v1/workflows/<id>/resume`, `GET /api/v1/workflows/<id>/stream` (SSE)
- `GET /api/v1/logs`, `GET /api/v1/audit`, `GET /api/v1/dashboard/summary`
- `GET /api/v1/reports`, `POST /api/v1/reports/generate`, `GET /api/v1/reports/<id>/download`
- `PUT /api/v1/settings`
