# Enterprise data quality and governance

This slice implements **invoice-header staging**, not an ERP connector or automatic canonical import. All examples are synthetic and represent no real client or organization. Operational controls and ML never consume rejected staging rows. Python parser/rule behavior has offline evidence; PostgreSQL persistence, HTTP authorization integration and migration acceptance remain unverified. Authentication is not implemented yet, so business endpoints correctly default to 401.

## Ingestion contract and provenance

Accept raw UTF-8 CSV or `.xlsx` bytes, not multipart/base64/file paths/URLs. A ready `dataset_generation_runs` snapshot provides trusted reference data. Admins may upload organization-wide data; analysts must supply their own department in every row. Department users cannot access organization-wide uploads. Upload/validation writes require admin or analyst, raw rejected rows exclude viewers, and dispositions require an independent auditor who neither uploaded nor requested the validation.

Limits: 5 MiB input, 10,000 rows excluding header, 32 columns, 2,000 characters/cell, plain filenames up to 160 characters. Supported MIME types are text/csv, application/csv, XLSX's official type, and application/octet-stream after extension/content checks. CSV must have unique lowercase identifier headers and uniform row width; no delimiter sniffing or encoding guesses. Quoted commas/newlines work. Empty files, malformed quoting, NUL/control characters and unsafe files reject explicitly.

XLSX supports one visible `sheet1.xml`, contiguous numbered rows, plain/shared/rich string and numeric/ISO text cells. ZIP limits are 100 parts, 32 MiB expanded and 200:1 per-member compression. No extraction occurs. Reject external relationships, DTD/entities, formulas (even cached ones), macros/binaries, merged cells, phonetic overlays and additional worksheets. Numeric financial cell lexemes are preserved as decimal strings. **Use literal ISO dates**; Excel serial dates and locale formats fail date validation. Legacy XLS, XLSM, hidden/multiple worksheets, styled/display-value interpretation and full Excel feature compatibility are outside this contract.

Structurally accepted files retain exact original bytes, SHA-256, name/format/size, actor/scope, database ingestion timestamp, headers, original-order string rows and parser/code versions. Transformation history records decoding, optional UTF-8 BOM removal and text cell extraction; no financial corrections, trimming, deduplication or coercion rewrites source data. Comparisons may strip/case-fold invoice references; that never alters preserved values. Structurally unsafe files reject wholesale and retain only safe audit metadata, rather than storing potentially hostile binary content. Individual business validation failures preserve every original row and its logical row number (header = 1), including duplicate members.

Each validation freezes effective rule parameters, reference checksum/facts hash, implementation/version hash, per-rule outcomes, coverage, scores, original row references, measured rule duration and publication timestamp. Rerunning the same upload against unchanged reference/configuration/code returns the prior run; separate upload submissions retain separate provenance. Reference fetches are dataset-scoped, department-filtered where appropriate, and bounded to selected IDs plus at most 200,000 existing invoice keys; reaching a bound rejects validation rather than silently truncating references.

## Invoice template

All thirteen columns are part of the exact schema; PO/approval values may be blank but the corresponding enabled checks fail. Columns can appear in any order. Missing/extra headers are preserved and trigger DQ-001 on each row; structurally ambiguous headers reject the file.

```text
source_record_id,invoice_number,vendor_id,purchase_order_id,approval_id,department_id,invoice_date,due_date,currency,net_amount,tax_amount,freight_amount,gross_amount
```

UUIDs must be canonical lowercase, dates `YYYY-MM-DD`, currency from the configured uppercase allowlist, and amounts plain NUMERIC(20,4)-compatible strings (up to sixteen integer and four fractional digits). Scientific notation, floats, commas, NaN/Infinity, negative components and zero/nonpositive gross amounts are invalid for this invoice contract. Credit notes require a separate future contract; invalid observations still remain in staging.

## Implemented rules

Every rule can be enabled/disabled explicitly; unknown/duplicate rule IDs reject configuration. Default: all 18 rules, currencies USD/EUR/GBP/INR, 366-day maximum age, exact arithmetic tolerance `0.0000`. The caller must provide an explicit `as_of` date. Tolerance is a nonnegative decimal string up to 100; age limit is 0–36,500 days. These are illustrative policies, not professional standards or client requirements.

