"""Pre-publish rule simulator and Four-Fifths (80%) fairness check. Pure functions."""

from collections import Counter, defaultdict
from typing import Any

from app.engines.eligibility import decide

AXES = ("gender", "category", "branch")
MIN_GROUP_SIZE = 5
THRESHOLD = 0.80

PASS, FAIL = "PASS", "FAIL"
INSUFFICIENT, NOBODY = "INSUFFICIENT_DATA", "NO_ONE_QUALIFIES"


def axis_fairness(outcomes: list[tuple[str, bool]]) -> dict[str, Any]:
    """Impact ratio for one axis, given (group, qualified) pairs."""
    total, qualified = Counter(), Counter()
    for group, ok in outcomes:
        total[group] += 1
        qualified[group] += ok
    groups = [
        {
            "group": g,
            "total": n,
            "qualified": qualified[g],
            "rate": qualified[g] / n,
            "counted": n >= MIN_GROUP_SIZE,
        }
        for g, n in sorted(total.items())
    ]
    rates = [g["rate"] for g in groups if g["counted"]]
    if not any(qualified.values()):
        status, ratio = NOBODY, None
    elif len(rates) < 2 or max(rates) == 0:
        status, ratio = INSUFFICIENT, None
    else:
        ratio = min(rates) / max(rates)
        status = PASS if ratio >= THRESHOLD else FAIL
    return {"status": status, "ratio": ratio, "groups": groups}


def fairness(cohort: list[dict[str, Any]], qualified_ids: set) -> dict[str, Any]:
    axes = {
        axis: axis_fairness([(s[axis], s["id"] in qualified_ids) for s in cohort]) for axis in AXES
    }
    statuses = [a["status"] for a in axes.values()]
    # Anything short of a pass on every axis is reported as such, never rounded up to PASS.
    overall = next((s for s in (NOBODY, FAIL, INSUFFICIENT) if s in statuses), PASS)
    ratios = [a["ratio"] for a in axes.values() if a["ratio"] is not None]
    return {"status": overall, "min_impact_ratio": min(ratios, default=None), "axes": axes}


def simulate(
    cohort: list[dict[str, Any]], rule: dict[str, Any], policy: dict[str, Any]
) -> dict[str, Any]:
    qualified: set = set()
    reasons: Counter[str] = Counter()
    excluded = []
    branches: dict[str, dict[str, int]] = defaultdict(lambda: {"qualified": 0, "excluded": 0})
    policy_blocked = 0
    for student in cohort:
        decision = decide(rule, policy, student)
        branches[student["branch"]]["qualified" if decision.eligible else "excluded"] += 1
        if decision.eligible:
            qualified.add(student["id"])
            continue
        policy_blocked += decision.policy_block is not None
        reasons.update(decision.reasons)
        excluded.append(
            {
                "student_id": student["id"],
                "name": student["name"],
                "branch": student["branch"],
                "reasons": decision.reasons,
            }
        )
    result = fairness(cohort, qualified)
    return {
        "total": len(cohort),
        "qualified_count": len(qualified),
        "excluded_count": len(excluded),
        "blocked_by_offer_policy": policy_blocked,
        "branch_split": [{"branch": b, **v} for b, v in sorted(branches.items())],
        "exclusion_reasons": [{"reason": r, "count": n} for r, n in reasons.most_common()],
        "excluded_sample": excluded[:50],
        "fairness": result,
        "four_fifths_ratio": result["min_impact_ratio"],
        "four_fifths_pass": result["status"] == PASS,
    }
