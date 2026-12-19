import json

import pytest

from scripts import collect_metrics as metrics


def test_precision_is_pooled_and_unmapped_rules_are_excluded():
    def measured(tp, fp, fn):
        return dict(
            reference_status="recipe_reference_only",
            true_positives=tp,
            false_positives=fp,
            false_negatives=fn,
        )

    count, tp, fp, fn = metrics.micro(
        {
            "one": measured(1, 0, 0),
            "two": measured(3, 6, 2),
            "unknown": {"reference_status": "unmapped"},
        }
    )
    assert count == 2
    assert metrics.ratio(tp, tp + fp) == "40.00%"
    assert metrics.ratio(tp, tp + fn) == "66.67%"
    assert metrics.ratio(0, 0) == "Not measured"


def test_rejects_truncated_browser_log_and_failed_pytest(tmp_path):
    xml = tmp_path / "release-pytest.xml"
    xml.write_text("<testsuite><testcase /></testsuite>")
    (tmp_path / "release-vitest.json").write_text(
        json.dumps(dict(numTotalTests=1, numPassedTests=1, numPendingTests=0, success=True))
    )
    for suite in ("fixture", "live"):
        (tmp_path / f"release-{suite}.log").write_text(
            "Running 2 tests using 1 worker\n  2 passed (1s)\n"
        )
    assert metrics.test_counts(tmp_path)["Pytest"][:2] == [1, 1]
    xml.write_text("<testsuite><testcase><failure/></testcase></testsuite>")
    with pytest.raises(ValueError, match="Failed tests"):
        metrics.test_counts(tmp_path)
    xml.write_text("<testsuite><testcase /></testsuite>")
    (tmp_path / "release-live.log").write_text("Running 2 tests using 1 worker\n  1 passed (1s)\n")
    with pytest.raises(ValueError, match="Incomplete live"):
        metrics.test_counts(tmp_path)


def test_restore_requires_matching_live_log_and_clean_shutdown(tmp_path):
    report = dict(invoices=3, documents=1, chunks=1, exceptions=2, gross="45.00")
    (tmp_path / "release-restore.json").write_text(json.dumps(report))
    log = tmp_path / "release-live.log"
    summary = "Reconciled restore " + json.dumps(report)
    for output in (
        "5 passed\nserver stopped",
        summary,
        summary.replace("45.00", "40.00") + "\nserver stopped",
    ):
        log.write_text(output)
        with pytest.raises(ValueError, match="restore"):
            metrics.verified_restore(tmp_path)
    log.write_text(summary + "\nserver stopped\n")
    assert metrics.verified_restore(tmp_path) == report


def test_resource_measurement_must_match_evaluator(tmp_path):
    controls = dict(controls=20, invoice_records=100000, detection_seconds=12.2, total_seconds=14.1)
    assert metrics.resources(tmp_path, controls) is None
    (tmp_path / "release-peak.txt").write_text(
        json.dumps(controls) + "\n  14.22 real  13.97 user\n  2000  maximum resident set size\n"
    )
    assert metrics.resources(tmp_path, controls)["maximum_rss_bytes"] == 2000
    with pytest.raises(ValueError, match="resource"):
        metrics.resources(tmp_path, {**controls, "detection_seconds": 11.1})


def test_sql_counts_and_indicator_values_must_reconcile(monkeypatch):
    monkeypatch.setattr(metrics, "REGISTRY", {"RC-001": None})
    monkeypatch.setattr(metrics, "CATALOGUE", {"K01": "Duplicates"})
    reference = metrics.sha(metrics.ROOT / "tests/control_reference.py")
    item = dict(
        code="K01",
        name="Duplicates",
        population=3,
        evaluated=2,
        excluded=1,
        numerator="1",
        denominator="2",
        value="50.00",
        unit="%",
    )
    rule = dict(
        processed=3,
        unknown=1,
        detected=1,
        expected=1,
        tp=1,
        fp=0,
        fn=0,
        expected_sha256="a" * 64,
        detected_sha256="a" * 64,
    )
    sample = dict(
        all_controls=dict(
            reference_sha256=reference, total_seconds=3, other_19_seconds=2, rules={"RC-001": rule}
        ),
        indicators=[item],
        timings=dict(worker_rc003=dict(median_ms=1000)),
    )
    metrics.validate_results(sample)
    rule["detected_sha256"] = "b" * 64
    with pytest.raises(ValueError, match="RC-001"):
        metrics.validate_results(sample)
    rule["detected_sha256"] = rule["expected_sha256"]
    item["value"] = "100.00"
    with pytest.raises(ValueError, match="K01"):
        metrics.validate_results(sample)
