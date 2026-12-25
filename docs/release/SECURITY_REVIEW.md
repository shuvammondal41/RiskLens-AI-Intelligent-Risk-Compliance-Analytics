# RiskLens AI security review

**25 December 2026 update.** See the [replacement image and control worker checks](WORKER_REMEDIATION.md). Earlier results below describe the original builds. Production remains on hold.

## Earlier disposition · 20 December 2026 IST

**Production remains blocked.** The [December 20 advisory inventory](verified-security.json) contains the three ARM64 runtime image IDs, scanned config digests, scanner report hashes, all severity counts and every high or critical package occurrence. Previous scans remain as historical evidence. Use the latest result for release decisions.

| Image | Critical | High | Medium | Low | Unknown |
|---|---:|---:|---:|---:|---:|
| Backend | 0 | 51 | 83 | 70 | 11 |
| Frontend | 0 | 6 | 6 | 3 | 0 |
| PostgreSQL | 1 | 73 | 167 | 150 | 14 |

The [original scan](final-security.json) counted 1 critical and 123 high occurrences. The [December 18 rebuild](rescan.json) counted 126 high, including three additional Alpine package matches. The refreshed December 19 UTC advisory database identified CVE-2026-154739 and CVE-2026-154740 in libsqlite3-0 in both Debian images, adding four high rows. The December 20 IST no-cache rebuild had the same 130 high occurrences as the pre-upgrade image set on that database. Severity is per package and advisory. Reachability was not established.

- PostgreSQL retains CVE-2026-6653 in libxml2. The installed Debian build `2.12.7+dfsg+really2.9.14-2.1+deb13u3` was the signed candidate. Trivy listed no fixed version for the critical or high Debian rows. Both Debian images reported zero pending signed upgrades.
- Alpine 3.24 offered BusyBox `1.37.0-r32`. CVE-2026-38754 and CVE-2026-124747 affect busybox, busybox-binsh and ssl_client. Trivy lists r33 and r35 respectively. The configured index and three alternate official mirrors checked during investigation did not provide those fixes. Require a supported version addressing both advisories.
- Re-pinned Python 3.12 slim trixie and Node 24 bookworm slim using verified digests. The images reported Python 3.12.16 and Node 24.24.0. The PostgreSQL/pgvector and Alpine digests still matched supported tags. Debian maintenance applies the complete supported upgrade set. No mixed-release libraries or advisory exclusions were used.
- Package checks on December 18 and 20 found zero reported advisories across 77 resolved Python dependencies and 373 npm entries. Bandit 1.9.4 exited 1 with four medium B608 observations and nine low findings. Manual review traced the four observations to concatenated constant SQL fragments in indicators.py. Dataset, department, currency and date inputs are bound parameters. No externally supplied SQL or identifiers are interpolated. Keep the scanner results visible and recheck on query changes.
- Snapshot IDs are owner-bound. Requests validate the dataset and engagement, rendering checks current roles, and downloads verify both hash and current authorized projection. Tests deny unrelated readers, mutated content and viewers. The 12-per-hour creation bound and 8 MiB size cap do not establish safe sustained concurrency. Review retention, rate limits, backup encryption and stale job handling before release.

### Static portfolio review · 20 December 2026 IST

The signed package refresh on the three image IDs above found no pending Debian upgrades or newer Alpine BusyBox than r32. The critical libxml2 candidate was still deb13u3. This was a package availability recheck against the existing image inventory, not a new advisory scan. **1 critical and 130 high findings remain open.** The static portfolio does not run any of the three containers.

Bandit 1.9.4 again exited 1 across backend/app, ml, rag and data_generation with 4 medium and 9 low findings and no skipped tests. B608 at lines 45, 73, 92 and 147 of [indicators.py](../../backend/app/modules/reporting/indicators.py) covers HEADER, BANK, MATCH and BALANCES. Each concatenates the constant INVOICES CTE with fixed text. The execution loop selects a fixed statement list and passes a separate parameter dictionary after role and scope validation. No user input reaches the SQL structure. Retain the observations and repeat review on changes.

An unsuppressed redacted Gitleaks 8.24.3 history scan exited 1 on the ten remote commits. Seven generic-key matches in docs/qa-results.json reproduced exactly as SHA-256 hashes of the files at 7784f2a. The eighth at bb7fd0a in RAG_EVALUATION.md line 106 was explanatory prose. No credentials were identified in those matches. The current 470-file candidate returned the same seven file-hash matches (exit 1). Scanning the isolated static output returned zero matches (exit 0). All three scans used the installed scanner with a read-only mount, disabled networking and an empty ignore path. No new ignore fingerprints were introduced for portfolio code.

