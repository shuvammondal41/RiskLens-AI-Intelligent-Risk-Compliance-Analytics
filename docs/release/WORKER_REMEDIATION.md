# Backend remediation · 25 December 2026 IST

The public site remains a read-only snapshot. No backend, database, worker or
credentials were published. The older ARM64 scan in
[verified-security.json](verified-security.json) still applies to those older
images. Do not use it to identify a rebuilt image.

## Replacement image checks

[Runtime audit 51757730381](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381)
built commit `874f8df` on AMD64 and ARM64. Trivy 0.69.3 returned **zero critical
and zero high findings** for every image in the table. The workflow scans
saved runtime images without an ignore file or an unfixed-package exemption.
The gate checks that OS results exist before counting findings. Lower severities
remain in the JSON artifacts, which expire after 14 days.

| Runtime | Platform | Local image ID (SHA-256) |
|---|---|---|
| [backend](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381/job/160005380260) | amd64 | `803c28a78227c7bf5e9a45589ec2453b0ddfd48bae9f2623aedcef8e8eaba178` |
| [backend](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381/job/160005380295) | arm64 | `61379a4df61b39eb7be80b6845548d37f543410fabb8e01cb3226797b1133627` |
| [frontend](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381/job/160005379893) | amd64 | `85a87e257f22a67f69a592ec178415242da62f6f26ffacf159b2229f1a1dfdd4` |
| [frontend](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381/job/160005380311) | arm64 | `d092a93a515f58cf283e94e1238860d1736c593af877af462efd567da2d20dd0` |
| [postgres](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381/job/160005380428) | amd64 | `e2edd8714b58622882b8b9d96a39b63db97acd1542c237cf1f982f9233e836bf` |
| [postgres](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730381/job/160005380101) | arm64 | `a4b1b62d9f45c9169b2140171a6b504a3f0701a5f25fff7f64ba6616dbde356f` |

- The Python 3.12 API and workers use the same Wolfi runtime with glibc and libgomp.
  The new base removes the Debian package set implicated in the original report.
- PostgreSQL 17.12 uses the Alpine variant. The build compiles pgvector 1.0.0
  from a pinned upstream commit in a separate stage. Both architectures passed
  extension creation and a half-precision distance test. A source-built extension
  is outside the package inventory guarantee of the OS scan.
- The frontend runtime uses Alpine 3.25.1. The Vercel static bundle is separate.

These are local Docker image IDs on ephemeral CI runners. Rebuilds can receive
different signed OS packages and advisory data. Scan the actual deployment
artifacts again. A passing vulnerability scan does not establish exploitability,
access control correctness or production approval.

## Application checks

Bandit 1.9.4 previously flagged four combinations of constant SQL fragments.
The four invoice queries now use separate SQL literals with narrow projections.
Dataset, department, currency and dates remain bound. A combined query exceeded
the three-second statement timeout during local scale testing. With the final
queries and unchanged timeout, all 15 indicator values matched the retained
[reference](scale.json) on a disposable PostgreSQL 16 ledger of 100,000 invoices.
The slowest statement took 1.79 seconds in that run. This is a single check,
not a latency guarantee.

The scan of backend/app, ml, rag and data_generation covered 19,980 lines.
It returned 0 high, 0 medium and 9 low findings with no skipped tests, errors
or suppression comments. Bandit exits 1 because the low findings remain.

```sh
uvx --from bandit==1.9.4 bandit -r backend/app ml rag data_generation -f json
```

[Hosted CI at 874f8df](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757732416)
passed the backend, container, frontend and dependency checks. The logs show 957
Python unit and other non-integration passes, 2 skips, 54 PostgreSQL integration
passes, 83 component tests, 18 browser journeys and 6 static demo journeys.
These totals describe this workflow only. The image audit and full-scale worker
test are separate workflows.

## Control worker

Version 6 fetches columns by rule with a server-side cursor, aggregates signed
receipt quantities in PostgreSQL, and indexes split orders by supplier, requester,
department and currency. Repeated dimensions share up to 4,096 values within
each job. The original snapshot interface remains available to
other consumers. The new integration check compares the projected evidence,
unknown cases and exposure with full snapshots for all 20 rules in both
organization and department scopes.

The worker benchmark separates generation and database loading from queue execution.
It measures one process across the 20 jobs and compares every output set with
independent SQL and the retained synthetic reference. The generator, PostgreSQL,
API and model training are outside the worker RSS measurement. The original
1,680,146,432-byte observation was for the separate offline evaluator.

The [first constrained run](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51755764199)
processed the queue in 486.59 s with peak process RSS of 504,504,320 bytes.
This left little room for variation. The second revision narrows the approval
fields per rule and reuses repeated strings. Each run uses a fresh, isolated
database with 100,000 synthetic invoices, seed 20261216 and the 2025 reporting
window. Job order can vary.

### Final constrained run

[Job 160005380124](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/actions/runs/51757730300/job/160005380124)
at `874f8df` passed. The process read the active Linux cgroup values before work
began. Its CPU quota was 10,000 μs per 100,000 μs period, memory was limited
to 512,000,000 bytes and swap was disabled.

| Measurement | Result |
|---|---:|
| Completed queued controls | 20 of 20 |
| Elapsed queue time | 652.692 s |
| Peak worker RSS | 440,721,408 bytes |
| Independent SQL matches | 7,175 |
| Extra or missed rule-target pairs | 0 |
| Per-rule counts and target digests matching [scale.json](scale.json) | 20 of 20 |

Worker implementation SHA-256 `3e7091c4c5c5668096e2e233c4502e1803a7e3e2caa927f94b90faf001fd6700`.

Peak process RSS was 63,782,912 bytes lower than the first constrained run.
The final run took 166.10 seconds longer. These were individual observations on
separate runners with different queue orders. RSS and total cgroup usage differ.
Neither observation establishes throughput under concurrent requests.

## Reproduction and rollout

- Run the [worker budget workflow](../../.github/workflows/worker-budget.yml)
  on a disposable Linux runner with cgroup v2. It checks the active CPU quota,
  memory limit and swap limit before processing. The timer excludes ingestion,
  queue submission and reference SQL. The standalone command
  `python tests/local_qa.py worker-budget` with the [QA prerequisites](README.md)
  tests the same queue locally without enforcing container limits.
- The [runtime audit](../../.github/workflows/runtime-audit.yml) builds and scans
  each platform independently. Rerun it on candidate images before rollout.
- Follow the [upgrade instructions](../operations/DEPLOYMENT.md#upgrade-considerations)
  for queued jobs and database migration. Keep the earlier data volume intact.
- Production remains on hold. The isolated worker test does not establish that
  a single free web service can also host the API, training, anomaly processing
  or the database. There was no hosted Render or Neon trial. The
  [remaining release checks](../../RELEASE_READINESS.md) still apply.
