"""Reproducible chronological synthetic research, with honest unavailable-model outcomes."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np

from app.modules.risk.controls.engine import Scope, Snapshot
from ml import VERSION
from ml.data import load, mature_splits, split, targets_and_groups
from ml.features import FEATURES, build_features, stamp
from ml.metrics import metrics, operating_points, tune


class Preprocessor:
    def fit(self, x: Any) -> Any:
        self.median = np.array(
            [np.median(c[np.isfinite(c)]) if np.isfinite(c).any() else 0 for c in x.T]
        )
        filled = np.where(np.isnan(x), self.median, x)
        self.scale = np.quantile(filled, 0.75, axis=0) - np.quantile(filled, 0.25, axis=0)
        self.scale[self.scale == 0] = 1
        return self

    def transform(self, x: Any) -> Any:
        if x.ndim != 2 or x.shape[1] != len(FEATURES) or np.isinf(x).any():
            raise ValueError("Feature schema mismatch/nonfinite values")
        result = (np.where(np.isnan(x), self.median, x) - self.median) / self.scale
        return np.clip(result, -1e6, 1e6)

    def document(self) -> Any:
        return {"median": self.median.tolist(), "scale": self.scale.tolist()}

    @classmethod
    def restore(cls, doc: Any) -> Any:
        result = cls()
        result.median, result.scale = np.asarray(doc["median"]), np.asarray(doc["scale"])
        if (
            result.median.shape != (len(FEATURES),)
            or result.scale.shape != (len(FEATURES),)
            or not np.isfinite(result.median).all()
            or not np.isfinite(result.scale).all()
            or (result.scale <= 0).any()
        ):
            raise ValueError("Invalid preprocessing artifact")
        return result


def score(model: Any, name: Any, x: Any) -> Any:
    if name == "baseline":
        return x[:, 0]
    if name == "xgboost":
        return model.predict_proba(x)[:, 1]
    return -model.score_samples(x)


def explain(model: Any, name: Any, x: Any) -> Any:
    if name in {"xgboost", "isolation_forest"}:
        import shap

        explainer = shap.TreeExplainer(model)
        values = np.asarray(explainer.shap_values(x)).reshape(len(x), len(FEATURES))
        base = np.asarray(explainer.expected_value).reshape(-1).tolist()
        return {
            "method": "tree_shap",
            "output_units": "raw_margin"
            if name == "xgboost"
            else "isolation_path_length_not_anomaly_score",
            "base_values": base,
            "contributions": values.tolist(),
            "features": list(FEATURES),
        }
    original = score(model, name, x)
    deltas = []
    for column in range(len(FEATURES)):
        replaced = x.copy()
        replaced[:, column] = 0  # Train median in standardized coordinates.
        deltas.append((original - score(model, name, replaced)).tolist())
    return {
        "method": "train_median_replacement",
        "output_units": "score_delta_not_additive_or_causal",
        "contributions": np.asarray(deltas).T.tolist(),
        "features": list(FEATURES),
    }


def write(path: Any, value: Any) -> Any:
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def fit_weighted(estimator: Any, train_x: Any, train_y: Any, val_x: Any, val_y: Any) -> Any:
    """Select weight and cut jointly before scoring any holdout observations."""
    from sklearn.base import clone

    ratio = float((train_y == 0).sum() / train_y.sum())
    choices = []
    curves = []
    for weight in sorted({1.0, ratio**0.5, ratio}):
        fitted = clone(estimator).set_params(scale_pos_weight=weight).fit(train_x, train_y)
        points = operating_points(val_y, score(fitted, "xgboost", val_x))
        curves.append({"weight": weight, "points": points})
        for point in points:
            floor = point["precision_floor"]
            if floor in (0.7, None):
                priority = (
                    floor is not None,
                    point["recall"] if floor else point["f1"],
                    point["precision"],
                    -weight,
                )
                choices.append((priority, fitted, point["threshold"]))
    _, model, threshold = max(choices, key=lambda option: option[0])
    return model, threshold, curves


def train(
    root: Any,
    output: Any,
    train_end: Any = date(2025, 8, 31),
    validation_end: Any = date(2025, 10, 31),
    seed: Any = 42,
    baseline_only: Any = False,
    mlflow_uri: Any = None,
    maturity_days: Any = 30,
    department_id: Any = None,
) -> Any:
    started = perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    (output / ".incomplete").touch()
    tables, meta, checksum, labels = load(root)
    if department_id:
        dates = [r["invoice_date"] for r in tables["invoices"]]
        scope = Scope(
            min(dates), max(dates), stamp(str(max(dates)) + "T23:59:59+00:00"), str(department_id)
        )
        tables = Snapshot(tables, scope).tables
        if not tables["invoices"]:
            raise ValueError("Department has no invoices")
    invoices, x = build_features(tables)
    y, groups, unsupported = targets_and_groups(tables, invoices, labels)
    masks = split(invoices, groups, train_end, validation_end)
    group_purged = int(len(invoices) - sum(m.sum() for m in masks))
    observation_end = date.fromisoformat(
        meta.get("config", {}).get("end", str(max(r["invoice_date"] for r in invoices)))
    )
    latest: dict[str, date] = {}
    payment_times = {
        str(r["id"]): stamp(r["executed_at"]).date()
        for r in tables.get("payments", [])
        if r.get("status", "executed") == "executed" and r.get("executed_at")
    }
    for row in tables.get("payment_allocations", []):
        iid = str(row["invoice_id"])
        when = payment_times.get(str(row["payment_id"]))
        if when:
            latest[iid] = max(when, latest.get(iid, when))
    for row in tables.get("approval_records", []):
        if row.get("invoice_id") and row.get("decided_at"):
            iid, when = str(row["invoice_id"]), stamp(row["decided_at"]).date()
            latest[iid] = max(when, latest.get(iid, when))
    masks = mature_splits(
        invoices, masks, train_end, validation_end, observation_end, maturity_days, latest
    )
    if any(not mask.any() for mask in masks):
        raise ValueError(
            "No mature records in a split; choose dates before looking at test results"
        )
    train_mask, val_mask, test_mask = masks
    if set(y[train_mask]) != {0, 1} or set(y[val_mask]) != {0, 1}:
        raise ValueError(
            "Train and validation require both classes; do not resplit using test outcomes"
        )
    preprocessing = Preprocessor().fit(x[train_mask])
    train_x, val_x, test_x = [preprocessing.transform(x[mask]) for mask in masks]
    source_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(__file__).parent.glob("*.py"))
    }
    config = {
        "version": VERSION,
        "seed": seed,
        "train_end": str(train_end),
        "validation_end": str(validation_end),
        "currency": "USD",
        "features": list(FEATURES),
        "xgboost_policy": "max_validation_recall_at_precision_0.70_else_best_f1",
        "threshold_policy": "maximum_validation_f1_highest_threshold_tie",
        "lof_train_cap": 10000,
        "label_maturity_days": maturity_days,
        "department_id": str(department_id) if department_id else None,
        "observation_end": str(observation_end),
        "source_sha256": source_hashes,
    }
    split_doc = {
        name: [str(r["id"]) for r, keep in zip(invoices, mask, strict=True) if keep]
        for name, mask in zip(("train", "validation", "test"), masks, strict=True)
    }
    write(output / "split.json", split_doc)
    report = {
        "status": "research_only",
        "config": config,
        "dataset_id": meta["dataset_id"],
        "source_checksum": checksum,
        "labels_checksum": meta["export"]["labels_sha256"],
        "dataset_metadata": meta,
        "split_sha256": hashlib.sha256((output / "split.json").read_bytes()).hexdigest(),
        "unsupported_label_tables": unsupported,
        "input_records": len(invoices),
        "feature_matrix_sha256": hashlib.sha256(x.tobytes()).hexdigest(),
        "group_purged_records": group_purged,
        "immature_records_excluded": int(len(invoices) - sum(m.sum() for m in masks))
        - group_purged,
        "purged_records": int(len(invoices) - sum(m.sum() for m in masks)),
        "splits": {
            name: {
                "records": int(mask.sum()),
                "positives": int(y[mask].sum()),
                "prevalence": float(y[mask].mean()),
            }
            for name, mask in zip(("train", "validation", "test"), masks, strict=True)
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
        "models": {},
        "mlflow": "not_requested",
    }
    models: dict[str, Any] = {"baseline": None}
    blocked = []
    if not baseline_only:
        for name in ("isolation_forest", "lof", "xgboost"):
            try:
                import joblib

                if name == "isolation_forest":
                    from sklearn.ensemble import IsolationForest

                    model = IsolationForest(
                        n_estimators=200, max_samples=256, random_state=seed, n_jobs=1
                    )
                elif name == "lof":
                    from sklearn.neighbors import LocalOutlierFactor

                    model = LocalOutlierFactor(n_neighbors=35, novelty=True, n_jobs=1)
                else:
                    from xgboost import XGBClassifier

                    model = XGBClassifier(
                        n_estimators=200,
                        max_depth=4,
                        learning_rate=0.05,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        random_state=seed,
                        n_jobs=1,
                        tree_method="hist",
                        eval_metric="logloss",
                    )
                models[name] = model
                for package in ("scikit-learn", "xgboost", "joblib"):
                    try:
                        report["environment"][package] = importlib.metadata.version(package)
                    except importlib.metadata.PackageNotFoundError:
                        pass
            except ImportError as exc:
                blocked.append(f"{name} dependencies unavailable: {exc.name}")
    for name, model in models.items():
        fit_started = perf_counter()
        if name == "lof":
            indices = np.sort(
                np.random.default_rng(seed).choice(
                    len(train_x), size=min(10000, len(train_x)), replace=False
                )
            )
            model.fit(
                train_x[indices]
            )  # No label filtering; training contamination remains visible.
        elif name == "xgboost":
            model, selected, curves = fit_weighted(
                model, train_x, y[train_mask], val_x, y[val_mask]
            )
        elif model is not None:
            model.fit(train_x)
        fit_seconds = perf_counter() - fit_started
        val_scores = score(model, name, val_x)
        threshold = selected if name == "xgboost" else tune(y[val_mask], val_scores)
        inference_started = perf_counter()
        test_scores = score(model, name, preprocessing.transform(x[test_mask])).copy()
        batch_seconds = perf_counter() - inference_started
        timings = []
        for row in x[test_mask][: min(100, len(test_x))]:
            tick = perf_counter()
            float(score(model, name, preprocessing.transform(row.reshape(1, -1)))[0])
            timings.append((perf_counter() - tick) * 1000)
        entry = {
            "threshold": threshold,
            "fit_seconds": fit_seconds,
            "fit_records": len(indices) if name == "lof" else len(train_x),
            "validation": metrics(y[val_mask], val_scores, threshold),
            "test": metrics(y[test_mask], test_scores, threshold),
            "inference": {
                "batch_seconds": batch_seconds,
                "scope": "preprocessing_and_score_only_excludes_feature_generation_io_http",
                "batch_records": len(test_x),
                "amortized_ms": batch_seconds * 1000 / len(test_x),
                "single_samples": len(timings),
                "single_p50_ms": float(np.median(timings)),
                "single_p95_ms": float(np.quantile(timings, 0.95)),
            },
            "parameters": {
                k: (None if isinstance(v, float) and not np.isfinite(v) else v)
                for k, v in model.get_params().items()
            }
            if model is not None
            else {"score": "train_robust_scaled_log_amount"},
        }
        if name == "xgboost":
            entry["validation_tradeoffs"] = curves
        try:
            entry["explanation_sample"] = explain(model, name, test_x[:1])
            if name in {"xgboost", "isolation_forest"}:
                report["environment"]["shap"] = importlib.metadata.version("shap")
        except ImportError as exc:
            entry["explanation_status"] = f"unavailable: {exc.name}"
            blocked.append(f"{name} explanation dependencies unavailable")
        if model is not None:
            joblib.dump(model, output / f"{name}.joblib")
        report["models"][name] = entry
    for name in ("isolation_forest", "lof", "xgboost"):
        if name not in report["models"]:
            report["models"][name] = {
                "status": "not_requested" if baseline_only else "blocked_dependencies",
                "test": None,
            }
    manifest = {
        "version": VERSION,
        "features": list(FEATURES),
        "currency": "USD",
        "prediction_time": "invoice_date_00_UTC_effective_event_replay",
        "department_ids": sorted({str(r["department_id"]) for r in invoices}),
        "dataset_id": meta["dataset_id"],
        "libraries": report["environment"],
        "preprocessor": preprocessing.document(),
        "models": {
            name: {
                "threshold": doc["threshold"],
                "file": f"{name}.joblib" if name != "baseline" else None,
                "sha256": hashlib.sha256((output / f"{name}.joblib").read_bytes()).hexdigest()
                if name != "baseline"
                else None,
            }
            for name, doc in report["models"].items()
            if "threshold" in doc
        },
        "config": config,
        "promotion": "not_approved",
    }
    write(output / "manifest.json", manifest)
    report["manifest_sha256"] = hashlib.sha256((output / "manifest.json").read_bytes()).hexdigest()
    if mlflow_uri:
        if not mlflow_uri.startswith("file:"):
            raise ValueError("Only operator-selected local file MLflow tracking is supported")
        try:
            import mlflow

            mlflow.set_tracking_uri(mlflow_uri)
            mlflow.set_experiment("risklens-synthetic-research")
            with mlflow.start_run() as run:
                mlflow.log_params(
                    {"seed": seed, "dataset_id": meta["dataset_id"], "source_checksum": checksum}
                )
                for name, doc in report["models"].items():
                    if doc.get("test"):
                        mlflow.log_metrics(
                            {f"{name}_{key}": doc["test"][key] for key in ("precision", "f1")}
                        )
                mlflow.log_artifact(str(output / "manifest.json"))
                report["mlflow"] = {"run_id": run.info.run_id}
        except ImportError:
            blocked.append("MLflow unavailable")
            report["mlflow"] = "blocked_dependency"
    report["blocked"] = blocked
    report["duration_seconds"] = perf_counter() - started
    write(output / "evaluation.json", report)
    (output / ".incomplete").unlink()
    return report


def main() -> Any:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--train-end", type=date.fromisoformat, default=date(2025, 8, 31))
    parser.add_argument("--validation-end", type=date.fromisoformat, default=date(2025, 10, 31))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--mlflow-uri")
    parser.add_argument("--department")
    args = parser.parse_args()
    report = train(
        args.artifact,
        args.output,
        args.train_end,
        args.validation_end,
        args.seed,
        args.baseline_only,
        args.mlflow_uri,
        department_id=args.department,
    )
    print(
        json.dumps(
            {
                "models": {k: v.get("test") for k, v in report["models"].items()},
                "blocked": report["blocked"],
            }
        )
    )
    raise SystemExit(2 if report["blocked"] else 0)


if __name__ == "__main__":
    main()
