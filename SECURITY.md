# Security requirements and threat model

This is a security design, not a statement that safeguards are implemented or verified. Scope: one organization, synthetic financial records, local development initially. Production use, real personal/client data and external integrations need a separate review.

Phase 1 adds settings/secret handling, safe operational responses/logs, development CORS and separate DB role bootstrap source. It exposes only public health/readiness and documentation routes; authentication, RBAC, business endpoints and audit persistence are not yet implemented. Backend/container security behavior has not been executed due environment blockers. Do not expose this development stack publicly or interpret the scaffold as completed security controls.

The database step adds audit-log/evidence tables, ready-source guards, restricted runtime update/delete privileges, actor-role snapshots and independent-decision checks in migration source. Actual PostgreSQL enforcement is unverified. Audit middleware/service insertion and access authorization are still unimplemented. An opt-in database-tests task alone receives bootstrap credentials for disposable DB testing; the long-running API still receives none. See DATABASE_SCHEMA.md and docs/verification-database.md.

The generator writes only synthetic records, with private separate label files and an operational-table allowlist for loading. Real-provider failures do not trigger a hidden name fallback. Reset requires exact UUID confirmation and migration-owner credentials; 0004 bounds maintenance bypass to that transaction/dataset and fixes guard lookup/search paths. Referenced findings/models/evidence block reset atomically. No reset was executed here; real permission/temporary-table-spoofing/load tests await PostgreSQL. Generated files, global departments and audit history are retained by reset.

## Assets and trust boundaries

Protect credentials, session tokens, provider keys, dataset integrity, vendor/payment information, restricted policies, immutable evidence, model artifacts, audit history and exported reports. Treat browsers, uploads, policy text, generated model text and all request parameters as untrusted. Key boundaries are browser-to-API, API-to-database/filesystem, worker-to-job state, application-to-provider, and artifact-to-inference runtime. Only the server may hold database/provider credentials.

## Roles and object permissions

| Capability | Admin | Analyst | Auditor | Viewer |
| --- | --- | --- | --- | --- |
| Manage users, roles and session revocation | Yes | No | No | No |
| Read scoped P2P data, controls, KRIs and models | Yes | Yes | Yes | Yes |
| Import/generate datasets; run controls/scoring | Yes | Yes | No | No |
| Create/submit audit findings | No | No | Yes, assigned auditor | No |
| Propose/perform remediation and management responses | No | Yes, control/task owner | No | No |
| Review, close or reopen findings | No | No | Yes, independent | No |
| Propose trained model version | No | Yes | No | No |
| Approve/revoke model version | No | No | Yes, independent | No |
| Ingest/version policies and role ACLs | Yes | No | No | No |
| Query policy assistant | Yes | Yes | Yes | Yes |
| Export scoped evidence/reports | Yes | Yes | Yes | No |
| Read security audit history | Yes | No | Yes | No |

One active application role per user initially; finding assignment narrows analyst mutation rights. All reads require a ready dataset or authorized staging access; document access additionally requires the document's allowed-role list. Viewer access is read-only and excludes raw uploads, audit logs and export generation. Admin manages access but cannot bypass independent review; all role grants are audited. No role may edit historical evidence or audit events. Never permit the same person to submit and approve a finding or model promotion, even after a role change; preserve actor IDs. Production administrators can ultimately affect infrastructure, so append-only application logging is not proof against a privileged operator.

## Authentication and browser controls

- Hash passwords with Argon2id using a maintained library; calibrate cost on the target machine, allow rehash on login, and never encrypt or log plaintext passwords. Provide an explicit local admin-bootstrap command using a supplied secret; no default passwords, open registration or committed demo credentials.
- Access JWTs live in browser memory and use Authorization: Bearer. Planned TTL is 15 minutes, with validated signature, fixed algorithm allowlist, issuer, audience, subject, session ID, issued-at and expiration. Fetch current active user/role/session state for protected actions; token claims do not replace authorization. Signing keys are server secrets; no sensitive financial data in claims.
- Use random opaque refresh tokens, stored only as hashes server-side. Rotate on every use, detect reuse and revoke the token family. Planned absolute session life is 8 hours. Logout, password/role changes and administrator action revoke sessions; expired/revoked sessions invalidate access checks.
- Refresh/logout cookies are HttpOnly, Secure in deployment and SameSite=Strict; require exact Origin validation and CSRF protection on cookie-authenticated mutations. Any HTTP-only local exception is development-only and explicit. Use a same-origin UI/API, exact CORS allowlist where needed, no credentialed wildcard origins.
- Rate-limit authentication and expensive operations; bound request bodies and login attempts; use generic login errors. Add CSP, frame restrictions, content-type protections and secure transport headers at deployment. Render policy/AI output as text or sanitized Markdown; never raw HTML.

