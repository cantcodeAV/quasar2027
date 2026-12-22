"""Two-phase readiness: a transparent weighted score, then LightGBM once there is real history.

Both phases use the same four features and return the same shape. Gender and category are never
features. `engine` always names the method that actually produced the numbers.
"""

from typing import Any

import lightgbm as lgb
import numpy as np

MIN_OUTCOMES = 200
AT_RISK_BELOW = 50.0
FEATURES = {
    "skill_match": ("Verified skill match", 40),
    "mock": ("Latest mock drive", 25),
    "academic": ("Academic standing", 20),
    "proof": ("Proof freshness and projects", 15),
}


def features(s: dict[str, Any]) -> dict[str, float]:
    """Each feature is between 0 and 1."""
    have = set(s["verified_skills"])
    match = max((len(have & set(job)) / len(job) for job in s["jobs"] if job), default=0.0)
    return {
        "skill_match": match,  # share of the best-fitting open job that is already verified
        "mock": s["mock"],
        "academic": 0.7 * s["cgpa"] / 10 + 0.3 * (s["active_backlogs"] == 0),
        "proof": 0.6 * s["freshness"] + 0.4 * min(s["projects_count"], 5) / 5,
    }


def _factors(points: dict[str, float], feats: dict[str, float]) -> list[dict[str, Any]]:
    return [
        {
            "factor": key,
            "label": label,
            "value": round(feats[key], 3),
            "contribution": round(points[key], 2),
            "max": weight,
        }
        for key, (label, weight) in FEATURES.items()
    ]


def deterministic(s: dict[str, Any]) -> dict[str, Any]:
    feats = features(s)
    points = {k: weight * feats[k] for k, (_, weight) in FEATURES.items()}
    return {
        "engine": "DETERMINISTIC",
        "unit": "points",
        "base": 0.0,
        "score": round(sum(points.values()), 2),
        "factors": _factors(points, feats),
    }


def train(outcomes: list[tuple[dict[str, float], bool]]) -> lgb.Booster | None:
    """Fit on past outcomes, or return None while there is too little or one-sided history."""
    labels = np.array([placed for _, placed in outcomes], dtype=float)
    if len(outcomes) < MIN_OUTCOMES or labels.min() == labels.max():
        return None
    rows = np.array([[f[k] for k in FEATURES] for f, _ in outcomes])
    params = {
        "objective": "binary", "num_leaves": 7, "min_data_in_leaf": 15, "learning_rate": 0.05,
        "seed": 2027, "deterministic": True, "force_row_wise": True, "num_threads": 2,
        "verbose": -1,
    }  # fmt: skip
    return lgb.train(params, lgb.Dataset(rows, labels), num_boost_round=80)


def predict(booster: lgb.Booster, students: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Probability of placement with exact TreeSHAP contributions (in log-odds)."""
    feats = [features(s) for s in students]
    rows = np.array([[f[k] for k in FEATURES] for f in feats])
    chance = booster.predict(rows)
    shap = booster.predict(rows, pred_contrib=True)  # one column per feature, then the base value
    return [
        {
            "engine": "LIGHTGBM",
            "unit": "log-odds",
            "base": round(float(contrib[-1]), 3),
            "score": round(100 * float(p), 2),
            "factors": _factors(dict(zip(FEATURES, map(float, contrib[:-1]), strict=True)), f),
        }
        for p, contrib, f in zip(chance, shap, feats, strict=True)
    ]


def forecast(
    students: list[dict[str, Any]], outcomes: list[tuple[dict[str, float], bool]], synthetic: bool
) -> dict[str, Any]:
    booster = train(outcomes)
    results = predict(booster, students) if booster else [deterministic(s) for s in students]
    scored = {s["id"]: r for s, r in zip(students, results, strict=True)}
    scores = [r["score"] for r in results]
    return {
        "engine": "LIGHTGBM" if booster else "DETERMINISTIC",
        "outcomes": len(outcomes),
        "outcomes_needed": MIN_OUTCOMES,
        "synthetic_training_data": bool(booster) and synthetic,
        "placement_forecast": round(sum(scores) / len(scores), 1) if scores else None,
        "at_risk_ids": [sid for sid, r in scored.items() if r["score"] < AT_RISK_BELOW],
        "students": scored,
    }
