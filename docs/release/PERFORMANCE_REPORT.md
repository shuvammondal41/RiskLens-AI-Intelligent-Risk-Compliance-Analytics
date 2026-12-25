# RiskLens AI performance report

**25 December 2026 update.** See the [replacement image and control worker checks](WORKER_REMEDIATION.md). Earlier results below describe the original builds. Production remains on hold.

## Measurement conditions

Synthetic seed 20261216, generator 1.1.0, migration 0017. Apple M4 with 10 CPU cores and 16 GiB memory, ARM64 macOS 27.2.1, Python 3.12.13 and PostgreSQL 16.2 with pgvector on a private Unix socket. Benchmarks were native and timing calls used a monotonic clock. Other local work may affect timings. Independent production image probes are separate.

[5,000-invoice samples](small.json) · [100,000-invoice samples](scale.json) · [Benchmark](../../tests/benchmark.py) · [Reproduction](README.md)

All figures below are milliseconds. Warmups are excluded. The collector uses nearest-rank p95 only for at least 20 timed calls. A single observation is not a tail estimate.

| Workload | Calls 5k / 100k | Warmups | 5k median | 5k p95 | 100k median | 100k p95 |
|---|---:|---:|---:|---:|---:|---:|
| Synthetic generation | 3 / 1 | 0 | 406.775 | — | 7,578.922 | — |
| Load and commit | 1 / 1 | 0 | 2,520.940 | — | 61,307.041 | — |
| RC-003 application worker | 1 / 1 | 0 | 493.331 | — | 11,168.176 | — |
| RC-003 reference SQL | 50 / 50 | 5 | 2.728 | 2.882 | 89.909 | 92.095 |
| Transaction API | 50 / 50 | 5 | 4.475 | 4.942 | 17.835 | 18.435 |
| Executive dashboard | 30 / 30 | 3 | 8.472 | 11.411 | 53.882 | 55.067 |
| K01–K15 on demand | 1 / 1 | 0 | 57.496 | — | 1,201.519 | — |
| Audit PDF | 30 / 30 | 3 | 5.228 | 5.951 | 30.023 | 31.319 |
| Inference, 100 prepared rows | 100 / 100 | 5 | 1.204 | 1.355 | 1.225 | 3.131 |
| Offline policy demo | 50 / 50 | 5 | 2.245 | 2.450 | 2.516 | 2.893 |

## Scope and interpretation

- Generation excludes export and validation. Loading used batches of 1,000. The larger ledger contains 1,125,368 rows. The QA owner analyzed the fresh tables before timing queries. The source, committed invoice totals, API and parsed report reconciled to USD 3,368,588,825.8500.
- The RC-003 reference query checks missing order IDs. The worker also loads a source snapshot, calculates exposure and persists evidence. Full persisted execution including RC-003 and the other 19 jobs took 10.704 s at 5k and 268.602 s at 100k. This is a sum of measured stages, excluding verification and independent SQL comparisons. Each full rule set was measured once per size.
- Offline detection at 100k took 37.550 s. The full evaluator had wall time 43.28 s and peak RSS of 1,680,146,432 bytes. These observations fall within the proposed five-minute NF08 criterion on this machine. Persisted peak RSS was not measured.
- Serial transaction requests fetched 50 rows at offset 50,000 in the large ledger. The opt-in total count was reconciled separately. The PDF timing includes the scoped API and document encoding. KRI-1 is loaded separately on demand. The 1.20-second indicator call is outside the NF07 mix.
- Inference uses a separate 100-tree single-threaded Isolation Forest fit to pre-October observations. It excludes raw feature construction, HTTP and training. The ten-policy offline demo includes file preparation. The distinct v1 regression evaluation measured 96 calls after corpus preparation with p50 2.836 ms and p95 3.606 ms.

## Mixed load

Ten authenticated administrators made synchronized requests in two warmup waves and ten measured waves. Each wave split five transaction and five full-period dashboard calls with roles alternated between waves. Transaction median/p95 were 65.154/79.499 ms and dashboard median/p95 were 103.525/109.608 ms. No failures occurred in 100 timed requests. The large raw file includes index names and samples. This meets the proposed one-second NF07 threshold in this in-process TestClient workload. It excludes proxy, TLS and browser effects. Sustained throughput, larger concurrency, manual processing speed and business savings remain unmeasured.