The [portfolio build](../../frontend/portfolio/vite.config.ts) excludes normal application routing and session modules. The [output check](../../infra/portfolio/bundle.mjs) limits emitted files, checks sensitive markers and pins the PDF digest. The static response policy denies outbound connections, framing and form submission. Local desktop and mobile tests monitored requests during navigation and download. These checks reduce accidental disclosure risk. Generated content still requires review before publication.

### Historical evidence follows


## Final audit on 18 December 2026 IST

Local checkout based on `7784f2a` plus the release changes. Review covered role declarations against OpenAPI, record and related-object scope, session checks, untrusted inputs, evidence release, source handling, dependency reports and deployment defaults. The prior review below records earlier fixes and scans.

| Current check | Outcome |
|---|---|
| Explicit route grants | 104 protected method/path pairs, including own identity. Three public session actions and two operational probes are outside the mapping. |
| npm audit | 373 dependencies in the audit summary. Zero advisories returned. |
| pip-audit 2.10.1 | 77 resolved packages reported for this environment, no known advisory returned. |
| Bandit 1.9.4 | Exit 1. Nine low findings, zero high or medium. Three assertions, two constant matches, two XML import warnings and two subprocess warnings. |
| Secret review | Tracked environment and credential filename review found only the example file. A targeted tracked-source signature search found no matching key material. History and runtime package results appear below. |

The current checks used `npm audit --json`, `uv export --locked --all-extras --no-emit-project --format requirements-txt` with pip-audit's hash-required, no-pip mode, and `bandit -r backend/app ml rag data_generation`. The scanner result describes the checked inputs at run time. Optional QA tools, container packages, repository history and deployed infrastructure have separate risk.

The anomaly evaluation route now grant-checks administrators and auditors consistently. The query for department choices stays within visible records. The Copilot rejects ambiguous or fabricated citations and new numbers without quoted support. Free-form provider text cannot turn a genuine quotation into a contrary published claim. Access controls, source relevance and malicious-content filtering remain independent concerns. The benchmark covered only two adversarial inputs. Paid provider behavior remains untested.

Before a production pilot, verify proxy identity handling. A shared proxy address can exhaust the IP login bucket across different users. Test rate limits and trusted forwarding end to end. Review file-parser isolation, repeat image and secret scans at release, restrict read-only model mounts to trusted artifacts and obtain a separate review for real personal data.

## Container and secret review · release blocked

The original runtime images and the reviewed builds were exported locally and scanned offline with Trivy 0.69.3 on linux/arm64 using the same advisory database. Counts are package and advisory occurrences. Several packages can share an advisory. Scanner severity alone cannot establish that a particular code path is reachable. [Image IDs, reports and unresolved packages](container-review.json)

| Image | Original critical | Original high | Reviewed critical | Reviewed high |
|---|---:|---:|---:|---:|
| API and worker | 5 | 105 | 0 | 49 |
| PostgreSQL and pgvector | 20 | 182 | 1 | 71 |
| nginx frontend | 3 | 66 | 0 | 3 |

The original images failed the release review. A first base refresh still left the nginx package pinned to 1.30.6. The final build installs nginx 1.30.9 from signed Alpine packages, permits only HTTP or HTTPS for the proxy scheme, preserves the nginx variables during substitution and runs as UID 101. Debian updates addressed available API package fixes. The database starts as postgres and omits the unnecessary root privilege-switching executable. The CI bootstrap environment excludes the application signing key.

