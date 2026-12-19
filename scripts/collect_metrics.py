#!/usr/bin/env python3
"""Collect local synthetic QA evidence, or render the committed aggregate evidence."""

# Support direct execution from an uninstalled checkout and long Markdown table rows.
# ruff: noqa: E402, E501

import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.core.config import Settings
from app.core.database import SCHEMA_REVISION, Base
from app.main import create_app
from app.modules.identity.permissions import ROLE_NAMES, ROUTE_ROLES
from app.modules.reporting.indicators import CATALOGUE
from app.modules.risk.controls.registry import REGISTRY
from app.modules.risk.controls.service import code_hash

OUT = ROOT / "docs/release"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def fingerprint():
    files = [Path("uv.lock"), Path("package-lock.json")]
    for folder in ("backend", "frontend/src", "tests", "ml", "rag", "data_generation", "scripts"):
        files.extend(
            p
            for p in Path(folder).rglob("*")
            if p.suffix in {".py", ".ts", ".tsx", ".mjs", ".sql", ".css"}
        )
    digest = hashlib.sha256()
    for p in sorted(files):
        digest.update((p.as_posix() + "\0" + sha(p)).encode())
    return digest.hexdigest()


def test_counts(folder):
    out = {}
    xml = folder / "release-pytest.xml"
    tree = ElementTree.parse(xml)
    cases = tree.findall(".//testcase")
    for suite in tree.iter("testsuite"):
        require(
            int(suite.get("tests", len(suite.findall(".//testcase"))))
            == len(suite.findall(".//testcase"))
            and all(int(suite.get(key, 0)) == 0 for key in ("errors", "failures", "skipped")),
            "Failed tests or inconsistent suite counts",
        )
    require(
        cases and not any(c.find("skipped") is not None for c in cases),
        "Missing or skipped pytest cases",
    )
    out["Pytest"] = [
        len(cases),
        sum(c.find("failure") is None and c.find("error") is None for c in cases),
        sha(xml),
    ]
    vite = folder / "release-vitest.json"
    report = load(vite)
    require(
        report["numTotalTests"]
        and report["success"]
        and not report["numPendingTests"]
        and not report.get("numFailedTests")
        and not report.get("numFailedTestSuites"),
        "Vitest incomplete",
    )
    out["Vitest"] = [report["numTotalTests"], report["numPassedTests"], sha(vite)]
    for kind in ("fixture", "live"):
        path = folder / f"release-{kind}.log"
        log = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", path.read_text())
        counts = re.findall(r"Running (\d+) tests? using", log)
        passed = re.findall(r"^\s*(\d+) passed \(", log, re.M)
        require(
            len(counts) == len(passed) == 1 and counts == passed and int(passed[0]) > 0,
            f"Incomplete {kind} Playwright log",
        )
        out[f"Playwright {kind}"] = [int(counts[0]), int(passed[0]), sha(path)]
    require(
        all(n == passed for n, passed, _ in out.values()),
        "Failed tests. Inspect reports before release",
    )
    return out


def verified_restore(folder):
    log = (folder / "release-live.log").read_text()
    entries = re.findall(r"^Reconciled restore (.+)$", log, re.M)
    report = load(folder / "release-restore.json")
    require(
        len(entries) == 1
        and json.loads(entries[0]) == report
        and log.rstrip().endswith("server stopped")
        and all(report[key] > 0 for key in ("invoices", "documents", "chunks", "exceptions"))
        and Decimal(report["gross"]) > 0,
        "Missing or inconsistent live restore evidence",
    )
    return report


def resources(folder, controls):
    # Optional macOS /usr/bin/time -l capture. Linux time uses different RSS units.
    path = folder / "release-peak.txt"
    if not path.exists():
        return None
    log = path.read_text()
    reported = json.loads(log.splitlines()[0])
    wall = re.search(r"^\s*([0-9.]+)\s+real\s", log, re.M)
    rss = re.search(r"^\s*(\d+)\s+maximum resident set size\s*$", log, re.M)
    keys = ("controls", "invoice_records", "detection_seconds", "total_seconds")
    require(
        reported == {k: controls[k] for k in keys}
        and wall
        and rss
        and int(rss[1]) > 0
        and math.isfinite(float(wall[1]))
        and float(wall[1]) >= controls["total_seconds"] > 0,
        "Mismatched control resource measurements",
    )
    return dict(wall_seconds=float(wall[1]), maximum_rss_bytes=int(rss[1]), sha256=sha(path))