The token design follows the risks described in the [OWASP JWT guidance](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_Cheat_Sheet.html): storage and validation are part of the security boundary, and JWT contents must not be treated as confidential.

## Threats and required mitigations

| Threat / impact | Required mitigation | Verification |
| --- | --- | --- |
| Spoofed identity, stolen/replayed tokens | Strong hashing, short access TTL, rotating refresh tokens, current session checks, TLS, login limits | Expiry, signature/issuer/audience/algorithm, refresh reuse, logout and inactive-user tests |
| IDOR or privilege escalation exposes data | Deny by default, server permission matrix, object scope on nested IDs/jobs/reports, no client-selected roles | Cross-role and out-of-scope direct API requests denied; role-change tests |
| SQL injection or mass assignment corrupts financial facts | Parameterized SQLAlchemy queries, strict Pydantic input, allowlisted filters/sorts and fields | Injection strings, unknown fields and unauthorized field writes fail safely |
| Upload poisoning, path traversal or resource exhaustion | Bounded CSV/text/Markdown, typed schema, generated storage keys under owned directories, no caller filesystem paths/URLs, size/row/line/concurrency limits | Traversal, malformed/oversize inputs and partial failure tests; no accidental overwrite |
| Evidence tampering, replay or race causes false audit conclusion | Immutable snapshots, dataset-qualified keys, unique idempotency keys, optimistic locking and atomic audit events | Duplicate/retry/concurrency and audit failure tests |
| XSS, CSRF or CSV formula injection | Safe text rendering, CSP, refresh CSRF checks, exported textual cells neutralize =/+/-/@ and leading control/whitespace escape patterns; numeric cells remain validated numeric types | Malicious Markdown, cross-origin refresh and spreadsheet export fixtures |
| Prompt injection or poisoned policy leaks restricted text | Pre-retrieval ACL filters, segregated instructions/context, approved sources, no tools/SQL, citation validation and abstention, bounded input/output | Direct/indirect injection, unauthorized relevant chunk, revoked ACL and unsupported claim evaluations |
| Provider receives excessive financial or secret context | Synthetic-only approved context, minimal fields, server-side keys, timeouts/budgets and usage metadata, no sensitive prompt logs | Outbound payload inspection and secret-redaction tests |
| Malicious model artifact or dependency executes code | No uploaded pickle/model loading; approved local checksum-verified artifacts, pinned dependencies/images, CI dependency/secret scans | Tampered/unapproved artifact blocked, reproducible build and scan evidence |
| Worker exhausts provider budget or acts after revocation | Bounded leases/retries/concurrency, current authorization checks, job ownership, token/cost ceilings | Retry storms, authorization revocation and provider timeout tests |
| Audit repudiation or log leakage | Append-only runtime permissions, restricted audit reads, safe metadata, centralized protected backup/export for release | Runtime UPDATE/DELETE denied, credentials absent from logs, restore checks |