- **Hold production release.** The database image retained a critical libxml2 finding (CVE-2026-6653). Trivy identified no fixed version for that row or the remaining 120 high backend and database rows. The three high frontend rows identify BusyBox, its shell and ssl_client. Trivy named 1.37.0-r33. The checked signed Alpine 3.24 repository offered 1.37.0-r32. Obtain supported updates or a documented security disposition and repeat the scan. Build intermediates, other architectures and running cloud infrastructure were outside the image checks.
- **Gitleaks 8.24.3** initially exited 1 with eight alerts across the ten commits in the local history. Seven values exactly matched SHA-256 hashes recomputed from source files at commit 7784f2a. One matched ordinary wording about forged and duplicate citations at bb7fd0a. The eight entries in `.gitleaksignore` bind only those historical fingerprints. The history rescan returned zero remaining findings. An unfiltered working-file scan still identifies the seven historical source hashes in `docs/qa-results.json`. Their values were verified individually. There is no blanket path exclusion. Key-pattern checks also covered compiled assets.
- Runtime probes verified non-root processes, nginx configuration, a 401 response for anonymous identity access, a 404 for the production schema route and a 405 with no cross-origin grant for an untrusted preflight. The local proxy did not exercise public TLS termination or per-client forwarding.

## Earlier review on 17 December 2026

The following record applies to the earlier source review based on `f73485d`.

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

[Redacted evidence](../qa-results.json) records package inventories, findings and scope. Scanner findings are observations at run time.

| Tool | Initial observation | Final observation |
| --- | --- | --- |
| npm 12.2.2 audit | One high finding on Zod | 373 dependencies, zero reported advisories |
| pip-audit 2.10.1 | pip 26.1 returned four entries across two IDs, PYSEC-2026-196 and PYSEC-2026-3721 | Upgraded the local environment to pip 26.2. Zero reported in 60 combined package entries and a separate 42-entry base environment check. Counts overlap. |
| Bandit 1.9.4 | 1 medium XML parser warning and 9 low findings | 0 high, 0 medium, 9 low, exit 1. No findings suppressed. |

The remaining Bandit results are two string constants (evaluation status and bearer type), two XML imports (bounded workbook input and worksheet serialization), three assertions in demo seeding and synthetic generation, and a subprocess import and fixed PDF worker invocation. These were reviewed as low priority. The XML code still depends on the standard parser and the current runtime. A scanner no longer matching a call is insufficient evidence of parser safety.

Reproduce from the repository root after [QA setup](../../TEST_REPORT.md). Run each command separately so that nonzero exits remain visible.

```sh
npm audit --json
uvx --from pip-audit==2.10.1 pip-audit --path .venv/lib/python3.12/site-packages --format json
uvx --from pip-audit==2.10.1 pip-audit --path /private/tmp/risklens-qa-ml --path /private/tmp/risklens-qa-tools --path /private/tmp/risklens-qa-types --path .venv/lib/python3.12/site-packages --format json
uvx --from bandit==1.9.4 bandit -r backend/app ml rag data_generation -f json
```

The measured Python scan used explicit site-package paths including isolated QA tools, ML and the MLflow Skinny distribution. The combined scan included NumPy 2.2.6. A second scan separately checked NumPy 2.5.4 in the base environment. pip-audit warned that its launcher interpreter differed from the active environment. The retained inventories identify the packages actually checked. Optional tracking dependencies were not fully installed. No Docker, Gitleaks, Trivy or OSV Scanner executable was available. Container images, native binaries, production secrets, history and the deployed edge require separate checks.

## Final rerun and release decision · 18 December 2026 IST

**Hold production.** [Final image and scanner evidence](final-security.json) records the rebuilt arm64 images and report hashes. Trivy 0.69.3 used the advisory snapshot dated 17 December 19:10 UTC. The three archives matched Docker's inspected manifest digests and Trivy's image configuration digests. The backend had 49 high rows, the frontend had three high rows and PostgreSQL had one critical and 71 high rows. The signed Debian repository offered the installed libxml2 build as its latest candidate. Alpine offered BusyBox 1.37.0-r32. The scanner identified r33 for its three high rows. These are package occurrences, with reachability and runtime impact still subject to review. Obtain supported fixes or formal security disposition before release.

Reproduced the role deadlock on task creation. The route previously required an auditor and the domain required the owning analyst. Restricted the route to analysts, retained object ownership checks and verified separate reviewer authority, denied author approval and original attachment downloads. Copilot now resets external consent after submission and clears prior draft facts on conversation changes. No external provider request was used for validation.

Gitleaks 8.24.3 exited 1 on the final nonignored source snapshot. The seven generic-key matches in `docs/qa-results.json` exactly matched SHA-256 digests recomputed from the corresponding files with `git show 7784f2a:PATH`. No new suppression was added.

Bandit returned exit 1 with nine low findings and no scanner errors. The application dependency checks returned zero reported advisories on the 77 Python and 373 npm entries checked. These results do not clear the container findings.
