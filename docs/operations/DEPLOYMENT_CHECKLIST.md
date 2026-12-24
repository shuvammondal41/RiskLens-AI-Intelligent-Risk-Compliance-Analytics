# Zero-budget deployment checklist

**20 December 2026 IST · Local rehearsal only. Production HOLD.** Target ₹0 per month for a personal static portfolio within Hobby allowances. The rehearsal used local services. Source code is now on GitHub. Public hosting and production approval are separate decisions.

## Before any publication

- [x] Compare GitHub with the checkout. Remote `main` and local starting HEAD were both `7784f2add83da77bf82842a2c75fad2f8b9c0432`. A temporary remote clone confirmed ten commits. The audited application changes including revisions 0016 and 0017 were local working-tree changes.
- [x] Inspect the root npm workspace, single active `package-lock.json`, Vite client and Docker builds. The rehearsal found an obsolete lockfile and an earlier benchmark. The old lockfile remains in Git history and the [earlier timings](../archive/qa-benchmark-7784f2a.json) are archived separately.
- [x] Review tracked files and history. Only `.env.example` and the reviewed synthetic audit PDF matched the environment and archive inspection. Keep raw records, provider secrets, database archives, deployment state and generated assets out of Git.
- [x] Check Git blobs and scan with redaction and no ignores. The history and source scans flagged eight and seven reviewed false positives respectively. The static build had zero matches. See [security review](../release/SECURITY_REVIEW.md).
- [x] Reproduce the static snapshot and compare the PDF bytes. Review [source boundaries](../portfolio/PORTFOLIO_DEMO.md).
- [x] Rehearse both builds and test browser navigation on loopback. Confirm no demo API requests or backend dependencies.
- [x] Review container package candidates and static findings. Keep all unresolved security gates open.
- [ ] Confirm approval before publishing a hosted demo. Recheck `git fetch origin` and `git log --left-right --oneline HEAD...origin/main`. If remote work exists, reconcile it and rerun checks. Never force-push.
- [ ] After approval, confirm free-plan eligibility and use [Vercel settings](VERCEL_DEPLOYMENT.md). Verify hosted routing, CSP and downloads separately. Inspect preview access before sharing the URL.
- [ ] Keep the API private. Resolve the [production blockers](../../RELEASE_READINESS.md), rehearse restore, verify TLS and run the full operational acceptance process separately.

## Verification ledger

| Local check | Measured result |
|---|---|
| PostgreSQL/pgvector Pytest | 1,013 passed in 49.94 s, two warnings for TestClient deprecation and a small Isolation Forest fixture |
| Vitest | 83 passed in 12 files |
| Playwright with application fixtures | 18 passed in 42.6 s |
| Playwright with API, worker and database | 12 passed in 43.8 s. Restore reconciled 120 invoices, USD 290,981.7100, 11 documents and revision 0017 |
| New static Playwright | 6 passed in 3.3 s on the final rerun, three journeys each at 1440×900 and emulated 375×812 |
| Static checks | Five output files. HTML, JS, CSS, Inter font and byte-identical two-page PDF. No API or off-site requests, mutation forms, authentication cookies, browser errors or page-level horizontal overflow observed across the exercised flows |
| Build checks | Frontend lint, both TypeScript checks, both Vite builds, Ruff checks and formatting of 199 Python files passed |
| Evidence regeneration | Snapshot SHA-256 `45514b88c3d042a352ac2780301fa0655affca8cb11415a04d49be61a317eaf5`. Existing [application metrics](../../PROJECT_METRICS.md) unchanged on rerender |
| Security | [Review and exceptions](../release/SECURITY_REVIEW.md). Production blocked by 1 critical and 130 high package occurrences in the last image inventory |
| API footprint | [Three local startup measurements](RENDER_DEPLOYMENT.md). Remote resource consumption unmeasured |

The 1,126 original cases and six separate portfolio cases total 1,132 passes across suites. Reruns are counted once. No deployment result is inferred. Real mobile hardware, hosted builds and accessibility certification remain unverified.

## Repeat the local checks

To render the historical metrics, use the [matching source revision](../release/README.md#render-retained-results).

Follow [QA prerequisites](../release/README.md) including Python 3.12, pgserver, PYTHONPATH and Darwin OpenMP setup. Use a fresh checkout and a private test environment. The live suite starts its own loopback server. Chrome is optional if Playwright Chromium is installed instead.

```sh
npm ci
npm run lint
npm test
npm run build
npm run build:portfolio
export PLAYWRIGHT_CHANNEL=chrome
npm run test:e2e -- --reporter=line
npm run test:portfolio -- --reporter=line
ruff check backend tests data_generation ml rag infra scripts
ruff format --check backend tests data_generation ml rag infra scripts
python tests/local_qa.py -q -ra --tb=short
python tests/local_qa.py live
git diff --check
```

The local run used `npm ci --offline` with a populated lockfile cache. An initial in-place TypeScript process stalled while files in the original dependency tree were cloud-evicted. It was stopped. A clean dependency install and the subsequent checkout reinstall both built successfully. npm 12 reported an unapproved optional fsevents install script. No script policy was relaxed. A local Git history traversal also stalled on cloud-backed objects, so a fresh GitHub clone supplied the independent history check.

Run `uvx --from bandit==1.9.4 bandit -r backend/app ml rag data_generation`, `gitleaks git --redact --gitleaks-ignore-path /dev/null` and `gitleaks dir frontend/portfolio-dist --redact` separately. Preserve nonzero findings and investigate them. A passing static UI check does not clear the server release gate.
