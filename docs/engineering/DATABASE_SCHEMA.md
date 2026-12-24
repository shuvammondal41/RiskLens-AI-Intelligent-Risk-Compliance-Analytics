# Database schema

**Current revision [0017](#revision-0017)** · 64 tables, 176 foreign keys and 196 explicit indexes. [Generated inventory](../release/inventory.md) · [Migration history](../../backend/alembic/versions)

The baseline below documents the schema through revision 0012. Subsequent sections track additions through revision 0017.

Revision 0013 adds five composite dashboard indexes and no tables or foreign keys. The indexes cover invoice dataset, department and date, control run completion, finding creation, remediation due dates and model evaluation time. Apply this ordinary index migration in a reviewed maintenance window on populated databases. Local upgrade, ORM parity and rollback were verified on disposable PostgreSQL 16.2. See [QA results](../../TEST_REPORT.md).

Revision chain: `0001` vector baseline → `0002` enterprise schema → `0003` role seed → `0004` scoped synthetic-reset guards → `0005` control execution/review support → `0006` data governance staging → `0007` anomaly scoring/reviews → `0008` enterprise risk → `0009` audit workflow → `0010` authentication/session security → `0011` Compliance Copilot → `0012` AI model governance. Table/constraint definitions are unchanged by 0004. The [test report](../../TEST_REPORT.md) records later verification on disposable databases.

## Source inventory at revision 0012

| Domain | Tables | Model module under backend/app/modules/ |
| --- | ---: | --- |
| Identity and access | 7 | identity/models.py |
| Procurement | 14 | p2p/models.py |
| Risk and controls | 10 | risk/models.py |
| Audit | 8 | findings/models.py |
| AI and compliance | 11 | intelligence/models.py |
| System | 4 | system/models.py |
| Data governance | 3 | governance/models.py |
| ML inference extension | 2 | Bounded scoring jobs and independent reviews |
| AI model governance | 3 | Version enrollment, immutable review events, risks/incidents |
| Total | **62** | Registered by backend/app/models.py |

The frozen schema contains **173 named foreign-key constraints**, 173 view-only ORM associations, **192 explicit B-tree indexes**, **85 unique constraints**, **167 CHECK constraints**, and 62 UUID PKs. Counts exclude Alembic's version ledger and implicit PK/unique indexes. A composite FK counts as one relationship; distinct actor references count separately even when they join the same tables. These are source-verified counts, not live introspection results.

Five supporting tables supplement the 35 requested entities: goods_receipt_items, payment_allocations, vendor_status_events, document_role_access, and staging_records. They normalize partial receipts/returns, settlement, historical states, policy permissions and rejected input. All fields, relationships, constraints and indexes appear in [DATA_DICTIONARY.md](../../DATA_DICTIONARY.md). The [full Mermaid ER source](../database-er.mmd) includes all 173 edges; this compact view omits common dataset/actor references.

```mermaid
erDiagram
    DEPARTMENTS ||--o{ USERS : administers
    USERS ||--o| USER_ROLES : current_assignment
    ROLES ||--o{ USER_ROLES : grants
    DATASET_GENERATION_RUNS ||--o{ VENDORS : snapshots
    DATASET_GENERATION_RUNS ||--o{ EMPLOYEES : snapshots
    VENDORS ||--o{ VENDOR_BANK_ACCOUNT_HISTORY : observes
    VENDORS ||--o{ VENDOR_STATUS_EVENTS : records
    VENDORS ||--o{ PURCHASE_ORDERS : supplies
    PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_ITEMS : contains
    PURCHASE_ORDERS ||--o{ GOODS_RECEIPTS : receives
    GOODS_RECEIPTS ||--o{ GOODS_RECEIPT_ITEMS : contains
    PURCHASE_ORDER_ITEMS ||--o{ GOODS_RECEIPT_ITEMS : matches
    VENDORS ||--o{ INVOICES : issues
    INVOICES ||--o{ INVOICE_ITEMS : contains
    PURCHASE_ORDER_ITEMS o|--o{ INVOICE_ITEMS : matches
    PAYMENTS ||--o{ PAYMENT_ALLOCATIONS : allocates
    INVOICES ||--o{ PAYMENT_ALLOCATIONS : settles
    EMPLOYEES ||--o{ EXPENSE_CLAIMS : submits
    CONTROL_DEFINITIONS ||--o{ CONTROL_EXECUTION_RUNS : versions
    CONTROL_EXECUTION_RUNS ||--o{ CONTROL_VIOLATIONS : detects
    RISK_REGISTER ||--o{ RISK_ASSESSMENTS : assessed
    RISK_REGISTER ||--o{ RISK_CONTROL_MAPPINGS : mitigated
    CONTROL_DEFINITIONS ||--o{ RISK_CONTROL_MAPPINGS : covers
    AUDIT_ENGAGEMENTS ||--o{ AUDIT_FINDINGS : reports
    AUDIT_FINDINGS o|--o{ EVIDENCE_RECORDS : supports
    AUDIT_FINDINGS ||--o{ REMEDIATION_ACTIONS : addresses
    AUDIT_FINDINGS ||--o{ MANAGEMENT_RESPONSES : responds
    COMPLIANCE_DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
    COMPLIANCE_DOCUMENTS ||--o{ DOCUMENT_ROLE_ACCESS : authorizes
    ROLES ||--o{ DOCUMENT_ROLE_ACCESS : permits
    MODEL_REGISTRY ||--o{ MODEL_VERSIONS : versions
    MODEL_VERSIONS ||--o{ MODEL_EVALUATIONS : evaluates
    MODEL_VERSIONS ||--o{ DRIFT_REPORTS : monitors
```

## Normalization and lineage

One PostgreSQL/public schema, owned through the migration role. Domain modules own their tables. UUID defaults are Python uuid4 and PostgreSQL gen_random_uuid. Every table has UTC-aware created_at/updated_at; a DB trigger refreshes updated_at for raw SQL as well as ORM writes.

dataset_generation_runs is both a reproducibility manifest and one source snapshot's identity. dataset_id references its UUID. Name/version, seed, generator/schema/config versions, reporting window, hashes and state preserve lineage. For the benchmark, record_count means accepted invoice headers, not the sum of lifecycle records. The schema does not generate data or reconcile that count: the future publication service must lock the manifest, validate structural integrity and reconcile counts before ready.

Procurement FKs pair dataset_id with the referenced ID. `(dataset_id, id)` alternate keys deliberately support scope-qualified references despite globally unique UUID PKs. Original source_record_id is unique per table/dataset; business invoice numbers, tax identifiers and account tokens are not unique.

Header/line and allocation tables replace arrays of related IDs. Approval records have six typed optional targets with `num_nonnulls(...) = 1`. Evidence findings must belong to their evidence engagement; remediation completion evidence must belong to its finding; management-response action references must belong to that response's finding. Audit logs retain generic object type/UUID snapshots because security history can describe absent or denied objects; these are not evidence ownership FKs.

Each control execution run references **one exact control-definition version**. A suite will orchestrate several runs rather than store relationship IDs in JSON or duplicate control versions on violation rows. Risk-control mappings and payment allocations are normalized junctions. JSONB holds heterogeneous parameters, manifests, metrics and safe observations, not core relational financial facts.

Departments/users are organization-level identities. Employees belong to snapshots and may map to users. A financial document's charged department may differ from its requester's home department. user_roles permits one current assignment per user; audit_logs stores the actor_role at action time. Table/seed creation does not implement authentication or RBAC.

## Essential integrity and business exceptions

| Scenario | Representation |
| --- | --- |
| Duplicate invoice number, shared tax ID/account token | Allowed canonical records with distinct source IDs |
| Missing PO/approval, self-approval, late approval, blocked vendor paid | Allowed source facts; provided references must exist |
| Price/quantity variance, negative/zero observed amounts, header/line mismatch, due date before invoice date, overpayment or cross-currency business mismatch | Finite typed source observations allowed for control/quality tests; no claim that these are valid operational workflows |
| Orphan or cross-dataset references, missing required identity, unknown status, NaN/Infinity/overflow currency value | Rejected from canonical tables; preserve malformed synthetic input/errors in staging_records |
| Self-approved audit/model decision; completed remediation without evidence | Rejected governance-integrity violations |

Canonical means structurally valid, not policy-compliant. This refines phase 0's stricter publication assumptions: reconciliation and approval/payment limits belong to controls so bad business records remain discoverable. Credit-note processing, FX conversion and service/milestone matching are unimplemented. Returns are represented by receipt kind and PO-line quantities; original receipt-to-return allocation is not implemented.

## Decimal types, enums and vectors

Money is NUMERIC(20,4)/Decimal; quantities and unit prices are NUMERIC(20,6)/Decimal. Explicit finite checks reject numeric NaN as well as infinities. PostgreSQL rounds excess fractional digits to the declared scale; ingestion must validate/quantize supported currency precision. Currency fields check three uppercase letters, not membership in an authoritative ISO list. Vector components/model metrics do not represent monetary arithmetic.

Python StrEnum maps to CHECK-backed VARCHAR enums, enforcing states without orphan native enum types on downgrade. Valid states do not by themselves implement transition authorization.

Documents are versioned by logical key/version, chunks by document/index, and permissions by document/role junction rows. Embeddings use official pgvector SQLAlchemy types, nullable unconstrained-dimension vectors, and required model/dimension metadata when populated. vector_dims must match the stored dimension. Search must filter compatible model spaces and permissions. No provider dimension or ANN index is hardcoded before provider selection and profiling. Chunk content/embeddings are append-only for runtime; a different embedding space requires new versioned records. No ingestion, provider call or retrieval feature is claimed.

## Immutability and runtime privileges

Bootstrap separates migration-owner, runtime and read-only roles. Migration 0002 narrows runtime CRUD defaults:

- audit_logs, evidence_records, management_responses, control_violations, model_evaluations, drift_reports and document_chunks permit runtime append/read only.
- Control-definition contents are append-only; is_active/updated_at may change. Compliance-document contents are append-only; status/updated_at may change. Model artifact/training/submitter fields are append-only; approval state/actor/time/updated_at may change.
- Ready manifests and 15 source/staging tables reject mutation, including insertion into already-ready snapshots. Manifest row-share locks coordinate source writes with publication. Derived investigations remain writable after publication.
- FKs use DELETE RESTRICT, runtime cannot CREATE schema objects or edit Alembic's ledger, and no cascade silently destroys evidence. Owners/superusers can bypass application protections; no tamper-proof claim is made.

DB checks prevent self-reviewed finding closure/model approval and require role snapshots for identified audit actors. Services must still enforce current authorization, authority at event time, safe metadata, publication validation and atomic audit insertion.

## Repositories and transactions

Import through app.models so every relationship target is registered. InvoiceRepository provides bounded, parameterized, dataset-scoped lookup/list operations and stable date/ID ordering. It is not an authorization boundary; callers authorize the dataset. Other entities have no unused CRUD wrappers.

Existing request sessions roll back uncommitted work on close. Use SQLAlchemy's native Session.begin() and begin_nested() for atomic writes/savepoints. Financial writes and audit inserts share a session/transaction; the repository never commits. ORM associations are view-only to avoid competing composite-FK assignments: write IDs explicitly and flush new parents before dependents. A real-DB test covers invoice/audit-row rollback.

## Migration and verification

With package access and Docker established:

```bash
docker compose up --build --wait --wait-timeout 180
docker compose run --rm migrate alembic current
docker compose run --rm migrate alembic upgrade head
docker compose run --rm backend python -m pytest -m 'not integration'
docker compose --profile test run --rm database-tests
```

database-tests is an opt-in, one-shot task. It receives bootstrap credentials only for creating/dropping a generated-name risklens_test_UUID database; the API receives no bootstrap password. Tests install vector in that disposable DB, apply the chain, compare schema/FKs/indexes/checks, downgrade to 0001, and re-upgrade. They never downgrade the application DB. Other integrity fixtures use outer transactions that roll back. Use a dedicated development server, not production.

0002 downgrade drops all 40 tables/data in reverse dependency order and retains vector. Seed rollback refuses to delete referenced roles. For populated deployments, use backups and reviewed forward repairs. There is no populated-table backfill in this migration; production-size behavior is unmeasured.

0004 preserves runtime immutability while permitting an explicitly confirmed reset by risklens_owner with a transaction-local token equal to the target dataset UUID. Queries use public-qualified manifests and a fixed search path. The generator loader/reset code never disables all constraints or truncates the database. Reference rows/audit history remain, and downstream FKs refuse unsafe removal. Readiness and the generator now require 0004; real enforcement is still unverified. See [reset design](DATA_GENERATION.md).

Source-only checks are `.venv/bin/python tests/test_schema_source.py` and Python compileall. See [actual verification](../verification-database.md) and [development commands](../development.md). References: [SQLAlchemy composite constraints](https://docs.sqlalchemy.org/en/20/core/constraints.html), [PostgreSQL numeric values](https://www.postgresql.org/docs/18/datatype-numeric.html), [pgvector Python integration](https://github.com/pgvector/pgvector-python).

## Control execution extension (0005)

A nullable unique `control_execution_runs.fingerprint` deduplicates identical dataset checksum, implementation version/hash, normalized parameters and scope across actors. Old run rows may retain NULL. `employees.bank_account_token` is an optional pseudonymous destination token; missing values are not evidence of no match. The generator is unchanged and does not populate it.

`control_exception_reviews` adds two RESTRICT FKs: (dataset_id, violation_id) → control_violations(dataset_id,id), and reviewer_id → users.id. B-tree indexes cover both. Reviews are append-only for runtime credentials; independent auditor and optimistic previous-review checks are enforced by the service. No finding is automatically created from an exception. Migration downgrade discards reviews/token/fingerprint columns and is appropriate only for disposable testing; back up evidence before any operational repair. PostgreSQL enforcement remains unverified.

See [control execution](../controls.md) and [matrix](../audit/RISK_CONTROL_MATRIX.md).

## Data governance extension (0006)

Three append-only tables preserve bounded upload bytes/parsed staging rows, immutable validation reports, and independent per-row reviews. This is a staging document boundary: JSONB retains malformed source values without forcing them into canonical NUMERIC/FK columns. No operational financial writes or automatic promotion occur. Each upload references a ready immutable dataset, uploading user and optional department. Each run references its upload/requester; each review references its run/reviewer with a bounded source row number checked against actual exceptions by the service. Foreign keys use RESTRICT; attempted dataset reset remains blocked by retained governance evidence.

Seven named FKs and seven matching indexes cover these relationships. Fingerprint uniqueness deduplicates unchanged validation runs. Ten checks bound file hashes/bytes/formats/JSON shapes, fingerprint, review row/decision/rationale. Runtime UPDATE/DELETE is revoked on all three tables; actual grants, clean upgrade, mapper parity, rollback and privilege tests remain unverified. Migration downgrade discards preserved uploads/reports/reviews and is only tested on disposable databases. Production recovery must use forward repair and backups.

## ML scoring extension (0007)

Two tables, seven RESTRICT FKs, seven explicit indexes, six checks and one fingerprint unique constraint extend the schema to 46/132/143 tables/FKs/indexes. Existing model_registry/model_versions/model_evaluations own trained-model lineage; no parallel registry. Durable jobs lock with SKIP LOCKED, publish results/audit atomically, and recover from process death by transaction rollback. Queue state is mutable by the runtime worker; scoring history is application-preserved, not tamper-proof. Reviews revoke runtime UPDATE/DELETE. Replayed successful/failed fingerprints return the original run; failed runs require correcting context/new model or another explicitly versioned request, with no implicit retry loop. New source IDs/model checksum changes create a different fingerprint. Downgrade destroys scoring/review evidence and is tested only in a disposable DB. No migration has run here.

## Enterprise risk extension (0008)

Three tables (risk_policies, risk_change_events, risk_evidence_links) plus additive register/assessment context/scoring columns. Thirteen additional FK associations, fourteen indexes, five unique constraints and fifteen checks bring current source inventory to 49 tables/145 FKs/157 indexes/74 uniques/122 checks. Explicit composite keys protect dataset/risk/assessment and dataset/anomaly-run linkage; flagged-invoice JSON membership and department checks require the owning service. Existing rows are preserved as unconfigured/stale with NULL new assessment fields, never silently rescored.

Policy/assessment/change/evidence/control-mapping histories revoke runtime UPDATE/DELETE. Register edits use row locks, expected versions and atomic event/audit writes, but a compromised runtime database role can still bypass service checks on mutable register rows. Scoring uses Decimal and database formula constraints; financial estimates remain paired NUMERIC(20,4)/currency. No mixed-currency exposure sum or source transaction change.

0008 rollback is destructive to new derived history/context and requires disposable test databases; old core risk/assessment rows survive. Re-upgrade cannot restore dropped history. Apply forward fixes and tested backup/restore in retained environments. The new migration and its disposable workflow/Decimal/grant/rollback test are source only until real PostgreSQL is available.

## Audit workflow extension (0009)

Adds three tables (auditor assignments, attachment bytes, workflow events) and extends existing engagements/findings/evidence/tasks. Eleven FKs, eleven indexes, four unique constraints and eighteen net additional checks produce 52/156/168/78/140 total tables/FKs/indexes/uniques/checks. Replacing the finding-status CHECK is counted once, not as an extra live constraint. New finding-to-closure-evidence FK is deferred in metadata DDL via use_alter, not a deferred integrity check; existing evidence table already exists when migration 0009 adds it.

An engagement row lock/expected version serializes nested finding, response, file and task changes. Immutable event/response/evidence/attachment publication is atomic with mutable state and audit. Department/assigned-role/independent-contributor permissions, flagged source scope and validation freshness also require service checks. BYTEA storage keeps bounded file/evidence/audit writes transactional; no new object-store or broker service. File hashes are not malware screening or proof of evidentiary truth.

Legacy statuses/context remain unchanged and read-only in new APIs; no historical conclusions, progress or signatures are invented. New status default is draft. Empty-schema downgrade/reupgrade is practical; downgrade refuses any v1 workflow engagement rather than erasing its audit trail or mapping new statuses lossy into old ones. Retained environments use backups and forward fixes. None of these migrations/mapper/grant/rollback behaviors has run on PostgreSQL locally.

## Authentication extension — revision 0010

Current model/migration source inventory: **55 tables, 158 foreign-key constraints/relationships, 171 explicit indexes, 80 unique constraints, 146 CHECK constraints**. These are source counts, not evidence of applied PostgreSQL schema. Three new tables separate revocable sessions, refresh-token hash history, and rate counters from P2P/ground-truth data. See DATA_DICTIONARY.md and docs/database-er.mmd. `users.is_demo` has no default password behavior. Existing revisions 0001–0009 are unchanged.

Login counters commit before expensive password verification. Login/refresh lock user then session then refresh record; administration locks its global identity advisory key before target user and session revocation. A reused consumed refresh token revokes its family and commits before returning 401. Role, department, password or activation updates revoke all target sessions in the same transaction as the change and security audit insertion. Requests already authorized in flight may finish; bounded evidence ingestion rechecks after streaming. Cross-department/assignment checks remain in owning domain services. Clean empty downgrade is testable; downgrade refuses session history or demo identities to avoid destroying replay evidence/classification.

## Compliance Copilot extension — revision 0011

Current source: **59 tables / 164 FKs and view-only relationships / 178 explicit indexes / 83 uniques / 153 checks**. Four new immutable embedding/conversation/turn/source-binding tables plus original-document and chunk lineage extensions. Legacy policy rows are not silently marked approved or global; they must be re-ingested as a new version with explicit roles/scope/classification. Existing immutable evidence/source tables and financial schema are unchanged. All prior migrations remain unchanged; 0011 has not been applied here.

Authorized document IDs are selected using role-grant EXISTS plus department, publication, ingestion-version and caller metadata filters. Parent FOR SHARE locks precede vector/context selection and remain through outbound processing/publication; ACL writers lock the same parent FOR UPDATE. Exact pgvector cosine ranking then considers only eligible chunk/profile/dimension rows. No vector ANN index is added to the variable-dimension column. Offline corpus scanning is bounded to 1000 authorized chunks; document selection is capped at 100 with explicit errors instead of silent truncation.

Indexing atomically inserts offline chunks/optional external profile embeddings, publishes document status and appends an audit event. Failure rolls back all derived publication; outbound provider processing cannot be undone. Immutable existing chunk/profile rows make reruns idempotent. Administrator access changes are audited and serialized. Conversation ownership and current document ACLs are checked before history; any revoked source redacts the complete turn. Empty rollback is supported; downgrade refuses copilot-ingested documents, embeddings or conversation history. PostgreSQL execution/concurrency/grant checks remain acceptance gates.

## AI model governance extension — revision 0012

Historical inventory at the governance migration, **62 tables / 173 FKs and view-only relationships / 192 indexes / 85 uniques / 167 checks**. Three additive tables: model_governance (one enrollment/version), model_governance_events (unique revision/history), model_issues (owned AI risks/incidents with independent closure). Existing model_registry, model_versions, model_evaluations, drift_reports and anomaly_reviews remain the canonical artifact/evidence/oversight stores. No status backfill or legacy approval is invented.

Lock model_versions then model_governance for all mutations and inference; expected revisions reject stale writes. Model ownership, policy, card and artifact context are bound to approval. Risk/incident and distribution evidence can suspend approval; outdated reviews also deny inference. ModelStatus remains compatible with the older CHECK enum: Experimental/Under Review → registered, Approved → approved, Deprecated/Retired → retired. Lifecycle meaning resides in the governance enrollment, not an ambiguous rewrite of historical status.

New indexes are on empty new tables; no existing large-table index build. Upgrade bounds lock acquisition to three seconds. Runtime cannot update/delete governance events or drift reports, delete enrollments/issues, or read through the reporting DB role. App-owner privileges and direct privileged DB writes remain outside this application guarantee. Downgrade to 0011 works only while governance enrollment is empty, and leaves the existing drift grants unchanged. Once history exists, it refuses destructive downgrade; use reviewed forward recovery/export instead. All earlier revisions are immutable. **Migration, grants, mapper parity, locking and rollback are authored but not executed locally**; the backend/PostgreSQL environment remains unavailable.

## Analytical views (revision 0014)

`bi_transaction_analysis`, `bi_control_effectiveness`, `bi_risk_assessment`, `bi_audit_findings`, and `bi_remediation_tracking` are read-only PostgreSQL views. They add no tables, foreign keys, or indexes. Their grains are respectively one invoice header, one control execution, one risk with its latest assessment, one finding, and one remediation action. The latest assessment uses deterministic `assessed_at DESC, id DESC`. Views retain `dataset_id` and department context for reporting queries; they do not enforce viewer authorization. See [POWER_BI_GUIDE.md](../audit/POWER_BI_GUIDE.md). Revision 0014 drops the views on downgrade without deleting source records.

## Reporting permissions in revision 0015

Run Alembic as risklens_owner. Revision 0015 revokes the legacy reader SELECT default and removes its grants on owner-created public base tables. The NOLOGIN reader retains SELECT on the five analytical views, which span all departments. Application DML on those views and the migration ledger is revoked. Downgrade withdraws view access without restoring unsafe legacy grants. The change adds no data objects. Review separate grants and role memberships before deployment.

### Revision 0016

Adds `employee_identity_events` with a composite employee FK and two unique constraints. The frozen source guard protects ready snapshots. The dataset loader imports and resets events in dependency order. Existing datasets receive no fabricated history. Downgrade refuses to discard events. Inventory now covers 63 tables and 174 FKs.

### Revision 0017

Report snapshots belong to a user and dataset. One hashed key per owner identifies the job. The database enforces state, content and size consistency. A populated table prevents destructive downgrade. Archive and assess retention before maintenance. The current source inventory contains 64 tables, 176 foreign keys and relationships, 196 explicit indexes, 88 unique constraints and 169 checks as counted by the [source inventory test](../../tests/test_schema_source.py). Migration head 0017 and generator source format 0016 are separate versions.
