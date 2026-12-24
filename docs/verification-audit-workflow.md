# Internal audit workflow verification — 2026-12-13

**Shared domain/file/control integration executed; PostgreSQL and authenticated HTTP have not run.** See [workflow and Mermaid diagrams](audit/AUDIT_WORKFLOW.md), [API contract](audit-api.md), and [metrics](../PROJECT_METRICS.md). Simulated audit users are not authenticated real actors or real management/auditor decisions.

## Actual checks and sample

```bash
.venv/bin/python -m pytest tests/audit tests/erm tests/ml tests/governance tests/controls tests/data_generation tests/test_schema_source.py tests/test_env_setup.py -q
```

Final exit 0: **435 passed, 4 skipped in 1.10 s**, including **74 audit cases**. Skips remain real Faker, two opt-in scale cases and unavailable ML-candidate/SHAP smoke. This selected available suite is not a passing backend/API/database suite. Tests cover ordered states/return paths, forbidden skips, assigned-role and independent-author/owner/past-contributor guards, incomplete reports, management responses, task submission/verification, stale closure proof, progress/overdue boundaries, Decimal estimate/unknown pairing, unsafe/malformed/formula/path/size/CSV/text evidence and seeded detector-to-domain-closure reproducibility. A boundary regression for DEL control content initially failed and was fixed; it passes in the final suite. Domain fixtures are not NUMERIC round-trip or SQL authorization evidence.

```bash
PYTHONPATH=backend .venv/bin/python -m app.modules.findings.workflow.sample --seed 42 --output reports/generated/audit-sample-release.json
```

Exit 0 on Python 3.12.13/macOS arm64. Actual RC-001 execution flagged **two duplicate invoice records** and RC-003 flagged **one missing-PO invoice** in the original three-invoice synthetic fixture. It generated **two draft engagement/finding plans** with assigned fictional users and original detected facts. Shared domain/file guards executed the exact trace:

```
draft → under_review → approved → remediation_in_progress → validation → closed
```

Premature closure before task verification was blocked. Responsible-user progress and independent verification/file guards were invoked, then a fresh verification artifact allowed explicit closure. The sample deliberately leaves its plans as draft proposals and records this separate simulated workflow trace; it does not pretend to insert or close records in PostgreSQL. Management response/reviewer actions are explicitly synthetic fixtures. Deterministic generation tests compare same-seed output and changed-seed IDs, excluding measured execution time.

The retained sample measured generation plus detection/domain/file verification at **0.00046225000187405385 s**. This tiny in-memory fixture is not an API/SQL latency, scale, concurrent upload or real audit-throughput benchmark. Earlier initial/verified/final sample artifacts remain retained; release.json identifies the final file-validation source, with hashes in its source_sha256 and reports/generated/audit-checks.json. No dataset regeneration/model training or database write ran.

Ruff check passed, format reported **120 files already formatted**, compileall and `git diff --check` passed. Source-only schema inventory passed: **52 tables / 156 FKs / 156 view-only relationships / 168 explicit indexes / 78 uniques / 140 checks**. The replaced status enum CHECK counts once; old legacy values remain. Dictionary/Mermaid coverage, enum/status-column width and twenty audit source method/path definitions were checked. Static review caught the need to widen the legacy VARCHAR(9) status to VARCHAR(23); migration and a cross-definition source assertion now cover it. Those counts are not live introspection or verified business endpoint results.

## Actual runtime blockers

`uv pip install --python .venv/bin/python '.[dev]' --cache-dir /private/tmp/risklens-audit-uv-cache` exited **2**: PyPI DNS failed while fetching pgvector. No package was installed.

`.venv/bin/python -m pytest tests/backend -q` exited **4** at conftest because fastapi is absent; no backend tests ran. `.venv/bin/python -m mypy` exited **1**, module absent. Docker and psql were not found. No new authentication middleware or bypass was installed; real business routes still deny without trusted identity integration.

Defined but **unexecuted** backend tests cover spoofed-header denial, department IDOR, viewer upload denial before streaming and strict progress transport. The disposable PostgreSQL gate performs empty upgrade/downgrade/reupgrade, seeds canonical duplicate invoices and roles, runs the real detector over SQL-loaded source, persists the detected violation, creates a finding/evidence/response, rejects self-approval, remediates with original bytes, verifies the task, uploads closure evidence and closes. It also checks attachment round trip, history sequence, runtime append-only grants and refusal to downgrade an existing v1 audit trail. This is a test design, not a success claim.

Still required: actual migration/mapper configuration and financial NUMERIC round trip; positive/negative authenticated HTTP; malicious/oversized/time-limited uploads and downloads over the deployed stack; stale version/assignment/role-change races; audit-failure rollback and concurrent transaction behavior; ERM-to-audit evidence access integration; server storage/rate limits, retention/restore and malware policy. No frontend screen changed or frontend tests rerun. CI and secret/dependency scans were not executed. No credentials were added or .env read/changed.

## Retained evidence

Ignored local files: reports/generated/audit-sample-release.json, reports/generated/audit-checks.json and reports/generated/audit-source-verified/ with exact code/config/test/document snapshots and SHA-256 manifest. Frozen prior migrations 0001–0008 remain unchanged; the earlier ERM work was already uncommitted and was preserved. New migration 0009 was authored but not applied. Its rollback refuses v1 engagement data rather than deleting a real audit trail; never reset retained data to force it.
