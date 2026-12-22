"""Deterministic eligibility: a small JSON-Logic evaluator plus the campus offer policy.

No LLM calls and no clock: the same facts and rule always give the same result.
"""

from dataclasses import dataclass, field
from typing import Any

# Gender and category are deliberately absent: a rule may not select on them.
RULE_FIELDS = {
    "cgpa", "active_backlogs", "branch", "graduation_year",
    "leetcode_solved", "projects_count", "verified_skills",
}  # fmt: skip
_COMPARE = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "in": lambda a, b: a in b,
}
_NUMERIC = {"cgpa", "active_backlogs", "graduation_year", "leetcode_solved", "projects_count"}
MAX_DEPTH, MAX_CLAUSES = 6, 40


class RuleError(ValueError):
    """The rule is not one this engine will run."""


def validate_rule(rule: Any) -> None:
    count = 0

    def walk(node: Any, depth: int) -> None:
        nonlocal count
        count += 1
        if depth > MAX_DEPTH or count > MAX_CLAUSES:
            raise RuleError("Rule is too large")
        if not isinstance(node, dict) or len(node) != 1:
            raise RuleError("Each clause must be an object with one operator")
        ((op, args),) = node.items()
        if op in ("and", "or"):
            if not isinstance(args, list) or not args:
                raise RuleError(f"'{op}' needs at least one clause")
            for child in args:
                walk(child, depth + 1)
            return
        if op not in _COMPARE:
            raise RuleError(f"Unsupported operator: {op}")
        if not isinstance(args, list) or len(args) != 2:
            raise RuleError(f"'{op}' needs two values")
        name, value, var_first = leaf_parts(args)
        if name not in RULE_FIELDS:
            raise RuleError(f"Rules cannot use the field: {name}")
        if op == "in":
            is_list = isinstance(value, list) and all(isinstance(v, str) for v in value)
            ok = (name == "branch" and var_first and is_list) or (
                name == "verified_skills" and not var_first and isinstance(value, str)
            )
        elif name in _NUMERIC:
            ok = var_first and isinstance(value, int | float) and not isinstance(value, bool)
        else:
            ok = name == "branch" and op in ("==", "!=") and isinstance(value, str)
        if not ok:
            raise RuleError(f"Invalid use of '{op}' with {name}")

    walk(rule, 1)


def leaf_parts(args: list[Any]) -> tuple[str, Any, bool]:
    """Return (field, constant, field_is_left_operand)."""
    for i in (0, 1):
        if isinstance(args[i], dict) and set(args[i]) == {"var"}:
            if not isinstance(args[i]["var"], str):
                break
            return args[i]["var"], args[1 - i], i == 0
    raise RuleError("Each comparison needs one field")


def evaluate(rule: dict[str, Any], facts: dict[str, Any]) -> bool:
    ((op, args),) = rule.items()
    if op == "and":
        return all(evaluate(child, facts) for child in args)
    if op == "or":
        return any(evaluate(child, facts) for child in args)
    left, right = (facts[a["var"]] if isinstance(a, dict) else a for a in args)
    return _COMPARE[op](left, right)


def failed_leaves(rule: dict[str, Any], facts: dict[str, Any]) -> list[dict[str, Any]]:
    """Smallest set of failing comparisons; for `or`, the branch closest to passing."""
    if evaluate(rule, facts):
        return []
    ((op, args),) = rule.items()
    if op == "and":
        return [leaf for child in args for leaf in failed_leaves(child, facts)]
    if op == "or":
        return min((failed_leaves(child, facts) for child in args), key=len)
    return [rule]


def describe(leaf: dict[str, Any]) -> str:
    ((op, args),) = leaf.items()
    name, value, _ = leaf_parts(args)
    if name == "verified_skills":
        return f"Verified {value}"
    if op == "in":
        return f"Branch is one of {', '.join(value)}"
    label = {"cgpa": "CGPA", "active_backlogs": "Active backlogs"}.get(
        name, name.replace("_", " ").capitalize()
    )
    return f"{label} {op} {value}"


def offer_policy_block(policy: dict[str, Any], facts: dict[str, Any]) -> str | None:
    """Reason the campus offer policy blocks this student, or None."""
    held = facts["current_offer_tier"]
    if held == "SUPER_DREAM":
        return "Already holds Super-Dream offer"
    if facts["offer_count"] >= policy["max_total_offers"]:
        return f"Already holds the maximum of {policy['max_total_offers']} offers"
    if held not in policy["allow_upgrade_from_tiers"]:
        return f"A {held.replace('_', '-').title()} offer holder cannot apply to this tier"
    needed = facts["current_ctc_lpa"] * policy["min_ctc_upgrade_multiplier"]
    if held != "NONE" and policy["drive_ctc_lpa"] < needed:
        return f"Upgrade needs at least {needed:.2f} LPA"
    return None


@dataclass(frozen=True)
class Decision:
    eligible: bool
    failed: list[dict[str, Any]] = field(default_factory=list)
    policy_block: str | None = None
    consent_block: bool = False

    @property
    def reasons(self) -> list[str]:
        out = [describe(leaf) for leaf in self.failed]
        if self.policy_block:
            out.append(f"BLOCKED_BY_OFFER_POLICY: {self.policy_block}")
        if self.consent_block:
            out.append("Parental consent not verified")
        return out


def decide(rule: dict[str, Any], policy: dict[str, Any], facts: dict[str, Any]) -> Decision:
    failed = failed_leaves(rule, facts)
    block = offer_policy_block(policy, facts)
    consent = not facts["onboarded"]
    return Decision(not failed and not block and not consent, failed, block, consent)