def collect(folder):
    source = folder / "release-source"
    meta = load(source / "metadata.json")
    large = load(folder / "release-scale.json")
    small = load(folder / "release-small.json")
    ml = load(folder / "check-ml/evaluation.json")
    controls = load(folder / "check-controls.json")
    require(meta["synthetic"] and controls["synthetic_only"], "Only synthetic runs allowed")
    require(
        meta["dataset_id"] == large["dataset"] == ml["dataset_id"]
        and meta["config_hash"] == large["config_hash"]
        and large["checksum"] == meta["export"]["operational_checksum"],
        "Mixed datasets",
    )
    files = sorted((source / "operational").glob("*.csv"))
    hashes = {p.stem: sha(p) for p in files}
    require(
        hashes == meta["export"]["file_sha256"]
        and hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        == large["checksum"],
        "Operational checksum mismatch",
    )
    raw = hashlib.sha256()
    for p in files:
        raw.update(p.name.encode())
        raw.update(p.read_bytes())
    require(
        raw.hexdigest() == controls["operational_sha256"] == ml["source_checksum"],
        "Mixed evaluation inputs",
    )
    require(
        sha(source / "ground_truth/labels.jsonl")
        == ml["labels_checksum"]
        == meta["export"]["labels_sha256"],
        "Label mismatch",
    )
    posted = 0
    total = Decimal(0)
    with (source / "operational/invoices.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["status"] == "posted":
                require(row["currency"] == "USD", "Split totals by currency first")
                posted += 1
                total += Decimal(row["gross_amount"])
    require(
        posted == large["posted"] and total == Decimal(large["usd"]),
        "CSV and committed workload disagree",
    )
    rag = {}
    for split in ("dev", "final"):
        doc = load(folder / f"verified-{split}/report.json")
        require(
            doc["identity"]["split"] == ("development" if split == "dev" else "final")
            and doc["external_calls_executed"] == 0,
            "Unexpected evaluation mode",
        )
        rag[split] = {
            k: doc[k]
            for k in (
                "identity",
                "run_identity",
                "metrics",
                "questions",
                "source_documents",
                "prepared_chunks",
                "external_calls_executed",
            )
        }
    xgb = ml["models"]["xgboost"]
    policy = dict(weight=xgb["parameters"]["scale_pos_weight"], curves=xgb["validation_tradeoffs"])
    ml["models"] = {
        name: {k: d[k] for k in ("test", "validation", "threshold", "fit_records")}
        for name, d in ml["models"].items()
    }
    model = {
        k: ml[k]
        for k in (
            "models",
            "splits",
            "config",
            "split_sha256",
            "group_purged_records",
            "immature_records_excluded",
            "status",
            "source_checksum",
            "labels_checksum",
            "dataset_id",
            "mlflow",
        )
    }
    model["selection"] = policy
    evidence = dict(
        collected=datetime.now(UTC).isoformat(),
        tests=test_counts(folder),
        restore=verified_restore(folder),
        resources=resources(folder, controls),
        controls=controls,
        ml=model,
        rag=rag,
        source_sha256=fingerprint(),
    )
    validate(evidence, large, small)
    save(OUT / "scale.json", large)
    save(OUT / "small.json", small)
    save(OUT / "evidence.json", evidence)


def micro(rows):
    scored = [v for v in rows.values() if v["reference_status"] == "recipe_reference_only"]
    tp, fp, fn = (
        sum(r[k] for r in scored) for k in ("true_positives", "false_positives", "false_negatives")
    )
    return len(scored), tp, fp, fn


def pct(value):
    return f"{value:.2%}" if value is not None else "Not measured"


def ratio(n, d):
    return pct(n / d if d else None)


def validate_results(bench):
    tests = bench["all_controls"]
    require(
        tests["reference_sha256"] == sha(ROOT / "tests/control_reference.py")
        and set(tests["rules"]) == set(REGISTRY)
        and math.isclose(
            tests["total_seconds"],
            tests["other_19_seconds"] + bench["timings"]["worker_rc003"]["median_ms"] / 1000,
        )
        and tests["other_19_seconds"] > 0,
        "Stale or incomplete SQL reference run",
    )
    for code, r in tests["rules"].items():
        require(
            0 <= r["detected"] <= r["processed"] - r["unknown"]
            and all(isinstance(r[k], int) and r[k] >= 0 for k in ("unknown", "tp", "fp", "fn"))
            and r["tp"] + r["fp"] == r["detected"]
            and r["tp"] + r["fn"] == r["expected"]
            and (r["expected_sha256"] == r["detected_sha256"]) == (r["fp"] + r["fn"] == 0),
            code,
        )
    require([row["code"] for row in bench["indicators"]] == list(CATALOGUE), "Missing indicators")
    for row in bench["indicators"]:
        require(
            row["population"] == row["evaluated"] + row["excluded"]
            and row["name"] == CATALOGUE[row["code"]],
            "Indicator coverage mismatch",
        )
        if row["value"] is not None:
            n = Decimal(row["numerator"])
            expected = (
                format(n, ".4f")
                if row["unit"] == "USD"
                else format(100 * n / Decimal(row["denominator"]), ".2f")
            )
            require(row["evaluated"] > 0 and row["value"] == expected, row["code"])


def validate(e, b, small):
    require(
        e["source_sha256"] == fingerprint(),
        "Source or tests changed. Re-run verification and collect.",
    )
    require(
        sorted(ROLE_NAMES) == sorted(e["restore"]["roles"])
        and e["restore"]["revision"] == SCHEMA_REVISION,
        "Role/schema drift",
    )
    for bench in (b, small):
        require(
            bench["worker_sha256"] == code_hash() and bench["schema"] == SCHEMA_REVISION,
            "Benchmark version mismatch",
        )
        require(
            bench["posted"] == bench["database"]["posted"]
            and Decimal(bench["usd"]) == Decimal(bench["database"]["gross"]),
            "Database reconciliation failed",
        )
        validate_results(bench)
        for series in bench["timings"].values():
            samples = series["samples_ms"]
            require(
                len(samples) == series["n"]
                and all(math.isfinite(t) and t >= 0 for t in samples)
                and statistics.median(samples) == series["median_ms"]
                and (
                    sorted(samples)[math.ceil(0.95 * len(samples)) - 1]
                    if len(samples) >= 20
                    else None
                )
                == series["p95_ms"],
                "Invalid timing summary",
            )
    require(
        set(e["tests"]) == {"Pytest", "Vitest", "Playwright fixture", "Playwright live"}
        and all(n == ok and n > 0 for n, ok, _ in e["tests"].values()),
        "Incomplete test evidence",
    )
    mix = b["concurrent"]
    series = [b["timings"][key] for key in ("parallel_dashboard", "parallel_transactions")]
    require(
        b["posted"] == 100_000
        and mix["users"] == 10
        and mix["rounds"] >= 4
        and mix["warmup_rounds"] > 0
        and mix["failures"] == 0
        and mix["invoice_indexes"]
        and all(
            s["n"] * 2 == mix["users"] * mix["rounds"]
            and s["warmup"] * 2 == mix["users"] * mix["warmup_rounds"]
            for s in series
        ),
        "Incomplete concurrent benchmark",
    )
    c = e["controls"]
    require(
        set(c["metrics"]) == set(REGISTRY)
        and c["controls"] == len(REGISTRY)
        and c["invoice_records"] == b["posted"]
        and c["metrics"]["RC-003"]["exceptions"] == b["exceptions"],
        "Control coverage mismatch",
    )
    selected = e["ml"]["selection"]
    candidates = [
        (curve["weight"], point)
        for curve in selected["curves"]
        for point in curve["points"]
        if point["precision_floor"] in (0.7, None)
    ]
    weight, point = max(
        candidates,
        key=lambda pair: (
            pair[1]["precision_floor"] is not None,
            pair[1]["recall"] if pair[1]["precision_floor"] else pair[1]["f1"],
            pair[1]["precision"],
            -pair[0],
        ),
    )
    require(
        weight == selected["weight"]
        and point["threshold"] == e["ml"]["models"]["xgboost"]["threshold"]
        and (point["precision_floor"] is None or point["precision"] >= 0.7),
        "Unexpected ML operating point",
    )
    for code, r in c["metrics"].items():
        persisted = b["all_controls"]["rules"][code]
        require(
            [persisted[k] for k in ("detected", "processed", "unknown")]
            == [r[k] for k in ("exceptions", "records_processed", "not_evaluated")],
            "Worker/offline disagreement " + code,
        )
        if r["reference_status"] == "recipe_reference_only":
            hits, extra, missed = (
                r[k] for k in ("true_positives", "false_positives", "false_negatives")
            )
            require(
                hits + missed == r["reference_positives"]
                and math.isclose(hits / (hits + missed), r["recall"])
                and math.isclose(hits / (hits + extra), r["precision"]),
                f"Inconsistent {code} counts",
            )
        require(0 <= r["exceptions"] <= r["records_processed"] - r["not_evaluated"], code)
    for folder, files in [
        ("backend/app/modules/risk/controls", c["implementation_sha256"]),
        ("ml", e["ml"]["config"]["source_sha256"]),
        ("", e["rag"]["dev"]["identity"]["code_sha256"]),
        ("", e["rag"]["final"]["identity"]["code_sha256"]),
    ]:
        for path, value in files.items():
            target = (ROOT / folder / path).resolve()
            require(
                target.is_relative_to(ROOT / folder) and sha(target) == value,
                f"Stale evaluation for {path}",
            )
    require(
        e["ml"]["dataset_id"] == b["dataset"]
        and c["operational_sha256"] == e["ml"]["source_checksum"],
        "Dataset mismatch",
    )
    for name, model in e["ml"]["models"].items():
        result = model["test"]
        m = result["confusion_matrix"]
        tp, fp, fn = m["tp"], m["fp"], m["fn"]
        require(
            sum(m.values()) == result["records"] == e["ml"]["splits"]["test"]["records"]
            and result["positives"] == tp + fn == e["ml"]["splits"]["test"]["positives"]
            and math.isclose(tp / (tp + fp), result["precision"])
            and math.isclose(tp / (tp + fn), result["recall"])
            and math.isclose(2 * tp / (2 * tp + fp + fn), result["f1"]),
            name,
        )


def inventory():
    app = create_app(Settings(_env_file=None, environment="test", db_password=os.urandom(24).hex()))
    routes = {
        (method.upper(), path) for path, spec in app.openapi()["paths"].items() for method in spec
    }
    public = {("GET", "/api/v1/" + v) for v in ("health", "ready")} | {
        ("POST", "/api/v1/auth/" + v) for v in ("login", "refresh", "logout")
    }
    require(routes == set(ROUTE_ROLES) | public, "OpenAPI and route grants disagree")
    business = [route for route in ROUTE_ROLES if "/auth/" not in route[1]]
    nav = re.findall(
        r"path: '([^']+)', title: '([^']+)'", Path("frontend/src/lib/navigation.ts").read_text()
    )
    lines = ["# Executable inventory", "", "## Workspace navigation", ""]
    lines.extend(f"- {title} — " + chr(96) + path + chr(96) for path, title in nav)
    lines.extend(
        [
            "",
            "Sign-in and system status are separate shell pages. Access also depends on object scope and workflow state.",
            "",
            "## OpenAPI and route grants",
            "",
            "| Method | Path | Route roles or boundary |",
            "|---|---|---|",
        ]
    )
    for method, path in sorted(routes, key=lambda t: t[1]):
        roles = ", ".join(ROUTE_ROLES.get((method, path), ())) or "Session or operational endpoint"
        lines.append(f"| {method} | {chr(96)}{path}{chr(96)} | {roles} |")
    lines.extend(["", "## ORM relationships", "", "| Table | References |", "|---|---|"])
    for name, table in sorted(Base.metadata.tables.items()):
        refs = sorted({fk.column.table.name for fk in table.foreign_keys})
        lines.append(f"| {name} | {', '.join(refs) or '—'} |")
    (OUT / "inventory.md").write_text("\n".join(lines) + "\n")
    return len(business), len(routes), len(nav)


def render(e, b):
    n, all_routes, nav = inventory()
    c = e["controls"]
    rows = c["metrics"]
    scored, tp, fp, fn = micro(rows)
    persisted = b["all_controls"]
    sql = persisted["rules"]
    hits, extra, misses = (sum(item[k] for item in sql.values()) for k in ("tp", "fp", "fn"))
    t = b["timings"]
    db = b["database"]
    restore = e["restore"]
    ml = e["ml"]
    counts = e["tests"]
    executed = sum(a for a, _, _ in counts.values())
    passed = sum(a for _, a, _ in counts.values())
    peak = e.get("resources")
    usage = (
        f"{peak['wall_seconds']:.2f} s / {peak['maximum_rss_bytes']:,} bytes"
        if peak
        else "Not measured"
    )
    coverage = sum(r["records_processed"] > r["not_evaluated"] for r in rows.values())
    lines = [
        f"""# RiskLens AI verified project metrics

Collected {e["collected"][:10]} UTC from synthetic records. [Aggregate evidence](docs/release/evidence.json) · [Raw timings](docs/release/scale.json) · [Inventory](docs/release/inventory.md) · [Reproduction](docs/release/README.md)

## Financial population and coverage

| Measure | Verified result |
|---|---|
| Posted invoice headers processed | {db["posted"]:,} · USD {Decimal(db["gross"]):,.4f} |
| Vendor and department records in dataset | {b["row_counts"]["vendors"]["verified_dataset_rows"]:,} vendors and {b["row_counts"]["departments"]["verified_dataset_rows"]:,} departments |
| Represented on posted invoices | {db["active_vendors"]:,} vendors and {db["active_departments"]:,} departments |
| Implemented internal controls | {len(REGISTRY)} versioned Python rules over PostgreSQL snapshots |
| Successful executions | {len(rows)} completed offline, {coverage} with evaluable records. {len(sql)} successful persisted runs in {persisted["total_seconds"]:.3f} s |
| Persisted exceptions vs separate SQL queries | {hits:,} matching rule-target pairs, {extra:,} extra, {misses:,} missed. Micro precision {ratio(hits, hits + extra)}, recall {ratio(hits, hits + misses)} |
| Control precision / recall | {ratio(tp, tp + fp)} / {ratio(tp, tp + fn)} micro across {scored} recipe-referenced rules |
| Unique flagged obligations | {c["exposure"]["unique_obligations"]:,} · USD {Decimal(c["exposure"]["by_currency"]["USD"]):,.4f} gross at risk |
| Processed compliance documents | {restore["documents"]} published, {restore["chunks"]} persisted chunks in restored live QA |
| Business REST operations | {n} distinct method and path pairs excluding authentication and probes, {all_routes} OpenAPI operations overall |
| Workspace destinations / ORM tables | {nav} / {len(Base.metadata.tables)} |
| Implemented KRIs | {len(CATALOGUE)} · [K01–K15](KPI_DICTIONARY.md), {t["indicators_api"]["median_ms"]:.1f} ms for one complete API request |
| Access roles | {len(ROLE_NAMES)} · {", ".join(restore["roles"])} |
| Automated tests | {executed:,} executed, {passed:,} passed |
| Offline detection | {c["detection_seconds"]:.3f} s for all rules, excluding load, snapshot preparation and evaluation |
| Offline evaluator wall time / maximum resident set | {usage} |
| Persisted RC-003 worker | {t["worker_rc003"]["median_ms"] / 1000:.3f} s, single run |
| Transaction API median / p95 | {t["transaction_api"]["median_ms"]:.3f} / {t["transaction_api"]["p95_ms"]:.3f} ms |
| Dashboard API median / p95 | {t["dashboard_api"]["median_ms"]:.3f} / {t["dashboard_api"]["p95_ms"]:.3f} ms |
| Mixed load, {b["concurrent"]["users"]} authenticated users | Transaction p95 {t["parallel_transactions"]["p95_ms"]:.3f} ms, dashboard p95 {t["parallel_dashboard"]["p95_ms"]:.3f} ms · {t["parallel_transactions"]["n"] + t["parallel_dashboard"]["n"]} measured requests, {b["concurrent"]["failures"]} failures |
| Processing efficiency improvement | Not measured. No comparable manual baseline. |

API timings use an in-process client. Timings are serial unless marked mixed load. Gross flagged obligations include invoices and expenses, deduplicated by obligation and currency. They do not establish loss or recovery. The dashboard uses a narrower set of invoice-target violations.

## Control evidence

{tp:,} true positives, {fp:,} provisional false positives and {fn:,} false negatives at the rule and invoice level. Multiple rules can refer to one invoice. Synthetic labels cover selected scenarios only. Exception counts below retain each rule's native unit.

| Rule | Population | Unevaluated | Exceptions | Precision | Recall |
|---|---:|---:|---:|---:|---:|"""
    ]
    for k, r in rows.items():
        lines.append(
            f"| {k} {REGISTRY[k].name} | {r['records_processed']:,} | {r['not_evaluated']:,} | {r['exceptions']:,} | {pct(r['precision'])} | {pct(r['recall'])} |"
        )
    lines.extend(
        [
            "",
            "### Persisted verification against independent SQL",
            "",
            "The full-year USD reference queries use operational tables and no recipe labels. The SQL comparison measures implementation agreement on this ledger. It has no independent human adjudication. Times include the RC-003 worker plus queueing and serial execution of the other 19 rules, excluding SQL validation.",
            "",
            "| Rule | SQL positive IDs | Matched | Extra | Missed | Precision | Recall |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for code, r in sorted(sql.items()):
        lines.append(
            f"| {code} | {r['expected']} | {r['tp']} | {r['fp']} | {r['fn']} | {ratio(r['tp'], r['detected'])} | {ratio(r['tp'], r['expected'])} |"
        )
    lines.extend(
        [
            "",
            "### Full-year indicators, USD",
            "",
            "| Indicator | Evaluated | Excluded | Result |",
            "|---|---:|---:|---:|",
        ]
    )
    for item in b["indicators"]:
        value = "Unavailable" if item["value"] is None else f"{item['value']} {item['unit']}"
        lines.append(
            f"| {item['code']} {item['name']} | {item['evaluated']:,} | {item['excluded']:,} | {value} |"
        )
    lines.extend(
        [
            "",
            "## ML holdout",
            "",
            f"{ml['splits']['test']['records']:,} mature held-out invoices with {ml['splits']['test']['positives']} synthetic positives. XGBoost maximized validation recall subject to a 70% precision floor. The other candidates used validation F1. Results describe these labels only.",
            "",
            "| Candidate | TP | FP | FN | TN | Precision | Recall | F1 | Average precision |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for k, row in ml["models"].items():
        r = row["test"]
        m = r["confusion_matrix"]
        lines.append(
            f"| {k} | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} | {pct(r['precision'])} | {pct(r['recall'])} | {r['f1']:.4f} | {r['pr_auc_average_precision']:.4f} |"
        )
    lines.extend(
        [
            "",
            "### XGBoost validation trade-offs",
            "",
            f"Selected positive weight {ml['selection']['weight']:.5f} and score threshold {ml['models']['xgboost']['threshold']:.6f} using only training and validation data.",
            "",
            "| Weight | Objective | Threshold | Precision | Recall |",
            "|---:|---|---:|---:|---:|",
        ]
    )
    for curve in ml["selection"]["curves"]:
        for point in curve["points"]:
            goal = (
                "Max F1"
                if point["precision_floor"] is None
                else "Precision ≥ " + pct(point["precision_floor"])
            )
            lines.append(
                f"| {curve['weight']:.5f} | {goal} | {point['threshold']:.6f} | {pct(point['precision'])} | {pct(point['recall'])} |"
            )
    lines.extend(
        [
            "",
            "## Offline policy retrieval",
            "",
            "| Split | Documents | Questions | Eligible | Macro precision@6 | Macro recall@6 | Relevant excerpts | Valid provenance |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for key, r in e["rag"].items():
        metrics = r["metrics"]
        top = metrics["retrieval_at_k"]["6"]
        a, p = metrics["citation_correctness"], metrics["citation_provenance_validity"]
        lines.append(
            f"| {key} | {r['source_documents']} | {r['questions']} | {top['eligible_cases']} | {pct(top['macro_precision'])} | {pct(top['macro_recall'])} | {a['numerator']}/{a['denominator']} | {p['numerator']}/{p['denominator']} |"
        )
    lines.extend(
        [
            "",
            "These are v1 regression runs on previously seen fixtures. The [first hybrid run](docs/release/initial-hybrid.json) preceded the expanded-query safety correction. Generated answer correctness, claim groundedness and citation completeness are **not measured**. No external provider was called.",
            "",
            "## Test outcomes",
            "",
            "| Suite | Executed | Passed |",
            "|---|---:|---:|",
        ]
    )
    lines.extend(f"| {name} | {n} | {ok} |" for name, (n, ok, _) in counts.items())
    lines.extend(
        [
            "",
            "Counts include parameterized checks. Fixture and database-backed browser cases are separate. See [test details](TEST_REPORT.md) and [release decision](RELEASE_READINESS.md).",
        ]
    )
    Path("PROJECT_METRICS.md").write_text("\n".join(lines) + "\n")


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, help="Directory of fresh verification outputs")
    options = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if options.collect:
        collect(options.collect)
    e, b = load(OUT / "evidence.json"), load(OUT / "scale.json")
    validate(e, b, load(OUT / "small.json"))
    render(e, b)


if __name__ == "__main__":
    main()
