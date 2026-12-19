# RiskLens AI reporting guide

## Downloads

All downloads require an active bearer session and server authorization. `admin`, `analyst`, and `auditor` may use `GET /api/v1/reports/exports/{kind}.{format}?dataset_id=<ready UUID>&offset=0`, where `format` is `csv` or `xlsx`. `kind` is `transactions`, `control_results`, `control_violations`, `risks`, `audit_findings`, `remediation_actions`, `model_evaluations`, or `data_quality`. Each response includes at most 10,000 deterministically sorted source rows. Follow `X-Next-Offset` while present; stop when absent. Each download contains a header. Current source snapshots should be held stable while paging; concurrent source writes can shift offsets, so reconcile row IDs after a multi-part export. File names include dataset and offset. `X-Rows-Returned` reports the page count.

`GET /api/v1/reports/audits/{engagement_id}.pdf` generates a report from a ready engagement's current findings, linked evidence metadata, management responses and action plans. The report discloses absent fields. The financial population is posted invoice headers in the engagement period and department, counted once per invoice. It is an observed invoice-volume total, not financial loss. Estimated finding exposure is shown separately and may overlap across findings. Different currencies are never combined. The report currently supports at most 1,000 findings and 1,000 control runs per engagement. The dependency-free PDF renderer uses standard Helvetica and replaces unsupported non-Latin-1 characters; review issued copies when source narrative contains other scripts. Report generation is live; a later edit can change a subsequent download. Save the file and its SHA-256 outside the app if a frozen issued copy is required.

The bearer route allowlist excludes the executive viewer from detailed exports and PDF. Domain queries further restrict department, assigned engagements for auditors, and governed model scope. Download success and rejected source access are written to the audit log before bytes are released; authenticated route denials are recorded by the existing request audit mechanism. CSV uses UTF-8 with BOM. CSV and Excel cells beginning with spreadsheet formula characters, including after leading whitespace, are prefixed with an apostrophe. XLSX contains text cells only, and no formulas. Import numerical columns as decimal numbers in Power Query for analysis. The exports exclude raw file content, bank tokens, attachments, unredacted log metadata and private model artifacts.

## Sample

`reports/templates/sample_enterprise_invoices.csv` is a synthetic source ledger. Run `.venv/bin/python reports/generate_sample_audit.py` to regenerate `reports/generated/sample_executive_audit.pdf`. The sample has three posted invoice headers: USD 200000.25 and EUR 40000.00. Its void USD 10000.00 invoice is excluded. The illustrative USD 75000.25 finding exposure equals one source invoice face value and is not added to volume. The script recomputes totals from the CSV; the sample is not a database export or real audit.

## Verification limits

Unit tests check file integrity, parse PDF text, inspect workbook XML for formulas, check role allowlists and Decimal source reconciliation. A migrated PostgreSQL service is required to verify live API/SQL results, report access scope, view grants, and high-volume download performance. No native Power BI report file is supplied.

## Queued client snapshots

In Reports, select an engagement and choose **Download Markdown snapshot**, or choose CSV for a dataset and **Download CSV snapshot**. The existing immediate PDF and spreadsheet options remain available. See [request and recovery semantics](docs/api-contract.md). The Markdown uses the same authorized section builder as PDF with escaped text. Source totals cover posted invoices by currency. Report content is a point-in-time rendering at worker execution, without a digital signature.

Each job uses a committed database row, a repeatable-read render and a private artifact up to 8 MiB. Scope includes the original user, role, department and dataset. Keep backups encrypted and apply the same access and retention controls as audit evidence. No public URLs are issued. The renderer rechecks assignments. Download compares current authorized content to stored bytes and checks the checksum. A changed source can invalidate the download. Request a new snapshot after reviewing changes. CSV pages are separate jobs of at most 10,000 records. The service limits new snapshots to 12 per account per hour.

The local background runner depends on the API process. An interruption can leave a queued job. Reposting the original body with the same key schedules that queued job again. The UI polls for a bounded interval. It has no cross-session recovery screen. No autonomous retry, long-term retention automation or signed audit opinion is provided.
