"""Machine-learning classifier wrapper (Option B).

Loads a serialised scikit-learn model (Random Forest / SVM) trained on labelled
driver-behaviour data and exposes the same ``classify`` interface as
:class:`~inference.rule_engine.RuleEngine`, so the two are drop-in replacements.

The trained artifact is a joblib pickle of a dict:
    {"model": <fitted estimator>, "classes": ["NORMAL", "DROWSY_WARNING", ...]}
The estimator must accept the 7-feature vector from ``Features.to_vector()``.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import numpy as np

from detection.feature_extractor import Features

from .state import Classification, DriverState


class MLModel:
    def __init__(self, model_path: str):
        import joblib  # lazy

        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(f"ML model not found: {path}")
        bundle = joblib.load(path)
        self._model = bundle["model"]
        self._classes: List[str] = list(
            bundle.get("classes", [s.value for s in DriverState])
        )

    def classify(self, features: Features) -> Classification:
        vector = features.to_vector().reshape(1, -1)

        confidence = 1.0
        if hasattr(self._model, "predict_proba"):
            proba = self._model.predict_proba(vector)[0]
            idx = int(np.argmax(proba))
            confidence = float(proba[idx])
            label = self._label_for(idx)
        else:
            label = str(self._model.predict(vector)[0])

        try:
            state = DriverState(label)
        except ValueError:
            state = DriverState.NORMAL

        return Classification(state, confidence=confidence)

    def _label_for(self, idx: int) -> str:
        model_classes = getattr(self._model, "classes_", None)
        if model_classes is not None:
            return str(model_classes[idx])
        return self._classes[idx]


def load_classifier(config) -> "object":
    """Factory: return an ML classifier if configured & available, else RuleEngine.

    Keeps ``main.py`` agnostic about which classifier backs the pipeline.
    """
    from .rule_engine import RuleEngine

    thresholds = config.get_path("thresholds", {})
    model_path = config.get_path("inference.model_path")
    if model_path:
        try:
            return MLModel(model_path)
        except Exception:
            # Fall back to the always-available rule engine.
            pass
    return RuleEngine(thresholds)