Prompt injection remains a residual risk; filtering does not establish prevention. The architecture uses restricted capabilities and human review as well as the layered measures in the [OWASP prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

## Database, secrets and audit controls

Separate runtime, migration-owner and read-only reporting database roles. Runtime permissions cannot perform DDL or update/delete audit rows. Sensitive mutations and their audit inserts share a database transaction; audit insertion failure rolls back the mutation. Record denied requests through a separate bounded security-log path so rollback cannot erase denial evidence. Store actor, role at action time, timestamp, request/job ID, action, object reference, result, and allowlisted change metadata; do not log raw tokens, passwords, bank details or full prompts.

This single-organization design relies on application authorization and database least privilege. It makes no row-level-security isolation claim. If multi-tenancy is added, test owner/superuser bypass explicitly: [PostgreSQL's row security documentation](https://www.postgresql.org/docs/17/ddl-rowsecurity.html) explains that table owners normally bypass policies.

Use local ignored environment files only for development; a deployment must use an appropriate secret store. Environment templates contain placeholders only. Never place provider keys in frontend configuration, screenshots, CI logs or model artifacts. Rotate a compromised secret, revoke sessions if relevant, and inspect affected audit events before restoring access.

## Operational release gates and reporting

CI must include secret/dependency scans, access-denial and session tests, business rule tests, migration checks and export/AI abuse cases. No release with unresolved critical/high findings in the deployed path; record findings, remediation and reviewed exceptions explicitly. Scan results do not prove absence of vulnerabilities. Restrict DB/MLflow network access, use protected volumes, and rehearse backup/restore of database plus model/document/report artifacts.

Keep synthetic payloads and generated evidence out of Git. Define release retention for audit events, source files, rejected rows and reports before deployment; version/provenance references must survive any purge. This project has no established recovery SLA or incident contact. Report vulnerabilities privately to the repository owner through the hosting platform's private reporting facility when available; do not publish credentials or exploit payloads containing data in public issues.

## Control engine security slice

Control APIs accept only a server-trusted authenticated identity state; no such authentication middleware is implemented yet, so real business requests default to 401. Current DB role, active flag and department are rechecked; worker execution also checks for revocation. Enqueue is admin/analyst, evidence excludes viewers and exception review requires an independent auditor. Organization-wide controls require admin; department runs exclude mixed-department payments. Context filtering prevents other departments' financial IDs leaking through duplicate/split evidence. Vendor and bank master reference comparisons are organization-wide, while account tokens never enter evidence. No JWT/login acceptance is claimed.

Migration 0005 adds append-only review records and run fingerprint uniqueness. Advisory locks serialize queue bounds and review updates; stale previous-review IDs return conflict. Worker publication and audit are atomic, failed work rolls back, and runtime cannot edit evidence. Queue/privilege/concurrency/API enforcement requires actual PostgreSQL integration tests, which remain blocked. Global resource/rate limits, polling process supervision and live authentication remain release gates, not delivered guarantees.

## Bounded data quality ingestion

CSV/XLSX upload endpoints require the existing trusted principal and current admin/analyst permission, before reading the body. Non-admin uploads must contain only their own department; unscoped admin uploads are inaccessible to department actors. Cross-scope nested IDs return 404. Viewers cannot read raw rejected rows; independent auditors alone append dispositions. Authentication remains absent and all real business requests deny by default.

5 MiB input, 10,000 rows, 32 columns and 2,000 characters/cell are hard limits. XLSX is text-only: no formulas/macros/embedded binaries/external relationships/DTD/entities, extraction, XML file fetches or formula execution. Archive limits: 100 members, 32 MiB total expansion, maximum 200:1 member compression. Unsupported legacy XLS/multiple/hidden/sparse-row sheets reject explicitly. Numeric date serials require explicit ISO conversion outside this pipeline; original bytes are retained for accepted files. Unsafe/malformed files are rejected wholesale with safe audit metadata, never logged or retained as raw evidence. CSV formula-like identifiers are preserved and flagged; no spreadsheet exports exist here.

Uploads, reports and reviews have append-only runtime privileges in migration source, plus atomic audit publication. Source data never auto-promotes or disappears following human review. Per-user 50-upload rolling-day and 100-run/upload limits bound stored versions; deployment-wide admission/rate limits, antivirus/content-scanning, retention/backup policy and actual grant/concurrency tests remain release gates. The 10k test is not a multi-user or hostile-resource benchmark. Do not expose this development API publicly.

## ML artifact and scoring boundary

0007 source adds scoring jobs and append-only reviews; real privilege/concurrency/worker tests have not run. One queued request per actor, maximum 1000 IDs (20 with explanations), two-million-source-row bound, parameterized queries, UUID/date validation and current authorization are enforced in source. Deployment CPU/memory/rate limits are still required; offline timing is not an API availability guarantee.

Only operator-controlled local artifact keys resolve under ML_ARTIFACT_ROOT; no caller path, model upload, feature-vector or label input. Validate approved DB version, manifest/model/feature hashes and scientific versions before joblib loading; hashes do not make hostile pickle safe. Mount model artifacts read-only and restrict operator access. No automatic promotion or payment action; independent reviewer cannot approve their submitted model or review their own scoring run. Non-admin models/runs require department scope, including historical context. Global research contexts must not bypass independent department policy.

Model registry/evaluation and job results contain protected synthetic lineage. Queue results remain mutable to permit worker completion; a compromised runtime DB role can alter them, so they are not asserted tamper-proof. Append-only review grants and independent checks need real PostgreSQL verification. Offline research bundles are not automatically registered, approved or exposed by HTTP. All protected routes continue to deny until trusted authentication integration is complete. Full dependency/secret scans and model compatibility tests remain open gates.

## Enterprise risk boundary (0008 source)

New risk routes reuse trusted principal/current role/department checks and remain deny-by-default without identity middleware. Analyst writes require current ownership; independent auditors cannot review their own ownership/creation/assessment even after role changes. Risk dataset/department are fixed. Exact evidence-kind targets, dataset-qualified FKs, department-scoped control/anomaly runs, flagged invoice membership and conservative audit-evidence scope prevent attaching arbitrary cross-scope observations. Viewers cannot retrieve evidence snapshots. No external URL fetch or new upload parser.

Row locks and expected versions guard mutation races; change-event version uniqueness and audit/history share the transaction. Policy/assessment/change/evidence/control mapping updates/deletes are revoked for runtime. Register rows remain mutable; service guards are not protection against a compromised DB runtime identity. Derived scoring jobs also retain their documented tampering limits. Policy versions are global reference information, not private departmental evidence. JSON fields/rationales/pages/history sizes are bounded; deployment body/rate/CPU/memory admission still requires infrastructure configuration and testing.

No accept/close above appetite or without a current independently reviewed assessment and evidence; context edits invalidate freshness. These are source and pure-domain safeguards, not passing PostgreSQL/authenticated HTTP/concurrency/secret-scan evidence. Do not expose the development system publicly. Migration rollback destroys new derived history and must remain disposable-test-only; retained environments require backup/restore and forward fixes.

## Audit finding and remediation boundary (0009 source)

The explicit auditor-authored workflow supersedes the earlier planned analyst-authored finding permission. Assigned auditors create and submit; independent assigned auditors approve/validate/close. Analysts sign management responses and perform owned remediation. Admins administer engagement scope/assignments but cannot supply audit conclusions or management signatures. Review forbids the original author, coauthors, control owner, task owners and recorded past remediation/response contributors even after role changes. New ERM links to audit evidence call the owning finding guard, preserving the new narrower permissions rather than relying on department-only older integration.

All writes serialize on expected engagement version and root lock; audit/events publish atomically with state. Evidence bytes/records, responses and events revoke runtime UPDATE/DELETE. Mutable engagement/finding/task rows and privileged operators remain outside a tamper-proof guarantee. Validation files must be uploaded by the independent closer after the latest task-verification version. Rework cannot reuse stale closure evidence. Closed findings are immutable in the API; no automatic status from control/ML output.

Attachments are bounded UTF-8 TXT/CSV only: 5 MiB, 15-second read, plain filename, MIME/extension/control/CSV/formula/shape limits, original SHA-256 and metadata. Identity is rechecked after streaming; no caller storage path or URL is opened. Raw downloads force attachment/octet-stream/nosniff/no-store, never render. No antivirus scan exists and metadata says so. PDF/Office/image/archive parsing is deliberately unsupported pending review. Quotas are per finding/team; deployment-wide rate/body/storage limits, malware pipeline, retention/restore, HTTP/DB concurrency and secret/dependency scans remain open gates.

Trusted authentication is still absent; protected business endpoints deny by default. Tests of pure roles/workflow/file checks do not establish deployed authorization or SQL enforcement. No new credentials, public demo bypass or model-assisted audit approval is introduced.