| ID | Dimension | Test / evidence and limitations |
| --- | --- | --- |
| DQ-001 | Schema conformity | Exact template column set; missing/extra headers affect every row |
| DQ-002 | Completeness | Required values nonblank; PO/approval tested separately |
| DQ-003 | Validity | Required/optional UUID forms and source/invoice identifier lengths |
| DQ-004 | Validity | Both strict ISO calendar dates, including leap-year validation |
| DQ-005 | Validity | Finite plain decimal strings; nonnegative components, positive gross, NUMERIC precision/scale |
| DQ-006 | Validity | Currency in explicit approved-code allowlist; no FX inference |
| DQ-007 | Uniqueness | Source ID unique within file; all duplicate members fail |
| DQ-008 | Uniqueness | Vendor + trimmed/case-folded invoice number unique in upload and reference snapshot; revalidating the same source ID is allowed, another source ID colliding with an existing reference fails |
| DQ-009 | Referential integrity | Known vendor in selected snapshot; existence is not vendor due diligence |
| DQ-010 | Referential integrity | PO supplied and present in selected scoped snapshot |
| DQ-011 | Referential integrity | Supplied approval exists, targets an accessible invoice and records approved decision; historical as-of approval authority is outside this check |
| DQ-012 | Consistency | Invoice currency equals referenced PO currency |
| DQ-013 | Referential integrity | PO vendor/department and approval target's vendor/department/invoice reference match row |
| DQ-014 | Accuracy | Gross equals net + tax + freight within configured absolute tolerance, using Decimal; commercial truth/tax correctness not established |
| DQ-015 | Timeliness | Invoice date age from explicit as-of is 0 to max_age_days inclusive; future dates fail |
| DQ-016 | Referential integrity | Known department |
| DQ-017 | Consistency | Due date at least invoice date |
| DQ-018 | Validity | Source/invoice textual identifiers do not start with spreadsheet =/+/-/@ after leading whitespace; source stays intact |

Missing prerequisites produce `not_evaluated`, not passes: for example a missing PO fails DQ-010 and makes DQ-012/DQ-013 unavailable. Invalid invoice dates fail DQ-004 and leave date-dependent checks unavailable. Missing populated reference attributes fail the relevant relationship check. Failures are exceptions requiring review, not confirmed fraud or audit findings. Missing approvals/new vendor relationships may be legitimate incomplete onboarding; no silent reference invention or publication occurs.

## Scoring and review methodology

For each enabled rule, count pass/fail/not-evaluated **per row**. A schema failure is counted per affected row, not once per upload. Errors detected means failed rule-row checks; rejected records means distinct rows with one or more failures, so these counts differ. `rows_without_failures` is not a canonical acceptance count and may include unavailable checks.

For dimension d: `score_d = 100 × passed_d / (passed_d + failed_d)`. Round decimal half-even to two places. A dimension with no evaluated checks has null score. Overall quality is the equal-weight mean of the available rounded dimension scores, again rounded to two places. Disabled/unevaluable dimensions do not contribute; an all-unevaluable report has null score. Coverage is `100 × evaluated rule-row checks / (rows × enabled rules)`. Return enabled rules and null dimensions alongside score/coverage. A perfect score with incomplete coverage does not establish complete quality; scores using different policies/versions/coverage are not directly comparable. This is a documented quality indicator, not financial risk severity, audit assurance or detection accuracy.

Rejected-record and exception APIs show original logical row numbers and failed/unavailable rule IDs. Independent auditors append `confirmed_invalid`, `accepted_for_investigation` or `needs_information`, with rationale and the last observed review ID; stale submissions receive 409. Reviews preserve source/report/score and never approve transactions or auto-promote data. Corrected data must be a new explicit upload; retain original upload/run IDs in the investigation rationale. Re-run after source/reference corrections, compare policies and retain history. There is no automatic correction or delete endpoint.

## API and sample workflow

