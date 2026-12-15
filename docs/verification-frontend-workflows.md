# Frontend workflow integration verification

Recorded 2026-12-16. Production UI requests are authenticated through the existing in-memory session client. Browser fixtures remain under `tests/e2e/` and are not imported by the application.

## Implemented paths

- Transactions use backend search, status and bounded offset pagination. A scoped detail endpoint returns the invoice, related purchase order, approvals, payment allocations and control flags without bank data.
- Anomaly runs expose scores, explanations, evaluations and independent review requests. Controls expose the catalogue, execution form, history, exceptions, evidence and a matrix built from registry metadata.
- Data quality stages CSV/XLSX and shows validation summary, score, rejected rows, exceptions and lineage for the selected upload. Risk register uses backend search/status, Zod-checked create/edit/assessment/action forms and the existing interactive heatmap.
- Audit engagements, finding creation, evidence upload/download, management response, task creation and review actions are wired to audit APIs. Remediation exposes owner, due/overdue, progress and verification. Copilot exposes cited answers, uncertainty and owner-scoped conversation history.
- Documents expose upload, indexing status/action, authorized source access and role grants. Model inventory exposes cards, evaluation/drift metrics and governance actions. Users expose create/edit role and status; audit logs and local settings use existing read paths.

## Checks run

| Check | Result |
| --- | --- |
| `npm run build` | Passed; TypeScript and Vite production build |
| `npm run lint` | Passed |
| `npm test` | 66 passed in 9 files, including transaction paging/search/detail component journey |
| `PLAYWRIGHT_CHANNEL=chrome npm run test:e2e` | 15 passed with synthetic API fixtures; navigation, roles, responsive widths, errors, transaction paging, control request, risk filters, risk creation and audit engagement creation |
| `PYTHONPATH=backend:. .venv/bin/pytest tests --ignore=tests/backend/integration -q` | 901 passed, four skipped, two deprecation warnings |

## Open acceptance

The Playwright journeys mock APIs. Authenticated PostgreSQL transactions and uploads were not run here. Independent approval/review transitions, evidence byte downloads, live chart payloads, large dataset pagination timing and cross-role object scope require database-backed journeys. The backend provides no upload-list endpoint, so older data-quality uploads are not discoverable from the current frontend after reload. Some audit, quality and evidence views use a generic structured data presentation. No claim of production assurance or regulatory certification follows from the checks above.
