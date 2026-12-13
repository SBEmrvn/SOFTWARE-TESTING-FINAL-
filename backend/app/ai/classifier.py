"""AI mineral classification (FR-4.1 to FR-4.4).

A Random Forest suggests a mineral from XRF composition, with a 0-100 confidence (FR-4.2).
An Isolation Forest plus explicit rules flag unusual patterns (FR-4.3).
Every result carries the "AI-assisted" label (FR-4.4). Nothing here approves anything (FR-4.5).

Training data: until the partner laboratory supplies labelled XRF results (SRS 2.7), the model is
trained on synthetic samples generated from published composition ranges of minerals mined in the
region. Replace `generate_training_data` with real labelled data when it is available.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier

from ..services.xrf import Measurement

MODEL_VERSION = "rf-synthetic-1.0"
AI_LABEL = "AI-assisted"
LOW_CONFIDENCE = 60.0

FEATURES = ["Sn", "Ta", "Nb", "W", "Fe", "Mn", "Si", "Al", "Au", "Be", "Li", "Ti",
            "S", "As", "Cu", "Pb", "Zn", "U", "Th", "Ca", "Mg", "K", "P"]

# Typical composition ranges in weight % (element basis, oxygen not reported).
PROFILES: dict[str, dict[str, tuple[float, float]]] = {
    "Cassiterite (tin ore)": {"Sn": (55, 78), "Fe": (0.5, 5), "Si": (1, 8), "Ta": (0, 1), "Nb": (0, 1), "Ti": (0, 1)},
    "Coltan (columbite-tantalite)": {"Ta": (18, 45), "Nb": (10, 35), "Fe": (4, 12), "Mn": (2, 10), "Sn": (0, 3), "Ti": (0, 3)},
    "Wolframite (tungsten ore)": {"W": (40, 60), "Fe": (4, 15), "Mn": (3, 12), "Si": (0, 5), "Ca": (0, 1)},
    "Gold-bearing quartz": {"Si": (33, 46), "Au": (0.0005, 0.02), "Fe": (0.5, 5), "S": (0.1, 3), "As": (0, 0.8), "Cu": (0, 0.5)},
    "Beryl": {"Be": (3.5, 5), "Al": (7, 10), "Si": (28, 31), "Fe": (0, 1)},
    "Spodumene (lithium ore)": {"Li": (2.5, 3.7), "Al": (12, 14.5), "Si": (28, 30), "Fe": (0, 1), "Na": (0, 0.5)},
    "Hematite (iron ore)": {"Fe": (50, 69), "Si": (1, 8), "Al": (0.5, 3), "P": (0, 0.2), "Mn": (0, 1)},
    "Barren quartz": {"Si": (43, 46.7), "Fe": (0, 1), "Al": (0, 1.5), "Ca": (0, 0.5)},
}


def featurize(measurements: list[Measurement]) -> np.ndarray:
    pct = {m.element: m.percent for m in measurements}
    # Log scale so trace elements (e.g. gold in ppm) still carry signal.
    return np.array([np.log10(pct.get(el, 0.0) + 1e-5) for el in FEATURES], dtype=float)


def generate_training_data(n_per_class: int = 300, seed: int = 42):
    rng = np.random.default_rng(seed)
    X, y = [], []
    for mineral, profile in PROFILES.items():
        for _ in range(n_per_class):
            ms = []
            for el in FEATURES:
                if el in profile:
                    lo, hi = profile[el]
                    v = rng.uniform(lo, hi)
                else:
                    v = rng.uniform(0, 0.05) if rng.random() < 0.3 else 0.0  # background traces
                ms.append(Measurement(el, v, "%"))
            X.append(featurize(ms))
            y.append(mineral)
    return np.array(X), np.array(y)


@dataclass
class Prediction:
    suggested_mineral: str
    confidence: float
    probabilities: dict[str, float]
    anomalies: list[dict] = field(default_factory=list)
    label: str = AI_LABEL
    model_version: str = MODEL_VERSION


class MineralClassifier:
    def __init__(self):
        X, y = generate_training_data()
        self.clf = RandomForestClassifier(n_estimators=150, random_state=42).fit(X, y)
        self.outlier = IsolationForest(n_estimators=150, contamination=0.01, random_state=42).fit(X)

    def predict(self, measurements: list[Measurement]) -> Prediction:
        if not measurements:
            raise ValueError("No XRF results to analyse")
        x = featurize(measurements).reshape(1, -1)
        proba = self.clf.predict_proba(x)[0]
        best = int(np.argmax(proba))
        confidence = round(float(proba[best]) * 100, 1)
        probs = {str(c): round(float(p) * 100, 1) for c, p in zip(self.clf.classes_, proba) if p > 0}
        pred = Prediction(str(self.clf.classes_[best]), confidence, probs)
        pred.anomalies = self.find_anomalies(measurements, x, confidence, pred.suggested_mineral)
        return pred

    def find_anomalies(self, measurements: list[Measurement], x: np.ndarray, confidence: float,
                       mineral: str | None = None) -> list[dict]:
        out: list[dict] = []
        pct = {m.element: m.percent for m in measurements}
        profile = PROFILES.get(mineral or "", {})
        total = sum(pct.values())
        if total > 102:
            out.append(_a("SUM_OVER_100", "high", f"Concentrations add up to {total:.1f}%, above 100%"))
        for el, limit in (("U", 0.05), ("Th", 0.05)):
            if pct.get(el, 0) > limit:
                out.append(_a("RADIOACTIVE", "high", f"{el} at {pct[el]:.3f}% is above {limit}% (radioactive)"))
        for el, limit in (("As", 1.0), ("Pb", 2.0), ("Hg", 0.01), ("Cd", 0.01)):
            if pct.get(el, 0) > limit:
                out.append(_a("TOXIC_ELEMENT", "medium", f"{el} at {pct[el]:.3f}% is above {limit}%"))
        # Unusual pattern: the statistical outlier model, or the composition does not fit the
        # suggested mineral's profile (a major element far outside its range, or a large
        # amount of an element the profile does not expect).
        misfit = [el for el, (lo, hi) in profile.items() if lo >= 1 and not (lo * 0.5 <= pct.get(el, 0) <= hi * 1.5)]
        foreign = [el for el, v in pct.items() if v >= 5 and el not in profile]
        if self.outlier.predict(x)[0] == -1 or misfit or foreign:
            detail = ", ".join(sorted(set(misfit + foreign)))
            msg = "Composition does not match any known mineral profile"
            if detail:
                msg += f" (unexpected levels of {detail})"
            out.append(_a("UNUSUAL_PATTERN", "medium", msg))
        if confidence < LOW_CONFIDENCE:
            out.append(_a("LOW_CONFIDENCE", "medium", f"Confidence {confidence}% is below {LOW_CONFIDENCE:.0f}%"))
        return out


def _a(code: str, severity: str, message: str) -> dict:
    return {"code": code, "severity": severity, "message": message}


_model: MineralClassifier | None = None
_lock = threading.Lock()


def get_classifier() -> MineralClassifier:
    global _model
    with _lock:
        if _model is None:
            _model = MineralClassifier()
        return _model


def known_minerals() -> list[str]:
    return list(PROFILES.keys())
