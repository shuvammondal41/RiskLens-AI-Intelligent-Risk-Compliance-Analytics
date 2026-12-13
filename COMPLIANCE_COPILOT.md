# RiskLens AI Compliance Copilot

The copilot researches **authorized uploaded policy evidence**. It never approves a payment, confirms fraud, certifies compliance or creates an approved audit finding. Generated findings, gaps and recommendations require human review. The ten policies in `data/policies/` are original text for fictional Northstar Demo Services; they are not client documents or proprietary company policies.

Source implementation includes ingestion, PostgreSQL/pgvector retrieval, Gemini/OpenAI adapters, private history and a `/copilot` screen. **Verified locally:** TXT parsing/chunking, lexical retrieval, citation/security/provider-contract tests with mocked transports, the offline walkthrough/evaluation, frontend tests/build/lint and source inventory. **Not verified:** real PDF positive extraction, live providers, authenticated HTTP/PostgreSQL/migration/concurrency behavior or full strict mypy. See [verification](docs/verification-copilot.md).

## Architecture

```mermaid
flowchart LR
    Browser[Authenticated React UI or API client] --> API[FastAPI copilot boundary]
    API --> ACL[Current identity + explicit route roles + document roles/department]
    API --> Validate[Bounded filename MIME signature and file validation]
    Validate --> TXT[UTF-8 TXT parser]
    Validate --> PDF[Disposable CPU/memory bounded pypdf process]
    TXT --> Pages[Original bytes + SHA256 + page text + parser metadata]
    PDF --> Pages
    Pages --> Chunks[Versioned page-local overlapping chunks]
    Chunks --> Hash[Always-local lexical hash vectors]
    Chunks --> Consent[Explicit external processing approval]
    Consent --> Emb[Gemini or OpenAI embedding adapter]
    Hash --> DB[(PostgreSQL + pgvector)]
    Emb --> DB
    ACL --> Eligible[Eligible published document IDs and source locks]
    DB --> Eligible
    Eligible --> Retrieval[Exact cosine SQL or bounded offline ranking]
    Retrieval --> Context[Bounded source-diverse context]
    Context --> Local[Offline cited excerpts + explicit limitation]
    Context --> LLM[Optional fixed-host structured generation]
    LLM --> Verify[Strict schema + allowed IDs + exact quote/hash validation]
    Verify --> Result[Answer + citations + excerpts + uncertainty + review flag]
    Local --> Result
    Result --> History[Owner-private history with immutable source bindings]
    History --> Recheck[Recheck current ACL before replay; redact revoked turns]
```

One modular backend and one existing database; no additional broker, vector service, agent framework or model-controlled tools. Pure parser/chunker/retrieval/provider/answer code is in `rag/`; authenticated persistence is in `backend/app/modules/intelligence/copilot/`. Four new tables plus existing document/chunk extensions are in migration 0011. Source inventory: 59 tables / 164 FKs / 178 explicit indexes; these are not applied database counts.

## Ingestion and lineage

Administrator upload accepts raw PDF or plain-text bytes with explicit metadata. Files are 1 byte–5 MiB, with plain filenames, format/MIME checks, at most 100 pages and 100,000 extracted characters. Text is UTF-8, preserving original bytes/checksum; the only text decoding transformation is optional UTF-8 BOM handling. Plain text has logical page 1. PDFs must be unencrypted, contain extractable text, and exclude forms, names/actions and annotations under the conservative parser policy. No OCR or Office files. Empty PDF pages are recorded, not invented as extracted content.

PDF extraction runs in a disposable Python process with a ten-second parent timeout, five CPU seconds, and a 512 MiB address-space limit on Linux. macOS gets CPU/wall limits but not the Linux memory cap. Parser output/expanded text is bounded; stderr is discarded rather than logging document contents. This is resource isolation, **not a full sandbox or malware scanner**. Current positive PDF extraction test is skipped because pypdf could not be installed locally.

Documents are immutable versioned uploads. Metadata stores uploader, title/key/version, department/category, classification, external approval, source bytes/hash, parser version, page text, extraction/security flags and ingestion time. Legacy records are excluded until explicitly re-ingested with this metadata. Obvious instruction/secret/PII patterns quarantine a document in draft; indexing rejects flagged content. Classifier false positives require review/new corrected version, not silent deletion or text replacement.

Chunks never cross page boundaries. Defaults are 1,000 Unicode characters with 150-character overlap and a word boundary preference, capped at 128 chunks per document. Each stores exact page-local start/end, detected section heading, checksum and chunker version. Unknown sections remain null. Original page text is recoverable; a hash is not proof of policy validity.

Indexing always stores deterministic 256-dimensional local lexical-hash vectors in existing document chunks. An optional separate embedding profile stores normalized provider vectors by provider/model/dimensions without replacing local vectors. Indexing is atomic and repeatable: existing chunk/profile rows are reused, and failed publication rolls back database writes. Source/model changes require explicit versions/profiles. Failed outbound processing cannot undo data already sent with consent.

## Retrieval and authorization

