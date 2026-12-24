"""Deterministic binary metrics, including grouped score ties; no sklearn requirement."""

from typing import Any

import numpy as np


def metrics(y: Any, scores: Any, threshold: Any) -> Any:
    y, scores = np.asarray(y), np.asarray(scores, dtype=float)
    if (
        y.ndim != 1
        or not np.isscalar(threshold)
        or not np.isfinite(threshold)
        or y.size == 0
        or y.shape != scores.shape
        or not np.isfinite(scores).all()
        or not np.isin(y, [0, 1]).all()
    ):
        raise ValueError("Finite scores and nonempty binary truth required")
    predicted = scores >= threshold
    tp, fp = int(np.sum(predicted & (y == 1))), int(np.sum(predicted & (y == 0)))
    fn, tn = int(np.sum(~predicted & (y == 1))), int(np.sum(~predicted & (y == 0)))
    positives, negatives = tp + fn, tn + fp
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / positives if positives else None
    order = np.argsort(-scores, kind="stable")
    ordered_y, ordered_scores = y[order], scores[order]
    ends = np.r_[np.flatnonzero(np.diff(ordered_scores)), len(y) - 1]
    hits = np.cumsum(ordered_y)[ends]
    totals = ends + 1
    pr_auc = (
        float(np.sum(np.diff(np.r_[0, hits]) / positives * hits / totals)) if positives else None
    )
    roc_auc = (
        float(np.trapezoid(np.r_[0, hits / positives], np.r_[0, (totals - hits) / negatives]))
        if positives and negatives
        else None
    )
    return {
        "records": len(y),
        "positives": positives,
        "precision": precision,
        "recall": recall,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "pr_auc_average_precision": pr_auc,
        "roc_auc": roc_auc,
        "false_positive_rate": fp / negatives if negatives else None,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }


def tune(y: Any, scores: Any) -> Any:
    """Max validation F1; ties select highest threshold (fewest alerts)."""
    y, scores = np.asarray(y), np.asarray(scores)
    if (
        y.ndim != 1
        or y.shape != scores.shape
        or not len(y)
        or set(y) != {0, 1}
        or not np.isfinite(scores).all()
    ):
        raise ValueError("Validation needs both classes and finite scores")
    order = np.argsort(-scores, kind="stable")
    ends = np.r_[np.flatnonzero(np.diff(scores[order])), len(y) - 1]
    tp = np.cumsum(y[order])[ends]
    f1 = 2 * tp / (ends + 1 + y.sum())
    return float(scores[order][ends[int(np.argmax(f1))]])


def operating_points(y: Any, scores: Any) -> list[dict[str, Any]]:
    """Validation only. Keep whole score ties, favor recall then precision."""
    fallback = tune(y, scores)
    order = np.argsort(-scores, kind="stable")
    ranked = np.asarray(scores)[order]
    ends = np.r_[np.flatnonzero(np.diff(ranked)), len(order) - 1]
    hits = np.cumsum(np.asarray(y)[order])[ends]
    precision = hits / (ends + 1)
    points = []
    for floor in (0.5, 0.7, 0.85, None):
        if floor is None:
            threshold = fallback
        else:
            eligible = np.flatnonzero(precision >= floor)
            if not len(eligible):
                continue
            best = eligible[np.argmax(hits[eligible])]
            threshold = float(ranked[ends[best]])
        result = metrics(y, scores, threshold)
        points.append(
            {
                "precision_floor": floor,
                "threshold": threshold,
                **{k: result[k] for k in ("precision", "recall", "f1")},
            }
        )
    return points
