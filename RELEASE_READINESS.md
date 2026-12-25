# RiskLens AI release assessment

**25 December 2026 update.** See the [replacement image and control worker checks](docs/release/WORKER_REMEDIATION.md). Earlier results below describe the original builds. Production remains on hold.

**20 December 2026 IST · Hold production.** Phase 6 remains open. Limit use to isolated demonstrations with synthetic data. [Final audit](docs/release/FINAL_AUDIT_REPORT.md) · [Measured results](PROJECT_METRICS.md) · [Repeat the checks](docs/release/README.md)

## Decision by priority

| Priority | Evidence | Release condition |
|---|---|---|
| Container security | **Blocked.** Final ARM64 rebuild and Trivy inspection found 1 critical and 130 high package occurrences, up from 1 and 123. [All high and critical rows](docs/release/verified-security.json) | Track the Debian libxml2 advisory and remaining high rows. Obtain supported fixes, rebuild, rescan and review actual exposure. No bypass. |
| Internal controls | 20/20 published at 100,000 invoices in 268.602 s. The independent SQL implementation matched 7,175 rule-target pairs. RC-013 and RC-020 now have evidence. | Validate the synthetic assumptions with control owners. Independently adjudicate recipe extras and misses. |
| ML | XGBoost detected 266/480 positives, with 48 extra alerts. Precision 84.71%, recall 55.42%. | Keep research-only status. New feature schema needs a compatible trained and explicitly approved bundle. Assess decision costs, drift and later payment outcomes separately. |
| Retrieval | 36/52 relevant excerpts and 52/52 exact provenance checks. All three strict unsupported cases abstained after a safety fix. | Use a fresh sealed evaluation. External generation, answer truth, groundedness and learned semantic retrieval quality remain unmeasured. |
| Analytics | 15 tested indicators, scope-aware total counts and private Markdown/CSV jobs. Financial totals reconciled to USD 3,368,588,825.8500. | Confirm exemption assumptions, retention and job recovery. Replaying a queued request after interruption requires the original key. |
| Verification | 1,013 Pytest, 83 Vitest and 30 Playwright cases passed. Ruff, cold mypy, lint and production build passed. | Complete independent browser, multi-role accessibility, hosted CI, TLS and operational checks. |

## Deployment evidence and boundaries

- Signed repositories supplied no newer Debian package during the verification. Alpine offered BusyBox r32. The identified fixes were r33 and r35. No scan filters excluded unfixed packages. See [security review](docs/release/SECURITY_REVIEW.md).
- Local Compose production configuration passed validation, build, migration to 0017, non-root startup, health, readiness and an unauthenticated 401 probe on loopback. The private stack and disposable volume were removed. The separate live suite verified a logical restore on the same host. No cloud deployment or publication was performed.
- Before upgrade, back up the database and evidence, drain prior control runs and confirm ML artifact compatibility. Rehearse restore and credential rotation in the target environment. A populated 0016 or 0017 table blocks destructive downgrade. Check [deployment](docs/operations/DEPLOYMENT.md) and [operations](docs/operations/OPERATIONS.md).
- Browser and test evidence covers the tested configurations. It cannot establish complete workflow coverage, independent assurance or production service levels. The 1.20 s KRI call was a single additional on-demand query. The concurrent timing assessment covers the transaction and executive routes.

No measured efficiency improvement, business savings, certification, external provider success, customer adoption or native Power BI file is claimed.