Routes use `/api/v1/data-quality`. All require the existing trusted principal; client identity/role headers are never accepted. Eleven source-defined method/path pairs are not an accepted live API count.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /rules | Versioned catalog/template |
| POST | /uploads?dataset_id=UUID&filename=invoices.csv | Stream raw CSV/XLSX bytes; stage, return upload ID |
| GET | /uploads/{id}/lineage | File hash, source/version/scope, ingestion time, transformations |
| POST | /uploads/{id}/validations | Validate with effective policy, return run ID/summary |
| GET | /uploads/{id}/validations | Paginated execution history |
| GET | /validations/{id}/summary | Dimensions/rules/scores/coverage/provenance |
| GET | /validations/{id}/rejected-records | Paginated original rejected rows, privileged evidence |
| GET | /validations/{id}/exceptions | Failed/unavailable rule IDs without raw values |
| GET | /trends?dataset_id=UUID | Paginated time series with policy/coverage; no aggregate hiding scope differences |
| GET | /validations/{id}/rows/{row}/reviews | Latest 100 append-only dispositions |
| POST | /validations/{id}/rows/{row}/reviews | Independent, concurrency-checked disposition |

Pagination accepts limit 1–100 and offset 0–1,000,000. Per-user upload quota: 50 within rolling 24 hours; run version cap: 100/upload. Database statement timeouts apply. This bounded implementation is synchronous and atomic; it does not launch an unreliable request-background job. Deployment-wide rate limits and a durable worker are required before expanding the contract or enabling sustained/concurrent imports.

The committed [seven-row CSV](../../data/samples/invoices.csv) and [trusted synthetic reference fixture](../../data/samples/reference.json) demonstrate one clean row and explicit duplicates, amount/date/currency/vendor/missing-value faults. Offline workflow, requiring Python 3.12 only:

```bash
PYTHONPATH=backend .venv/bin/python -m app.modules.governance.validate_file \
  data/samples/invoices.csv --reference data/samples/reference.json \
  --as-of 2025-12-31 --output reports/generated/my-quality-sample.json
```

Output creation is exclusive: choose a new report path rather than overwriting retained evidence. Local reference JSON is trusted test input; APIs never accept caller-provided reference facts.

After installing backend dependencies, integrating trusted authentication and applying migration 0006 to a development database, use a ready snapshot and replace sample IDs with actual accessible vendor/PO/invoice-approval/department IDs. The committed fixture IDs are not a seeded SQL dataset. Example raw-file request (token and IDs are local variables; never commit their values):

```bash
curl --fail --request POST \
  "http://localhost:8000/api/v1/data-quality/uploads?dataset_id=$DATASET_ID&filename=invoices.csv" \
  --header "Authorization: Bearer $ACCESS_TOKEN" --header 'Content-Type: text/csv' \
  --data-binary @data/samples/invoices.csv

curl --fail --request POST \
  "http://localhost:8000/api/v1/data-quality/uploads/$UPLOAD_ID/validations" \
  --header "Authorization: Bearer $ACCESS_TOKEN" --header 'Content-Type: application/json' \
  --data '{"as_of":"2025-12-31","max_age_days":366,"amount_tolerance":"0.0000"}'

curl --fail "http://localhost:8000/api/v1/data-quality/validations/$RUN_ID/summary" \
  --header "Authorization: Bearer $ACCESS_TOKEN"
curl --fail "http://localhost:8000/api/v1/data-quality/validations/$RUN_ID/rejected-records" \
  --header "Authorization: Bearer $ACCESS_TOKEN"
```

Read lineage and exceptions; review a row with an independently authenticated auditor via POST with `{"decision":"confirmed_invalid","rationale":"Original synthetic source needs correction","previous_review_id":null}`. Preserve returned IDs. These HTTP commands have **not** run locally and will currently return 401 until authentication exists. No UI was added; the sample is a CLI/API workflow.

## Verification and limits

See [actual measurements and unavailable gates](../verification-data-quality.md). Focused tests cover malformed/oversize/archive/formula files, shared strings, every rule's valid/invalid case, duplicates, precision/date boundaries, scoring/null coverage, policy rejection, no source mutation, role/scope and independent reviews. Additional source tests cover protected API requests, database byte round-trip, publication/deduplication, privileges and disposable upgrade/rollback; those runtime tests require the missing backend/PostgreSQL stack.

The 10k benchmark is an original deterministic invoice fixture with fixed overlapping faults, not the earlier 100k financial generator dataset, real ERP quality, malware scanning, detection precision/recall or load/concurrency proof. Accuracy checks verify internal arithmetic/reference consistency only. Current reference snapshots may omit legitimate external suppliers or pending approvals. No tax law, exchange rates, bank correctness, authentic documents, historical approval authority or commercial event truth is inferred. Configure/review policy before interpreting errors.
