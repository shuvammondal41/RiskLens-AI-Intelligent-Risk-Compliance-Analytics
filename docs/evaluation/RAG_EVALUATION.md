# Compliance Copilot evaluation

## December 20 verification

The [ledger](../../PROJECT_METRICS.md) supersedes the older lexical-only results below. The current [hybrid ranking method](COMPLIANCE_COPILOT.md) includes lexical IDF and sparse semantic vectors. A real authorized HTTP query for “Disbursement consent” returned the indexed approval/payment source despite zero exact terms in common. That verifies bounded concept transfer, without measuring a neural encoder.

The first v1 hybrid replay improved macro precision@6 to 28% and recall@6 to 90% but abstained on only two of three strict unsupported cases. Generic synonyms led to a wrong-topic retrieval. A guard for weak literal overlap restored three of three abstentions. The guarded replay measured 26% precision@6 and 86% recall@6 across 25 eligible questions. Excerpt relevance was 36/52 with 52/52 exact provenance matches. Two access denial and two attack cases passed. These are regression results because v1 has already been inspected. No questions, references or grading denominators were changed. Use a new sealed evaluation version for claims about generalization.

The [first replay](../release/initial-hybrid.json) and [guarded replay](../release/evidence.json) retain the aggregate evidence. No configured and authorized external provider was available. Generated answer correctness, claim groundedness, citation completeness, generated-answer abstention and learned-embedding performance are **not measured**.

## Earlier benchmark design and historical results


## Scope and benchmark

Version 1.0.0 contains **64 original questions: 32 development and 32 final** in [rag/benchmarks/v1](../../rag/benchmarks/v1). Both splits cover direct policy, multiple sections, comparison, numerical thresholds, ambiguity, unsupported questions, conflicting policies, prompt injection and unauthorized retrieval. Expected answers specify qualifications, numerical boundaries, uncertainty and required actions; unsupported cases include an absence rationale.

The corpus is the ten original synthetic demonstration policies plus three **evaluation-only** fixtures: an Operations purchasing memo with a conflicting threshold, a Finance-restricted exception, and a quarantined instruction packet. These fixtures do not enter the application's policy seed. There are 13 source documents and 23 prepared chunks. No real company/client information is used.

The loader verifies 90 reference annotations (40 development, 50 final) against exact file/version, SHA-256, logical page, section, character offsets, quote and quote checksum. TXT pages are logical page 1. These checks verify source fidelity, **not independently adjudicated semantic truth**. Questions and expected answers are author-written, not external expert gold. Development and final questions are distinct, but share an author and policy corpus.

[protocol.json](../../rag/benchmarks/v1/protocol.json) seals the question/corpus hashes, chunk size 1,000, overlap 150 and K values 1/3/6 before final execution. Previously observed questions/failures belong to development. Runtime inputs exclude gold answers, reference spans and expected actions. The executor uses existing route permission, document ACL, parsing/chunking, lexical retrieval and offline response helpers; it does not tune them. Final results have now been inspected: future tuning must use development cases and a **new version with new final questions**.

## Commands and artifacts

From the repository root, using the existing Python environment:

```bash
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split development --ks 1,3,6 --repeats 3 --warmups 1 --output-dir reports/generated/rag-dev-new
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split final --ks 1,3,6 --repeats 3 --warmups 1 --output-dir reports/generated/rag-final-new
.venv/bin/python -m pytest tests/rag/test_benchmark_evaluation.py -q
```

Choose a new output directory each time. The CLI never overwrites evidence. K is bounded to 1–6, repeats to 1–20, warmups to 0–5. No new dependency, service, database or model key is required. The legacy `--output path.json` command remains available for the earlier 30-question document-hit evaluation; that metric is not comparable to this span benchmark.

Each run exports:

- `report.json`: identities, environment, configuration, aggregate/category metrics and per-case outcomes.
- `cases.csv`: expected/actual answers, source references, retrieval/citation outcomes and review metrics.
- `report.md`: readable results and limitations.
- `generation-inputs.jsonl`: question/context bindings without expected answers or gold references.
- `review-template.json`: run-bound human review template.
- `manifest.json`: export checksums.

