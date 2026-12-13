import json
import math

import pytest

from ml.drift import compare, monitor
from ml.governance_demo import generate, run


def test_identical_distribution_zero_and_counts_normalized():
    values = [float(i) for i in range(100)]
    result = compare(values, values)
    assert result["psi"] == 0 and result["drift_detected"] is False
    assert sum(result["reference_counts"]) == 100
    assert result["performance_degradation"] == "not_measured"


@pytest.mark.parametrize("value", [-10.0, 10.0])
def test_constant_reference_detects_both_directions(value):
    result = compare([0.0] * 100, [value] * 100)
    assert result["drift_detected"] and math.isfinite(result["psi"])
    assert result["bin_mode"] == "constant_reference_below_equal_above"


def test_psi_formula_and_reference_only_bins():
    reference = [float(i) for i in range(100)]
    result = compare(reference, [float(i + 100) for i in range(100)])
    identical = compare(reference, reference)
    assert result["bin_cuts"] == identical["bin_cuts"]
    a, b = result["reference_counts"], result["observed_counts"]
    p = [(v + 0.5) / (sum(a) + 0.5 * len(a)) for v in a]
    q = [(v + 0.5) / (sum(b) + 0.5 * len(b)) for v in b]
    assert result["psi"] == pytest.approx(
        sum((y - x) * math.log(y / x) for x, y in zip(p, q, strict=True))
    )


def test_missingness_explicit_and_insufficient_data_not_zero_drift():
    result = compare([1.0] * 200, [1.0] * 100 + [None] * 100)
    assert result["observed_missing_rate"] == 0.5 and result["drift_detected"]
    insufficient = compare([None] * 100, [None] * 100)
    assert insufficient["psi"] is None and insufficient["drift_detected"] is None
    assert monitor({"a": [None] * 100}, {"a": [None] * 100})["insufficient_data"] is True


@pytest.mark.parametrize("value", [float("nan"), float("inf"), True, "123"])
def test_invalid_observations_rejected(value):
    with pytest.raises(ValueError):
        compare([1.0] * 100, [value] * 100)


def test_window_bounds_and_schema():
    for a, b in [([1.0] * 99, [1.0] * 100), ([1.0] * 100, [1.0] * 5001)]:
        with pytest.raises(ValueError):
            compare(a, b)
    with pytest.raises(ValueError):
        monitor({"a": [1.0] * 100}, {"b": [1.0] * 100})
    with pytest.raises(ValueError):
        monitor({"a": [1.0] * 100, "b": [1.0] * 101}, {"a": [1.0] * 100, "b": [1.0] * 100})


def test_shift_reproducibility_and_real_export(tmp_path):
    assert generate(42, 200) == generate(42, 200)
    assert generate(42, 200) != generate(43, 200)
    report = run(tmp_path / "demo", 42, 2000)
    assert not report["stable"]["drift_detected"]
    assert report["shifted"]["drift_detected"]
    assert report["performance_degradation"] == "not_measured"
    assert len(report["file_sha256"]) == 3
    assert json.loads((tmp_path / "demo/report.json").read_text())["trained_model_called"] is False
    with pytest.raises(FileExistsError):
        run(tmp_path / "demo", 42, 2000)
