# RiskLens AI security review

17 December 2026 · Local source and synthetic runtime checks · Base f73485d with the changes in this workspace

## Release decision

Apply Alembic revision **0015** with the migration owner before starting the updated API. Review any existing memberships in risklens_reader and independently granted privileges. The five analytical views are organization-wide. Only a trusted organization-wide principal should inherit that group. Keep department users on the scoped application endpoints.

No unresolved critical or high finding was identified within the checks below. This review does not establish that every route, dependency or deployment is secure. The environment was a disposable PostgreSQL instance, the compiled React client and local FastAPI. No public system, external model or real financial record was used.

## Findings and changes

| Priority | Risk and impact | Correction and verification |
| --- | --- | --- |
| High | A mismatched enrollment and training department could expose model owner, state and evaluation data through the inventory and history endpoints. | Enforce the training scope and reject conflicting enrollment before pagination and direct access. Verified signed analyst and administrator reads, including multi-department versions and evaluation exports. |
| Medium | A hidden ready dataset produced a different dashboard response from an unknown ID. Private control totals could trigger errors for a risk-only viewer. | Share snapshot visibility across the picker, export and dashboard. Skip private queries for viewers. Regression tests check both 404 responses and independent viewer results with invalid control totals. |
| High | Legacy default SELECT privileges let a member of the reporting group read operational records including users. The installed group is NOLOGIN. Actual external membership or disclosure was not established. | Changed the new-volume defaults and added 0015 to remove owner-table access, future default grants and runtime DML on reporting views and the migration ledger. Tested an upgrade from the former grants, a newly created table, all 62 mapped tables, five view grants and rollback. |
| High | The dashboard and downloaded reports could disclose findings or actions outside an analyst’s responsibility. A finding shared through one task also exposed sibling tasks. | Shared backend queries apply department, active auditor assignment, finding ownership and task assignment constraints. Filtered task history, scoped reports and labeled partial PDFs. Signed-session tests cover private findings, sibling tasks, unassigned auditors, viewer denial and direct ID requests. |
| High | Invoice drill-down could include related data outside department scope. | Restricted linked orders, approvals, multi-department payments and control runs. Verified department and organization payment visibility and withheld organization-wide violation evidence from department users. Restricted model result exports by governance and feature scope. Populated cross-department model exports still need a dedicated end-to-end fixture. |
| High | npm audit identified a high advisory for the locked Zod 4.4.3 dependency, GHSA-mrhx-c7xc-m3w5. | Pinned 4.6.6, updated the workspace lock, reran the audit, production build, component tests and browser journeys. Application-specific exploitability was not established. |
| High functional impact | PostgreSQL rejected dashboard month grouping and unavailable inputs could be counted as passing tests. Denials for nonexistent dataset IDs could fail while writing audit records. | Reused the same SQL expression, counted distinct flagged invoices in SQL, excluded unevaluated records from coverage and avoided invalid audit foreign keys. Checked exact amounts, pass/fail counts, denial status, request correlation and absence of exported data. |
| Medium | Unbounded request bodies and workbook complexity could exhaust resources. | Added pre-parse size/time bounds for JSON writes, a quality upload timeout and workbook encoding, compression, depth and node controls. Tests include chunked bodies, unsafe archives, invalid XML and deep nesting. |
| Medium | Untrusted text could be treated as spreadsheet formulas or ambiguous evidence. | Escape formula prefixes including invisible and full-width variants, remove XML-invalid controls and emit inline text in XLSX. Tests parse CSV, ZIP members and worksheet XML. Citation decoding rejects missing, duplicate or malformed references on answered responses. |
| Medium | A known development prompt could pass the deterministic screen. | Normalize compatibility forms and invisible format characters during detection. Added explicit hidden-instruction and role-impersonation checks. Verified the development failure now blocks before retrieval and simulated a missed block to check evaluator accounting. No sealed final questions were changed or used to claim new generalization results. |

## OWASP-oriented review