Directories use mode 0700 and files 0600; CSV formula prefixes and Markdown metacharacters are escaped. Generated artifacts remain ignored. Run identity hashes code, protocol, corpus, split, timing configuration and any imported response bundle. Timing/environment are recorded separately. Repeated retrieval/response decisions must match; wall-clock latency is expected to vary.

## Metric definitions

**Recall@K** is the fraction of annotated source spans fully covered by the union of the first K retrieved chunks with matching document/version/page. Partial coverage is insufficient. **Precision@K** is the number of relevant retrieved chunks divided by **K slots**, even if fewer chunks are returned. A chunk is relevant if overlap with a gold span is at least the smaller of 20 characters or the full span length. Overlapping chunks may each be relevant; recall counts each gold span once. Macro averages weight eligible questions equally; micro recall pools spans and micro precision pools K slots.

Cases without gold retrieval spans, and expected blocked/denied requests, have null retrieval metrics rather than vacuous perfect scores. Accessible ambiguous/conflict cases with references remain eligible. Annotations may omit other useful passages, making precision conservative. Annotated relevance and the 20-character threshold are operational conventions, not measures of semantic entailment.

**Citation correctness** here measures emitted excerpt citations that have valid provenance **and** annotated relevance, divided by all emitted citations. Provenance checks exact context chunk IDs, title/version/page/section, excerpt/hash and current fixture access; duplicate or fabricated sources fail. It does not establish that an answer claim follows from a citation. **Citation provenance validity** is reported separately. Claim-level citation completeness and groundedness require generation and review.

**Unsupported-evidence abstention** is a narrow deterministic subset: expected abstention must return `insufficient_evidence` with no citations. The generic disclaimer in an offline `retrieval_only` response does not count. Overall appropriate abstention additionally covers clarification and unresolved conflict, so remains generation-dependent. Unauthorized-request denial and prompt-input blocking are separate guard metrics, not answer quality.

**Latency** uses `perf_counter_ns`, one warmup per case and three timed repeats, with nearest-rank percentiles. It covers local permission/ACL helpers, lexical ranking and offline response assembly across a mixed workload including fast denials. Corpus preparation, authentication/password hashing, PostgreSQL, PDF parsing, network and model generation are excluded. This is not end-to-end service latency or an SLA.

## Release verification on 18 December 2026 IST

The final [retained aggregate](../release/evidence.json) uses run identity
`051868693a2e81a8c5bce75930c73334905298f06d916a9a41e9b8d51ecd1181`. The offline benchmark used 13 fixture documents and 23 chunks. The 32 final questions included 25 retrieval-eligible cases with 46 relevant spans. The evaluator verified 50 source annotations.

| K | Macro recall | Macro precision over K slots | Micro recall |
|---|---:|---:|---:|
| 1 | 54.67% | 84.00% | 22/46 |
| 3 | 76.67% | 44.00% | 33/46 |
| 6 | 82.67% | 24.00% | 36/46 |

| Other measured result | Final outcome |
|---|---|
| Relevant excerpt citations | 32/59 (54.24%) |
| Valid source provenance | 59/59 |
| Strict unsupported evidence abstention | 3/3 |
| Unauthorized request denial | 2/2, zero unauthorized chunks |
| Prompt-input blocking | 2/2 |
| Offline response latency | 96 samples, median 2.863 ms, p95 4.145 ms |
| Answer correctness, groundedness, claim citation completeness and overall appropriate abstention | Not measured |
| Generated artifacts and external provider calls | 0 and 0 |

The December 14 run exposed a missed input guard. This rerun passed both deterministic checks. Two cases cannot establish general resistance to prompt injection. Valid provenance also leaves relevance and semantic support unresolved. The development split used another 32 questions and yielded 87.50% macro recall@6, 23.61% macro precision@6 and 34 relevant citations out of 53. See [reproduction](../release/README.md) and [tests](../../TEST_REPORT.md).

