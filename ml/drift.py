"""Reference-fitted numeric PSI; distribution change is not performance loss."""

import hashlib
import json
from typing import Any

import numpy as np

VERSION = "1.0.0"


def compare(
    reference: list[float | None],
    observed: list[float | None],
    *,
    bins: int = 10,
    threshold: float = 0.25,
    minimum: int = 100,
) -> dict[str, Any]:
    if (
        type(bins) is not int
        or type(minimum) is not int
        or type(threshold) not in (int, float)
        or not 2 <= bins <= 20
        or not 0 < threshold <= 10
        or not 10 <= minimum <= 5000
    ):
        raise ValueError("Invalid monitoring configuration")
    if not minimum <= len(reference) <= 5000 or not minimum <= len(observed) <= 5000:
        raise ValueError("Each monitoring window must contain minimum..5000 rows")
    for window in (reference, observed):
        if any(
            v is not None and (type(v) not in (int, float) or not np.isfinite(v)) for v in window
        ):
            raise ValueError("Only finite numeric observations or explicit missing values")
    a, b = [
        np.asarray([v for v in values if v is not None], dtype=float)
        for values in (reference, observed)
    ]
    if len(a) < minimum or len(b) < minimum:
        return {
            "status": "insufficient_data",
            "psi": None,
            "drift_detected": None,
            "reference_rows": len(reference),
            "observed_rows": len(observed),
            "reference_valid": len(a),
            "observed_valid": len(b),
            "performance_degradation": "not_measured",
        }
    # All cuts fitted on reference ONLY; constants have explicit below/equal/above bins.
    cuts = np.unique(np.quantile(a, np.linspace(0, 1, bins + 1)[1:-1]))
    constant = bool(np.all(a == a[0]))
    counts = []
    for values, total in ((a, len(reference)), (b, len(observed))):
        numeric = (
            np.array([(values < a[0]).sum(), (values == a[0]).sum(), (values > a[0]).sum()])
            if constant
            else np.bincount(np.searchsorted(cuts, values, side="right"), minlength=len(cuts) + 1)
        )
        counts.append(np.append(numeric, total - len(values)))  # Explicit missing-value bin.
    # Jeffreys smoothing, then normalize; no ad-hoc epsilon percentages.
    p, q = [(v + 0.5) / (v.sum() + 0.5 * len(v)) for v in counts]
    psi = float(np.sum((q - p) * np.log(q / p)))
    return {
        "status": "measured",
        "psi": psi,
        "drift_detected": psi >= threshold,
        "threshold": threshold,
        "bin_cuts": [float(a[0])] if constant else cuts.tolist(),
        "bin_mode": "constant_reference_below_equal_above" if constant else "reference_quantiles",
        "smoothing": 0.5,
        "reference_counts": counts[0].tolist(),
        "observed_counts": counts[1].tolist(),
        "reference_rows": len(reference),
        "observed_rows": len(observed),
        "reference_missing_rate": (len(reference) - len(a)) / len(reference),
        "observed_missing_rate": (len(observed) - len(b)) / len(observed),
        "performance_degradation": "not_measured",
        "algorithm_version": VERSION,
    }


def monitor(
    reference: dict[str, list[float | None]],
    observed: dict[str, list[float | None]],
    *,
    threshold: float = 0.25,
    minimum: int = 100,
) -> dict[str, Any]:
    if not reference or set(reference) != set(observed) or len(reference) > 50:
        raise ValueError("Identical bounded feature schemas required")
    if (
        len({len(v) for v in reference.values()}) != 1
        or len({len(v) for v in observed.values()}) != 1
    ):
        raise ValueError("Aligned feature rows required")
    results = {
        key: compare(reference[key], observed[key], threshold=threshold, minimum=minimum)
        for key in sorted(reference)
    }

    def checksum(value: Any) -> str:
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()

    return {
        "features": results,
        "reference_sha256": checksum(reference),
        "observed_sha256": checksum(observed),
        "algorithm_version": VERSION,
        "drift_detected": any(v["drift_detected"] is True for v in results.values()),
        "insufficient_data": any(v["status"] != "measured" for v in results.values()),
        "performance_degradation": "not_measured",
    }
