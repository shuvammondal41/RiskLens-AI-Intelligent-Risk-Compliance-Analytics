# Reproducing the audit

Run from a fresh source tree. Use Python 3.12.13, uv 0.5.9, Node 22.12–26, npm and Chrome. These measurements used a non-root macOS account with a compatible pgserver wheel. The disposable cluster accepts local socket connections inside a private temporary directory. It never binds a TCP port. The live test starts one loopback HTTP server. No AI key or cloud account is used.

## Render retained results

The retained audit belongs to [commit e5b7412](https://github.com/shuvammondal41/RiskLens-AI-Intelligent-Risk-Compliance-Analytics/commit/e5b7412f89d55340c1e64d2e67dc44b0805c2aef). The collector checks exact source bytes, including ML code and tests. Use a separate checkout to reproduce this report. Running it against newer code intentionally rejects the old fingerprint.

```sh
git worktree add --detach ../risklens-audit-e5b7412 e5b7412f89d55340c1e64d2e67dc44b0805c2aef
cd ../risklens-audit-e5b7412
uv sync --locked --all-extras --python 3.12.13
.venv/bin/python scripts/collect_metrics.py
git diff --exit-code -- PROJECT_METRICS.md
cd -
```

The executable also works as `./scripts/collect_metrics.py` with this environment activated. It checks source digests, OpenAPI grants, model confusion counts, role and schema agreement, control coverage, raw timing samples and test outcomes. Rendering uses the aggregates already in this directory. At this revision the route inventory can list methods on the same path in a different order. Compare the method, path and permission set when reviewing inventory differences. It does not execute tests.

## Collect a new run

Use Bash with a new output directory on each attempt. Keep all logs private. The packaging lock covers the application. The disposable QA database is an additional tool. On this Mac the scientific wheels need the OpenMP library shipped with scikit-learn. Omit the Darwin branch elsewhere.

```bash
set -euo pipefail
uv sync --locked --all-extras --python 3.12.13
uv pip install --python .venv/bin/python pgserver==0.1.4
source .venv/bin/activate
export PYTHONPATH="$PWD/backend:$PWD"
if [[ "$(uname -s)" == Darwin ]]; then
  export DYLD_LIBRARY_PATH="$PWD/.venv/lib/python3.12/site-packages/sklearn/.dylibs"
fi
npm ci
npm run lint
npm run build
out=reports/generated
mkdir -p "$out"
ruff check backend tests data_generation ml rag infra scripts
ruff format --check backend tests data_generation ml rag infra scripts
mypy
python tests/local_qa.py -q -ra --tb=short --junitxml="$out/release-pytest.xml"
npm run test --workspace frontend -- --reporter=json --outputFile="$out/release-vitest.json"
export PLAYWRIGHT_CHANNEL=chrome
./node_modules/.bin/playwright test --reporter=line > "$out/release-fixture.log" 2>&1
QA_SCREENSHOTS=1 QA_RESTORE_REPORT="$out/release-restore.json" \
  python tests/local_qa.py live > "$out/release-live.log" 2>&1

python -m data_generation generate --transactions 100000 --seed 20261216 \
  --vendors 500 --departments 10 --employees 1000 --output "$out/release-source"
if [[ "$(uname -s)" == Darwin ]]; then
  /usr/bin/time -l python -m app.modules.risk.controls.evaluate "$out/release-source" \
    --output "$out/check-controls.json" > "$out/release-peak.txt" 2>&1
else
  python -m app.modules.risk.controls.evaluate "$out/release-source" --output "$out/check-controls.json"
fi
python -m ml.pipeline "$out/release-source" --output "$out/check-ml" --mlflow-uri file:./mlruns
python -m rag.evaluate --split development --ks 1,3,6 --repeats 3 --warmups 1 --output-dir "$out/verified-dev"
python -m rag.evaluate --split final --ks 1,3,6 --repeats 3 --warmups 1 --output-dir "$out/verified-final"

python tests/local_qa.py benchmark "$out/release-scale.json" --transactions 100000 --all-controls
python tests/local_qa.py benchmark "$out/release-small.json" --all-controls
python scripts/validation_diagnostic.py "$out" > "$out/validation-ablation.json"
./scripts/collect_metrics.py --collect "$out"
```

The `--all-controls` flag is required on both sizes for the current collector. The QA database owner runs ANALYZE after load. Each control is queued, executed and published. [Reference queries](../../tests/control_reference.py) run with a transaction-local 60-second ceiling in QA only. Actual API calls retain the normal timeout. Compare sorted ID-set hashes, counts, population and exclusions in scale.json. The [reference ledger](../../tests/backend/integration/test_reference_ledger.py) contains independently specified target IDs for every query. [Validation diagnostic](validation-ablation.json) uses only saved training and validation assignments and does not load model binaries.

The large benchmark includes ten authenticated local accounts. It runs two warm-up waves and ten measured waves, alternating transaction and executive requests. macOS resource measurement is optional on other platforms. Omit the peak file there and memory will be marked unmeasured. The live log must include a matching restore and clean database shutdown.

Collect only from trusted local run files. A failed suite, missing input, partial browser log, hash mismatch or mismatched ledger aborts collection. Use a clean run directory and inspect timestamps to avoid mixing old outputs. There is no cryptographic attestation of who ran the tests. The code fingerprint covers the application, tests, scripts and dependency locks. Inventory generation reads the installed FastAPI app, explicit grants, frontend navigation declarations and ORM metadata. The source digest excludes documentation and images.

The collector compares the sorted file-hash manifest with the independently generated database load. It then recomputes the raw filename-and-bytes digest shared by controls and ML. These checksum formats are deliberately different. Test hashes refer to the original reports. Only aggregates, a source digest, the two benchmarks, inventories and screenshots are retained here. Credentials, labels, private logs, model binaries and row data stay outside Git.

## Other validation commands

```bash
python -m alembic heads
python -m app.modules.governance.validate_file data/samples/invoices.csv --reference data/samples/reference.json --as-of 2025-12-31 --output "$out/release-quality.json"
python -m app.modules.findings.workflow.sample --output "$out/release-audit.json"
python -m ml.governance_demo --output-dir "$out/release-governance"
python -m rag.demo --question 'What purchase order approval is required?' --output "$out/verified-demo.json"
python -m rag.evaluate --output "$out/verified-legacy.json"
python reports/generate_sample_audit.py
```

The legacy RAG demonstration, governance simulation and illustrative PDF have independent inputs. None contribute to the scale counts. See [test report](../../TEST_REPORT.md), [performance report](PERFORMANCE_REPORT.md), [security review](SECURITY_REVIEW.md) and [historical measurements](../metrics-history.md).

## Three-way match reference diagnostic

With the activated environment, PYTHONPATH and out from above, rerun this diagnostic. The [previous diagnostic](rc006-reference.json) uses registry v4. In v5 the header check also matches the 312 invoice amount differences. Identifiers and source digest change with the generator.

```bash
python - "$out/release-source" <<'PY'
import json, hashlib, sys
from datetime import date, datetime
from pathlib import Path
from app.modules.risk.controls.evaluate import read_artifact
from app.modules.risk.controls.engine import Scope, Snapshot, execute

root = Path(sys.argv[1])
tables, meta, digest = read_artifact(root)
scope = Scope(date(2025, 1, 1), date(2025, 12, 31), datetime.fromisoformat("2025-12-31T23:59:59.999999+00:00"))
runs = execute(Snapshot(tables, scope), ["RC-004", "RC-005", "RC-006"])
raw = (root / "ground_truth/labels.jsonl").read_bytes()
assert hashlib.sha256(raw).hexdigest() == meta["export"]["labels_sha256"]
labels = [json.loads(line) for line in raw.splitlines()]
result = {}
for name in ["missing_goods_receipts", "invoice_amount_mismatches"]:
    ids = {r["entity_id"] for r in labels if r["entity_table"] == "invoices" and r["scenario"] == name}
    result[name] = {"labels": len(ids)}
    for run in runs:
        flagged = {x["target_id"] for x in run.exceptions if x["target_table"] == "invoices"}
        result[name][run.code] = len(ids & flagged)
print(json.dumps({"source": digest, "intersections": result}, indent=2))
PY
```

## Current evidence boundaries

Native ML, benchmark and browser runs completed on 18 December. The final Python suite and updated image builds completed on 20 December IST. The metric collection timestamp is UTC. The previous synthetic ledger and advisory revisions are comparison points. Rerunning timing tests and downloading a newer scanner database may produce different values. Use a private local cache for mypy on cloud-backed checkouts, for example `MYPY_CACHE_DIR="$(mktemp -d)" python -m mypy`.

The [security register](verified-security.json) is separate from the source fingerprint. Inspect each archive manifest and check that its config digest matches Metadata.ImageID in the Trivy JSON. Capture Docker image ID, non-root user and platform with `docker image inspect`. Count all vulnerability rows across results and retain the package, installed version, advisory ID, severity and fixed version for every high and critical row. The latest database metadata recorded update 2026-12-19 13:11:26 UTC. Build with `--pull --no-cache` before export. Run `npm audit --json` and the locked Python audit in [CI](../../.github/workflows/ci.yml). For static analysis run `uvx --from bandit==1.9.4 bandit -r backend/app ml rag data_generation -f json` and preserve nonzero findings.

## Image evidence

The [current security summary](verified-security.json) retains scanner aggregates, Docker image digests, image configuration hashes and private report hashes. Use [deployment instructions](../operations/DEPLOYMENT.md) to build uniquely tagged images. For each image, export it with `docker save -o image.tar IMAGE:TAG` and scan with `trivy image --scanners vuln --input image.tar --format json --output scan.json`. This audit used Trivy 0.69.3 with a pre-downloaded database, `--offline-scan --skip-db-update --skip-java-db-update` and no network during image inspection. Count entries by Severity across Results[].Vulnerabilities[], including repeated advisory IDs on different packages. Future signed package indexes and advisory revisions can change results. Never publish archives, credentials or raw logs.