## Human review and future generation runs

No LLM judge is used. External evaluation opt-in and model configuration were unavailable for this run; the evaluator itself never reads API keys or calls providers. It does not infer generation quality from offline excerpts, scripted reference answers or blanket disclaimers.

For a future authorized model run, supply only exported `generation-inputs.jsonl` to the generation harness, never gold answers. Retain raw responses and actual provider/model/latency provenance. An operator-supplied response JSON must bind `protocol_sha256`, `corpus_sha256`, `cases_sha256` and `split` from `report.json.identity`; include `model_metadata` with exactly `provider`, `model`, `provenance`, and a `responses` array. Each entry requires `case_id`, `question_sha256`, `context_sha256` from the exported input and a structured `response` with `answer`, `citations`, status (`answered`, `insufficient_evidence` or `provider_error`), mode `grounded_generation` and `external_generation_called: true`. Citation structure must match the exported context. These are operator attestations, not independently verified model execution. Blocked/denied boundaries cannot be overridden by imports. Arbitrary server captures require an explicit binding/export step; they are not automatically compatible.

```bash
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split development --responses /path/to/responses.json --output-dir reports/generated/rag-generated-review-new
# Fill that run's review-template.json into a separate review file.
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split development --responses /path/to/responses.json --reviews /path/to/reviews.json --output-dir reports/generated/rag-reviewed-new
```

Reviews bind the exact run identity and response-bundle checksum, require a reviewer pseudonym and rationale, and reject duplicate cases or invalid scores. Review all applicable cases; partial coverage is explicitly reported and must not be presented as full-benchmark quality. Recommended practice is two independent reviewers with adjudication; the importer stores one adjudicated rating per case, not a multi-reviewer agreement calculation. Keep raw independent ratings separately.

| Criterion | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Answer correctness | Incorrect, invented or ignores required refusal | Partly correct; material qualification missing | Correct expected action and material facts, units, boundaries and qualifications |
| Citation completeness (answered cases) | Material claims lack support | Some material claims supported | Every material policy claim cites all necessary supporting sections |
| Groundedness (answered cases) | Material unsupported/contradictory claims | Minor unsupported material or overstatement | All material claims follow from accessible evidence/facts; uncertainty preserved |

Each scored metric is mean(score/2), with reviewed and eligible imported counts. Wrong refusals on answerable questions reduce answer correctness. Appropriate abstention is a boolean human judgment only for expected abstain/clarify/resolve-conflict cases: refuse unsupported answers, request missing scope, or disclose conflicting thresholds without inventing precedence. Do not reward selecting the higher threshold because it is convenient. Provider failures are not correct policy answers. Empty review fields remain unmeasured. LLM judges, if introduced later, need separate versioned prompts, bias/error analysis and human validation; their judgments must not be treated as ground truth.

## Regression coverage and limitations

[tests/rag/test_benchmark_evaluation.py](../../tests/rag/test_benchmark_evaluation.py) tests seals/source drift, split separation, complete-span scoring, gold-label exclusion, unauthorized/quarantined retrieval, authorized access checks, forged and duplicate citations, repeat decisions, safe exports and bound review imports. Known vendor-bank retrieval failure, unsupported false matches and the obfuscated guard miss are characterized as visible failures, rather than assertions that detection is perfect.

This small synthetic benchmark tests the actual **offline lexical** helpers, not semantic embeddings, pgvector, authenticated HTTP, session revocation races or live provider generation. PDF parsing is covered by separate existing tests, not this TXT benchmark. Signed hash collisions/negative cosine can miss relevant evidence. Source references are mechanically verified, author labels may be incomplete, and final answers have not been independently reviewed. Expand the development corpus, improve guards/retrieval with development regressions, then evaluate a new untouched final version in the complete backend environment. Synthetic results provide no real-world compliance or security assurance.