Administrators upload/index/change ACLs; analysts and auditors may list/query/read only explicitly authorized published policies. Executive Viewer access is denied under the existing read-only reporting scope. Even administrators have an explicit document grant; uploads must retain that grant. Department-specific policies also require matching scope for non-admins; global policies still require a role grant. No client actor/role header or arbitrary SQL/filter field is accepted.

Role-grant EXISTS, department, ingestion version, publication state, document IDs/key/version and category filters apply **before vector ranking**. External retrieval uses exact pgvector cosine distance over matching embedding profiles/dimensions. It does not fetch an unfiltered ANN pool and then attempt to hide unauthorized results. Query limits are explicit: at most 100 eligible documents; offline retrieval at most 1,000 authorized chunks; up to six context chunks, with source diversity. Overflow requires narrower filters rather than silently dropping rows. No ANN performance/latency claim is made.

Offline ranking uses deterministic hashed bag-of-words cosine plus actual token overlap. A longer question needs at least two shared terms and 20% query-term coverage; hashing collisions alone are not relevance. It is **lexical, not semantic retrieval**: synonyms, negation and policy interpretation can fail. External cosine threshold 0.25 is illustrative and uncalibrated. Comparison requires exactly two selected document versions and citations to both; summaries require explicit document selection. Gap/finding generation abstains without supplied business-condition facts.

Parent document share locks protect selection through generation/publication; ACL changes take an update lock on the same parent. Runtime cannot modify source content, chunks, embeddings, turn responses or source bindings. A timestamp-only update grant on conversation rows supports PostgreSQL row locking; ownership is immutable. Owner checks apply to every history request, with no administrator bypass. Each turn binds all retrieved sources; revocation or source withdrawal redacts the whole saved turn, including its question, before its saved text is even loaded for replay. User/role changes are rechecked on new HTTP requests; requests already authorized in flight can finish. Privileged database operators remain outside application guarantees.

## Response contract and capabilities

Every response includes `answer`, `task`, `mode`, `status`, `citations` with source/version/page/section/excerpts/hash, `uncertainty`, `human_review_required`, prompt version and retrieval/model metadata. External request responses separately report embedding/generation responses and request attempts. `external_called` means a provider response was received, not that a valid answer was accepted; transport failures report attempted=true without pretending a model responded. Source IDs and quotes are validated against the selected evidence; unknown IDs, fabricated quotes, bad vectors, incomplete/refused output and provider failures cannot produce an accepted generated answer.

Modes:

- `offline_retrieval`: no external model is called. The answer explicitly says it cannot be determined by retrieval alone and supplies relevant original excerpts. This mode does not synthesize findings, policy comparisons, gaps or recommendations.
- `grounded_generation`: permitted OpenAI/Gemini calls generate structured, cited advisory claims for policy QA, summarization, comparison, gap analysis, draft findings, control recommendations and mitigation suggestions. Every claim needs verified citations. If unsupported, return `The answer cannot be determined from the available documents.`

Exact quotes/IDs are mechanically verifiable; **semantic entailment, factual truth, complete coverage and business correctness are not proven**. A model can misinterpret a valid quote. Uncertainty/review warnings are mandatory; no calibrated confidence percentage is invented. Provider errors return an abstention or safe 503, never a cached/hardcoded successful answer. There is no automatic fallback from an explicitly requested external operation to a pretend model response.

Saved conversations are auditable history, not automatic conversational memory: each question retrieves fresh authorized evidence, and prior user/model text is not appended to prompts. Follow-up questions must be self-contained. The screen supports policy selection, all research tasks, optional synthetic facts, explicit external consent and source excerpts; private history APIs are available to clients.

## Providers and secrets

Default `RAG_PROVIDER=offline`, `RAG_ALLOW_EXTERNAL=false`. Missing/empty external keys leave the provider unavailable and offline mode usable. For external operation, set **server-side only**:

```dotenv
RAG_PROVIDER=openai
RAG_ALLOW_EXTERNAL=true
RAG_EMBEDDING_MODEL=YOUR_COMPATIBLE_EMBEDDING_MODEL
RAG_GENERATION_MODEL=YOUR_COMPATIBLE_STRUCTURED_OUTPUT_MODEL
RAG_EMBEDDING_DIMENSIONS=768
OPENAI_API_KEY=
# For Gemini instead: RAG_PROVIDER=gemini and GEMINI_API_KEY in your private secret store.
```

These placeholders are not executable model names or credentials. Choose current compatible models/dimensions explicitly; the application does not silently select a paid model. Never put keys in VITE variables or browser storage. Three approvals are required: server opt-in, per-request consent, and an immutable approved non-restricted document. Restricted material cannot be sent even if a flag is forged. New approval/classification requires a new document version. All selected external-retrieval documents must be approved; otherwise the operation is denied and the user can choose offline or narrow sources.

