import hashlib
import json
from datetime import date

import numpy as np
import pytest

from ml.data import mature_splits, split, targets_and_groups
from ml.features import FEATURES
from ml.inference import load_bundle, predict
from ml.metrics import metrics, tune
from ml.pipeline import Preprocessor, train
from ml.policy import (
    authorize_prediction_dates,
    authorize_reviewer,
    authorize_scope,
    authorize_writer,
)


def artifact(root):
    import csv

    (root / "operational").mkdir(parents=True)
    (root / "ground_truth").mkdir()
    rows, labels = [], []
    for i in range(120):
        month = 1 if i < 60 else 2 if i < 90 else 3
        row = {
            "id": str(i),
            "invoice_date": f"2025-{month:02d}-{i % 25 + 1:02d}",
            "vendor_id": "v",
            "department_id": "d",
            "gross_amount": "50000.0000" if i % 5 == 0 else str(100 + i),
            "currency": "USD",
            "purchase_order_id": "",
            "invoice_number": str(i),
        }
        rows.append(row)
        if i % 5 == 0:
            labels.append(
                {
                    "entity_table": "invoices",
                    "entity_id": str(i),
                    "group_id": str(i),
                    "scenario": "amount",
                }
            )
    path = root / "operational" / "invoices.csv"
    with path.open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    truth = root / "ground_truth" / "labels.jsonl"
    truth.write_text("".join(json.dumps(label) + "\n" for label in labels))
    metadata = {
        "synthetic": True,
        "dataset_id": "test",
        "export": {
            "file_sha256": {"invoices": hashlib.sha256(path.read_bytes()).hexdigest()},
            "labels_sha256": hashlib.sha256(truth.read_bytes()).hexdigest(),
        },
    }
    (root / "metadata.json").write_text(json.dumps(metadata))


def test_chronology_and_group_contamination_purge():
    rows = [{"invoice_date": date(2025, m, 1)} for m in [1, 2, 2, 3, 3]]
    masks = split(rows, ["same", "same", "b", "c", "b"], date(2025, 1, 31), date(2025, 2, 28))
    assert [mask.tolist() for mask in masks] == [
        [True, False, False, False, False],
        [False, False, True, False, False],
        [False, False, False, True, False],
    ]
    with pytest.raises(ValueError):
        split(rows, ["same"] * 5, date(2025, 1, 31), date(2025, 2, 28))


def test_duplicate_obligations_and_recipe_groups_kept_together():
    invoices = [
        {"id": "a", "vendor_id": "v", "invoice_number": " x "},
        {"id": "b", "vendor_id": "v", "invoice_number": "X"},
        {"id": "c", "vendor_id": "w", "invoice_number": "C"},
    ]
    y, groups, unused = targets_and_groups(
        {},
        invoices,
        [
            {"entity_table": "invoices", "entity_id": "a", "group_id": "recipe"},
            {"entity_table": "invoices", "entity_id": "c", "group_id": "recipe"},
        ],
    )
    assert len(set(groups)) == 1
    assert y.tolist() == [1, 0, 1]
    assert unused == []


def test_preprocessor_is_train_only_and_roundtrips():
    x = np.ones((3, len(FEATURES)))
    x[:, 0] = [1, 2, 3]
    x[:, 1] = np.nan
    p = Preprocessor().fit(x)
    holdout = np.full((2, len(FEATURES)), 999999.0)
    before = p.document()
    p.transform(holdout)
    assert p.document() == before
    assert p.median[0] == 2 and p.median[1] == 0
    np.testing.assert_equal(p.transform(x), Preprocessor.restore(before).transform(x))
    with pytest.raises(ValueError):
        p.transform(np.ones((1, 2)))
    with pytest.raises(ValueError):
        p.transform(np.full((1, len(FEATURES)), np.inf))


def test_metrics_known_confusion_and_tied_ranking():
    report = metrics([1, 0, 1, 0], [1, 1, 0, 0], 1)
    assert report["confusion_matrix"] == {"tp": 1, "tn": 1, "fp": 1, "fn": 1}
    assert report["precision"] == report["recall"] == report["f1"] == 0.5
    assert report["roc_auc"] == report["pr_auc_average_precision"] == 0.5
    assert metrics([1, 0], [2, 1], 2)["roc_auc"] == 1
    assert metrics([0, 0], [2, 1], 3)["recall"] is None
    assert tune([0, 1], [0.0, 1.0]) == 1
    with pytest.raises(ValueError):
        tune([0, 0], [0.0, 1.0])
    with pytest.raises(ValueError):
        metrics([1], [np.nan], 0)


@pytest.mark.parametrize("role", ["auditor", "viewer", "unknown"])
def test_writers_denied(role):
    with pytest.raises(PermissionError):
        authorize_writer(role)


def test_independent_review_and_department_context():
    authorize_scope("admin", None, {"department_ids": ["a", "b"]})
    authorize_scope("analyst", "a", {"department_ids": ["a"]})
    with pytest.raises(PermissionError):
        authorize_scope("analyst", "a", {"department_ids": ["a", "b"]})
    with pytest.raises(PermissionError):
        authorize_reviewer("auditor", "same", "same")
    authorize_reviewer("auditor", "reviewer", "requester")


