# Reporting verification, 2026-12-16

Implementation: `backend/app/modules/reporting/{api,downloads,files}.py`, migration `0014_reporting_views.py`, frontend Reports downloads, and synthetic sample generator.

Retained checks from this implementation session:

- `PYTHONPATH=backend .venv/bin/python -m pytest tests/backend tests/security -q`: 327 passed, 33 skipped, including 10 focused reporting tests. The skipped cases require PostgreSQL or optional integration setup.
- `PYTHONPATH=backend .venv/bin/python -m mypy backend/app/modules/reporting/downloads.py backend/app/modules/reporting/files.py backend/app/modules/reporting/api.py --follow-imports=silent`: passed.
- `npm run build`, `npm run lint`, `npm test`: passed; Vitest 66 tests.
- `PLAYWRIGHT_CHANNEL=chrome ./node_modules/.bin/playwright test --reporter=line`: 16 journeys passed together with local Chrome, including the new download journey. The default bundled Playwright Chromium binary was absent.
- `reports/generate_sample_audit.py`: recomputed 3 posted source headers, EUR 40000.00 and USD 200000.25, and generated a 2-page PDF. `pypdf` parsed the PDF. SHA-256 of the generated sample: `e73cb458719dff8e71fcba093e4b72a1b73ae7692f5f5d14b9e172737e340dc4`.

Unit checks parse XLSX ZIP/XML, inspect text-only cells and formula escaping, parse PDF text, exercise role allowlists, inspect scoped SQL compilation and offset, reconcile grouped Decimal amounts, and verify five migration create/drop statements. The Playwright download journey uses fixture responses and confirms browser downloads. It does not verify live database content.

Open gates: migrated PostgreSQL execution of revision 0014 and downgrade, authenticated HTTP export/PDF tests against a seeded database, database privilege checks for a BI credential, and representative 100k-header export timing. No native Power BI file exists.