Adapters use fixed HTTPS hosts, bounded model identifiers, no redirects/proxy environment inheritance, 15-second per-operation HTTP timeouts, 2 MiB response caps, bounded batches/context/output and no retries/tools. Requests send extracted text only, never original PDFs or filesystem paths. Query/fact/source/metadata and generated-content pattern checks block obvious credentials, selected PII and prompt injection, but **are not complete DLP or an injection-proof model firewall**. No secrets are included in model prompts. OpenAI Responses requests set `store=false`; this does not establish provider retention/training guarantees. Provider terms, regional processing, retention and data-processing agreements require deployment review.

Contracts checked against official [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [OpenAI embeddings](https://developers.openai.com/api/reference/resources/embeddings/methods/create), [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output), [Gemini embeddings](https://ai.google.dev/gemini-api/docs/embeddings) and [pypdf](https://pypi.org/project/pypdf/7.2.0/). Live compatibility/billing/model behavior was not tested here.

## API and demonstration commands

All routes are under `/api/v1/copilot`; all require live bearer authentication and server permissions.

| Route | Purpose |
| --- | --- |
| POST /documents | Admin raw PDF/TXT upload; query metadata includes filename, document_key, title, version, repeated roles, category, optional department_id, sensitivity and external_allowed. Returns draft/hash/security flags. |
| GET /documents | Authorized listing, category and bounded pagination; draft metadata is admin-only. |
| POST /documents/{id}/index | Admin `{ "use_external": false }` defaults to offline chunks/publication; explicit true adds configured provider embeddings only with approval. |
| PUT /documents/{id}/access | Admin role-grant replacement, serialized and audited; retain admin grant. |
| GET /documents/{id}/source | Current authorized extracted page text and lineage; no active raw PDF download. |
| GET /sources/{chunk_id} | Current authorized exact excerpt, page/section/offsets/hash. |
| POST /questions | Bounded question/task/facts, IDs/key/version/category, optional owned conversation_id and allow_external default false. |
| GET /conversations | Owner-only ID/time listing without question previews; bounded pagination. |
| GET /conversations/{id} | Owner-only turns, with current source authorization/redaction and bounded pagination. |

Login/setup commands remain in README.md. After dependencies and PostgreSQL are available:

```bash
docker compose up --build -d
docker compose run --rm migrate
# Explicit dev-only original policy collection seed; requires an existing active administrator UUID.
docker compose exec backend python -m app.modules.intelligence.copilot.seed --admin-id YOUR_ADMIN_UUID
# Open http://localhost:5173/sign-in, then /copilot.
```

The seed uploads/indexes each original policy as an auditable offline version. It does not overwrite existing versions or execute on startup; a repeated seed will report a duplicate conflict. Earlier per-document commits remain if a later file fails. Expand the collection with original TXT/PDF uploads and a new key/version through the API; never copy proprietary policies or reset evidence to re-run a seed.

Example raw upload, using an ephemeral bearer set privately in your shell (never echo it):

```bash
curl --fail --request POST 'http://localhost:8000/api/v1/copilot/documents?filename=policy.txt&document_key=original-policy&title=Original%20synthetic%20policy&version=1&roles=admin&roles=analyst&category=procurement&sensitivity=synthetic' \
  --header "Authorization: Bearer $RISK_ACCESS_TOKEN" --header 'Content-Type: text/plain' \
  --data-binary @data/policies/purchase-orders.txt
```

Then call the returned document ID's `/index` route and `/questions` with document_ids. Synthetic CLI walkthrough/evaluation requires no backend/database/provider:

```bash
PYTHONPATH=backend .venv/bin/python -m rag.demo --question 'What approval threshold applies to purchase orders above USD 5,000?' --output reports/generated/my-offline-demo.json
PYTHONPATH=backend .venv/bin/python -m rag.evaluate --output reports/generated/my-offline-evaluation.json
.venv/bin/python -m pytest tests/rag -q
```

Outputs are exclusive files; choose a fresh path rather than overwriting retained evidence. Thirty original curated questions exercise source retrieval and unsupported/attack abstention. They are not model-answer quality or real-client tests.

## Remaining release gates

Run real PDF fixtures, clean PostgreSQL migration/rollback/metadata parity, runtime grants, ACL/owner isolation/revocation races, vector profile/precision behavior, failed-audit rollback, authenticated HTTP, provider live contracts/failure/load tests, dependency/secret scans, mypy and browser E2E. Existing type-check acceptance remains unresolved. General quotas, retention/erasure procedures, malware scanning, isolated PDF sandboxing, scanned-document OCR, calibrated retrieval thresholds, a larger independently judged RAG evaluation and provider data governance remain outside current acceptance. No real-client use or production assurance is claimed.

## Reproducible split evaluation

[RAG_EVALUATION.md](RAG_EVALUATION.md) documents the new sealed 64-question benchmark (32 development / 32 final), exact source annotations, span/citation/guard metrics, local timing, safe JSON/CSV/Markdown exports and human-review rubric. Run `PYTHONPATH=backend .venv/bin/python -m rag.evaluate --split development --output-dir reports/generated/my-split-evaluation` with a new output directory. The earlier 30-case `--output` document-hit evaluator remains historical and compatible. Generated-answer metrics are unmeasured; final guard blocking was 1/2, so this benchmark does not establish production safety.
