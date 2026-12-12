"""Checksum-pinned operator artifacts only; never deserialize user-uploaded models."""

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from ml import VERSION
from ml.features import FEATURES
from ml.pipeline import Preprocessor, explain, score


def inspect_manifest(root: Path, manifest_checksum: str) -> Any:
    if root.is_symlink() or (root / ".incomplete").exists():
        raise ValueError("Unavailable artifact")
    raw = (root / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest_checksum:
        raise ValueError("Manifest checksum mismatch")
    manifest = json.loads(raw)
    if manifest["version"] != VERSION or manifest["features"] != list(FEATURES):
        raise ValueError("Incompatible feature artifact")
    feature_path = Path(__file__).with_name("features.py")
    if (
        hashlib.sha256(feature_path.read_bytes()).hexdigest()
        != manifest["config"]["source_sha256"]["features.py"]
    ):
        raise ValueError("Feature implementation mismatch")
    if manifest["libraries"]["numpy"] != np.__version__:
        raise ValueError("NumPy artifact version mismatch")
    return manifest


def load_bundle(root: Path, manifest_checksum: str, name: str) -> Any:
    manifest = inspect_manifest(root, manifest_checksum)
    if (
        name not in {"baseline", "isolation_forest", "lof", "xgboost"}
        or name not in manifest["models"]
    ):
        raise ValueError("Model not available")
    config = manifest["models"][name]
    model = None
    if name != "baseline":
        path = root / f"{name}.joblib"
        if (
            path.is_symlink()
            or config["file"] != path.name
            or hashlib.sha256(path.read_bytes()).hexdigest() != config["sha256"]
        ):
            raise ValueError("Model checksum mismatch")
        import importlib.metadata

        import joblib

        packages = (
            ("scikit-learn", "xgboost", "joblib")
            if name == "xgboost"
            else ("scikit-learn", "joblib")
        )
        for package in packages:
            if importlib.metadata.version(package) != manifest["libraries"][package]:
                raise ValueError("Model dependency version mismatch")
        model = joblib.load(path)  # Trusted immutable operator directory, approved pinned manifest.
    return manifest, model, Preprocessor.restore(manifest["preprocessor"])


def predict(bundle: Any, name: Any, features: Any, explanations: Any = False) -> Any:
    manifest, model, preprocessing = bundle
    transformed = preprocessing.transform(np.asarray(features, dtype=float))
    if len(transformed) < 1 or len(transformed) > 1000:
        raise ValueError("Prediction batches must contain 1..1000 records")
    scores = score(model, name, transformed)
    if not np.isfinite(scores).all():
        raise ValueError("Model returned invalid scores")
    return {
        "scores": scores.tolist(),
        "flagged": (scores >= manifest["models"][name]["threshold"]).tolist(),
        "explanations": explain(model, name, transformed) if explanations else None,
        "notice": "Anomaly alerts require human review; they are not confirmed fraud.",
    }
