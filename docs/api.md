# API Reference — ESG Intelligence AI (`/api/v1`)

All endpoints return JSON. Authenticated endpoints use the server-managed HttpOnly session cookies; unsafe API requests also require the `X-CSRF-Token` header matching the `esg_csrf` cookie. The browser client restores sessions through `/auth/me` and rotates sessions through `/auth/refresh`.

## Health & Authentication
- `GET /api/v1/health` — Backend and database connectivity check.
- `GET /api/v1/auth/csrf` — Issue a double-submit CSRF token before unsafe requests.
- `POST /api/v1/auth/register` — Register a least-privileged Viewer without company assignment; role and company fields are rejected.
- `POST /api/v1/auth/login` — Authenticate and set short-lived HttpOnly access and rotating refresh cookies; no token is returned in production JSON.
- `POST /api/v1/auth/refresh` — Rotate the refresh cookie and issue a new access cookie.
- `POST /api/v1/auth/logout` — Revoke the current session and clear its cookies.
- `GET /api/v1/auth/me` — Current user profile.
- `GET /api/v1/users` — List users (Administrator only).

Use the Flask `create-admin` command to bootstrap the first Administrator before public registration. Refresh sessions and security audit events are stored in the `auth_sessions` and `security_audit_events` tables.

## Companies & Facilities
- `GET /api/v1/companies`, `POST /api/v1/companies`, `PUT /api/v1/companies/<id>`
- `GET /api/v1/facilities`, `POST /api/v1/facilities`

## CSV Datasets
- `GET /api/v1/datasets` — List CSV files in the configured data directory with headers, row counts, file sizes, and modification times.
- `GET /api/v1/datasets/<filename>/rows?page=1&page_size=50&search=` — Return a page of CSV rows; `page_size` is limited to 100 and `search` to 200 characters.
- Both endpoints require an authenticated session. Row counts are refreshed when a file's size or modification time changes.

## Documents, Metrics & Hybrid RAG Evidence
- `GET /api/v1/documents`, `POST /api/v1/documents/upload` (multipart)
- `POST /api/v1/documents/<id>/retry`, `GET /api/v1/documents/<id>/metrics`, `GET /api/v1/documents/<id>/file`
- `GET /api/v1/metrics?company_id=&category=&year=`
- `GET /api/v1/evidence/search?company_id=&year=&query=&source_type=`
- `POST /api/v1/web-research/scrape` — Fetch public source URLs and persist source-linked evidence.
- Upload and retry return `202 Accepted` with `status: "processing"` by default. Poll `GET /api/v1/documents` for progress and terminal `processed`/`failed` status. Set `DOCUMENT_PROCESSING_ASYNC=0` only to run extraction inline.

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
- `POST /api/v1/evaluations/ground-truth` — Persist an accuracy evaluation from manually verified metric and answer labels. Requires an Administrator or Sustainability Manager session.
- `GET /api/v1/reports`, `POST /api/v1/reports/generate`, `GET /api/v1/reports/<id>/download`
- `PUT /api/v1/settings`

Public web search uses Tavily when `TAVILY_API_KEY` is configured in the backend environment; otherwise it tries DuckDuckGo HTML search. Search objectives are sent to the selected public search provider. User-supplied URLs remain candidate URLs and are not represented as search discoveries. If DuckDuckGo challenges the request, supplied URLs can still be scraped; without supplied URLs, the workflow fails visibly and requests Tavily configuration or source URLs.

Web scraping parses static HTML and does not execute page JavaScript. It follows at most five same-origin pages per URL and captures at most 1,000 text blocks per page; each source record reports the total blocks found and whether content was truncated. For safety, it only fetches URLs resolving to public IP addresses and refuses HTTP redirects; enter the final public page URL directly.

The ground-truth endpoint accepts `company_id`, `reporting_year`, a non-empty `expected_metrics` array (`metric_name`, `normalized_value`, `normalized_unit`), and an optional `expected_answers` array (`question_id`, `answer`). Accuracy values remain `null` until labels are submitted; dashboard percentages are computed from the latest evaluation per company and weighted by its labeled sample count.
