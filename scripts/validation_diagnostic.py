"""Replay the original model specification and feature ablation on validation only.

Run with PYTHONPATH=backend:. and the directory holding release-source and check-ml.
"""

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
from xgboost import XGBClassifier

from ml.data import load, targets_and_groups
from ml.features import FEATURES, build_features
from ml.metrics import metrics, tune
from ml.pipeline import Preprocessor


def compare(root: Path) -> dict:
    evaluation = json.loads((root / "check-ml/evaluation.json").read_bytes())
    config = evaluation["config"]
    split = (root / "check-ml/split.json").read_bytes()
    if hashlib.sha256(split).hexdigest() != evaluation["split_sha256"]:
        raise ValueError("Changed split")
    assignments = json.loads(split)
    tables, _, checksum, labels = load(root / "release-source")
    if checksum != evaluation["source_checksum"] or list(FEATURES) != config["features"]:
        raise ValueError("Different training data or schema")
    # Use logged purged IDs. Remove later arrivals even before feature construction.
    cutoff = date.fromisoformat(config["validation_end"])
    tables["invoices"] = [i for i in tables["invoices"] if i["invoice_date"] <= cutoff]
    invoices, x = build_features(tables)
    y, _, _ = targets_and_groups(tables, invoices, labels)
    ids = np.asarray([str(i["id"]) for i in invoices])
    train, valid = [np.isin(ids, assignments[name]) for name in ("train", "validation")]
    if (
        train.sum() != len(assignments["train"])
        or valid.sum() != len(assignments["validation"])
        or (train & valid).any()
    ):
        raise ValueError("Invalid chronological cohorts")
    prep = Preprocessor().fit(x[train])
    learn, check = prep.transform(x[train]), prep.transform(x[valid])
    counts = {}
    picks = {}
    for size, group in ((17, "original"), (len(FEATURES), "extended")):
        model = XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=config["seed"],
            n_jobs=1,
            tree_method="hist",
            eval_metric="logloss",
            scale_pos_weight=float((y[train] == 0).sum() / y[train].sum()),
        )
        model.fit(learn[:, :size], y[train])
        scores = model.predict_proba(check[:, :size])[:, 1]
        threshold = tune(y[valid], scores)
        counts[group] = dict(threshold=threshold, **metrics(y[valid], scores, threshold))
        picks[group] = scores >= threshold
    # This replay is descriptive only. Never pass these labels to model selection.
    by_scenario = {}
    for scenario in sorted({r["scenario"] for r in labels}):
        selected = [r for r in labels if r["scenario"] == scenario]
        truth, _, _ = targets_and_groups(tables, invoices, selected)
        relevant = truth[valid].astype(bool)
        if relevant.any():
            by_scenario[scenario] = dict(
                positives=int(relevant.sum()),
                **{k: int(np.sum(pred & relevant)) for k, pred in picks.items()},
            )
    return dict(
        source_sha256=checksum,
        split_sha256=evaluation["split_sha256"],
        validation_f1_policy=counts,
        overlapping_validation_hits=by_scenario,
    )


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