def test_inference_cannot_score_training_or_validation_period():
    with pytest.raises(ValueError):
        authorize_prediction_dates([{"invoice_date": date(2025, 10, 31)}], "2025-10-31")
    authorize_prediction_dates([{"invoice_date": date(2025, 11, 1)}], "2025-10-31")


def test_baseline_training_reproducibility_artifacts_inference_and_tamper(tmp_path):
    source = tmp_path / "data"
    artifact(source)
    paths = [tmp_path / "run1", tmp_path / "run2"]
    reports = [
        train(
            source, path, date(2025, 1, 31), date(2025, 2, 28), baseline_only=True, maturity_days=0
        )
        for path in paths
    ]
    assert reports[0]["models"]["baseline"]["test"] == reports[1]["models"]["baseline"]["test"]
    assert reports[0]["manifest_sha256"] == reports[1]["manifest_sha256"]
    loaded = load_bundle(paths[0], reports[0]["manifest_sha256"], "baseline")
    prediction = predict(loaded, "baseline", np.ones((1, len(FEATURES))), explanations=True)
    assert len(prediction["scores"]) == 1
    assert prediction["explanations"]["method"] == "train_median_replacement"
    assert "not confirmed fraud" in prediction["notice"]
    with pytest.raises(ValueError):
        predict(loaded, "baseline", np.ones((1001, len(FEATURES))))
    with pytest.raises(FileExistsError):
        train(source, paths[0], baseline_only=True)
    (paths[0] / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="checksum"):
        load_bundle(paths[0], reports[0]["manifest_sha256"], "baseline")


def test_all_candidates_and_shap_when_dependencies_installed(tmp_path):
    pytest.importorskip("sklearn")
    pytest.importorskip("xgboost")
    pytest.importorskip("shap")
    artifact(tmp_path / "data")
    report = train(
        tmp_path / "data", tmp_path / "run", date(2025, 1, 31), date(2025, 2, 28), maturity_days=0
    )
    assert not report["blocked"]
    for name in ["isolation_forest", "lof", "xgboost"]:
        assert report["models"][name]["test"]["records"] == 30
        loaded = load_bundle(tmp_path / "run", report["manifest_sha256"], name)
        assert np.isfinite(predict(loaded, name, np.ones((1, len(FEATURES))), True)["scores"]).all()


def test_label_maturation_embargo_excludes_unavailable_outcomes():
    rows = [
        {"id": "a", "invoice_date": date(2025, 1, 1)},
        {"id": "b", "invoice_date": date(2025, 1, 31)},
    ]
    masks = [np.array([True, True]), np.array([False, False]), np.array([False, False])]
    result = mature_splits(rows, masks, date(2025, 1, 31), date(2025, 2, 28), date(2025, 3, 31))
    assert result[0].tolist() == [True, False]
    rows[0]["id"] = "late"
    rows[1]["id"] = "other"
    late = mature_splits(
        rows,
        masks,
        date(2025, 1, 31),
        date(2025, 2, 28),
        date(2025, 3, 31),
        latest={"late": date(2025, 2, 1)},
    )
    assert not late[0].any()


def test_labels_file_tampering_rejected(tmp_path):
    artifact(tmp_path / "data")
    (tmp_path / "data/ground_truth/labels.jsonl").write_text("{}")
    with pytest.raises(ValueError, match="Ground truth checksum"):
        train(tmp_path / "data", tmp_path / "run", baseline_only=True)


def test_department_training_reuses_serve_scope_for_mixed_payments(tmp_path, monkeypatch):
    import ml.pipeline as pipeline

    source = {
        "invoices": [
            {"id": "a", "department_id": "d", "invoice_date": date(2025, 1, 1)},
            {"id": "b", "department_id": "other", "invoice_date": date(2025, 1, 1)},
        ],
        "payments": [{"id": "p"}],
        "payment_allocations": [
            {"id": "x", "payment_id": "p", "invoice_id": "a"},
            {"id": "y", "payment_id": "p", "invoice_id": "b"},
        ],
    }
    monkeypatch.setattr(pipeline, "load", lambda root: (source, {}, "checksum", []))

    def inspect_scope(tables):
        assert [r["id"] for r in tables["invoices"]] == ["a"]
        assert tables["payments"] == tables["payment_allocations"] == []
        raise RuntimeError("Scope verified before feature generation")

    monkeypatch.setattr(pipeline, "build_features", inspect_scope)
    with pytest.raises(RuntimeError, match="Scope verified"):
        train(tmp_path, tmp_path / "run", department_id="d")


def test_null_order_is_never_a_join_key_for_approval_labels():
    invoices = [
        {"id": i, "invoice_number": i, "vendor_id": "v", "purchase_order_id": None}
        for i in ("a", "b")
    ]
    tables = {"approval_records": [{"id": "x", "invoice_id": "a", "purchase_order_id": None}]}
    truth, groups, missing = targets_and_groups(
        tables,
        invoices,
        [{"entity_table": "approval_records", "entity_id": "x", "group_id": "one"}],
    )
    assert truth.tolist() == [1, 0]
    assert groups[0] != groups[1] and missing == []


def test_invalid_classifier_inputs_cannot_be_rounded_into_valid_metrics():
    with pytest.raises(ValueError):
        metrics([0.99, 1], [0.1, 0.2], 0.1)
    with pytest.raises(ValueError):
        metrics([0, 1], [0.1, 0.2], np.nan)
    with pytest.raises(ValueError):
        tune([0, 1], [1])
