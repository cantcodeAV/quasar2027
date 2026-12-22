""" "How to become eligible": the exact minimal changes that would make a student qualify."""

from collections import defaultdict
from typing import Any
from urllib.parse import quote

from app.engines.eligibility import Decision, decide, describe, leaf_parts

IMMUTABLE = {"branch", "gender", "category", "graduation_year"}
STRUCTURAL = "Non-actionable structural criterion (eligible for T&P appeal only)"

PROJECTS = {
    "SQL": "Build a placement-statistics report: 3 tables, 5 queries using JOIN, GROUP BY, HAVING.",
    "Python": "Write a command-line log analyser with tests for empty, duplicate and bad input.",
    "Data Structures": "Implement an LRU cache and a sliding-window counter, with edge-case tests.",
    "REST APIs": "Build a paginated CRUD API with validation, error responses and tests.",
    "Docker": "Containerise a small API with a non-root user, a health check and Compose.",
    "JavaScript": "Write a debounced search utility with tests for stale and empty responses.",
}


def learning_path(skill: str) -> list[dict[str, str]]:
    project = PROJECTS.get(skill, f"Build and document one small, working {skill} artifact.")
    return [
        {"step": "Learn", "detail": f"Revise the {skill} topics you lost marks on."},
        {"step": "Build", "detail": project},
        {"step": "Prove", "detail": f"Verify {skill} with your own work as evidence."},
    ]


def _step(leaf: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    ((op, args),) = leaf.items()
    name, target, _ = leaf_parts(args)
    step = {
        "rule": describe(leaf), "field": name, "actionable": True, "skill": None,
        "link": None, "learning_path": [],
    }  # fmt: skip
    if name in IMMUTABLE:
        return step | {"actionable": False, "action": STRUCTURAL}
    if name == "verified_skills":
        return step | {
            "action": f"Verify {target}",
            "skill": target,
            "link": f"/student/verify?skill={quote(target)}",
            "learning_path": learning_path(target),
        }
    current = facts[name]
    if name == "cgpa" and op in (">=", ">", "=="):
        goal = target + 0.01 if op == ">" else target
        if goal > current:
            return step | {"action": f"Raise CGPA by {goal - current:.2f} in next semester"}
    if name == "active_backlogs" and op in ("<=", "<", "=="):
        goal = target - 1 if op == "<" else target
        if 0 <= goal < current:
            return step | {"action": f"Clear {current - goal} active backlog(s)"}
    if op in (">=", ">", "=="):
        goal = target + 1 if op == ">" else target
        if goal > current:
            label = {"leetcode_solved": "LeetCode problem(s)", "projects_count": "project(s)"}
            return step | {"action": f"Add {goal - current} {label.get(name, name)}"}
    return step | {"actionable": False, "action": STRUCTURAL}


def recourse(decision: Decision, facts: dict[str, Any]) -> dict[str, Any]:
    steps = [_step(leaf, facts) for leaf in decision.failed]
    if decision.policy_block:
        steps.append(
            {
                "rule": f"BLOCKED_BY_OFFER_POLICY: {decision.policy_block}",
                "field": "offer_policy", "actionable": False, "action": STRUCTURAL,
                "skill": None, "link": None, "learning_path": [],
            }
        )  # fmt: skip
    return {"steps": steps, "achievable": bool(steps) and all(s["actionable"] for s in steps)}


def skill_unlocks(drives: list[dict[str, Any]], facts: dict[str, Any]) -> list[dict[str, Any]]:
    """For each missing skill, the drives that verifying it *alone* would open, counted live."""
    missing: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for drive in drives:
        for leaf in decide(drive["rule"], drive["policy"], facts).failed:
            name, value, _ = leaf_parts(next(iter(leaf.values())))
            if name == "verified_skills":
                missing[value].append(drive)
    out = []
    for skill, candidates in missing.items():
        after = facts | {"verified_skills": [*facts["verified_skills"], skill]}
        opened = [d for d in candidates if decide(d["rule"], d["policy"], after).eligible]
        out.append(
            {
                "skill": skill,
                "unlocks": len(opened),
                "needed_by": len(candidates),
                "drives": [f"{d['company_name']} - {d['role_title']}" for d in opened],
                "link": f"/student/verify?skill={quote(skill)}",
            }
        )
    return sorted(out, key=lambda x: (-x["unlocks"], -x["needed_by"], x["skill"]))