- **Access control and identity.** Checked the canonical method/path allowlist, active database membership, scrypt authentication, origin and CSRF checks, short-lived access tokens, refresh replay, deactivation, logout, audit independence and session revocation. Browser access tokens stay in memory. Privileged route denials now emit safe audit metadata. Previously authorized in-flight work can finish. Concurrent refresh across tabs and infrastructure rate limits remain open.
- **Injection and unsafe content.** The transaction and risk APIs now escape literal SQL pattern characters in bound searches. Reviewed SQLAlchemy filters and fixed SQL, export allowlists, client text rendering and parsing. Uploads remain untrusted. Workbook processing rejects DTD/entity declarations, formula cells, unexpected archive paths and external relationships. The PDF text worker uses a fixed Python module, standard input and timeout. Neither these checks nor stored hashes provide malware screening. Deploy parsers with operating-system resource limits.
- **Secrets and configuration.** Tracked environment, key and credential filenames yielded only .env.example. Targeted tracked-file searches for common provider, cloud and private-key patterns found no confirmed credential. Bootstrap now obtains the database passwords from the environment inside psql instead of putting values in the command arguments. Local Compose binds services to loopback. Require HTTPS, secure secrets and restricted proxy configuration before deployment. Full history and ignored local files were outside the secret check.
- **Data and software integrity.** Training tests check temporal splits, group contamination, label maturation and train-only preprocessing. Model loading verifies manifest and artifact hashes. Joblib requires an operator-controlled immutable directory and trusted digest, since a replaced artifact plus matching manifest defeats integrity checks. Maintain independent approval and storage permissions.
- **External requests and logging.** Reviewed offline defaults, fixed provider hosts, disabled redirects, document ACLs, conversation ownership and source revocation. Keep external processing off unless separately authorized. Pattern screens cannot guarantee resistance to indirect instructions or prove source entailment. A database owner can alter audit evidence. Exported files leave session control and require separate retention policy.

## Scanner results

[Redacted evidence](docs/qa-results.json) records package inventories, findings and scope. Scanner findings are observations at run time.

| Tool | Initial observation | Final observation |
| --- | --- | --- |
| npm 12.2.2 audit | One high finding on Zod | 373 dependencies, zero reported advisories |
| pip-audit 2.10.1 | pip 26.1 returned four entries across two IDs, PYSEC-2026-196 and PYSEC-2026-3721 | Upgraded the local environment to pip 26.2. Zero reported in 60 combined package entries and a separate 42-entry base environment check. Counts overlap. |
| Bandit 1.9.4 | 1 medium XML parser warning and 9 low findings | 0 high, 0 medium, 9 low, exit 1. No findings suppressed. |

The remaining Bandit results are two string constants (evaluation status and bearer type), two XML imports (bounded workbook input and worksheet serialization), three assertions in demo seeding and synthetic generation, and a subprocess import and fixed PDF worker invocation. These were reviewed as low priority. The XML code still depends on the standard parser and the current runtime. A scanner no longer matching a call is insufficient evidence of parser safety.

Reproduce from the repository root after [QA setup](TEST_REPORT.md). Run each command separately so that nonzero exits remain visible.

```sh
npm audit --json
uvx --from pip-audit==2.10.1 pip-audit --path .venv/lib/python3.12/site-packages --format json
uvx --from pip-audit==2.10.1 pip-audit --path /private/tmp/risklens-qa-ml --path /private/tmp/risklens-qa-tools --path /private/tmp/risklens-qa-types --path .venv/lib/python3.12/site-packages --format json
uvx --from bandit==1.9.4 bandit -r backend/app ml rag data_generation -f json
```

The measured Python scan used explicit site-package paths including isolated QA tools, ML and the MLflow Skinny distribution. The combined scan included NumPy 2.2.6. A second scan separately checked NumPy 2.5.4 in the base environment. pip-audit warned that its launcher interpreter differed from the active environment. The retained inventories identify the packages actually checked. Optional tracking dependencies were not fully installed. No Docker, Gitleaks, Trivy or OSV Scanner executable was available. Container images, native binaries, production secrets, history and the deployed edge require separate checks.
