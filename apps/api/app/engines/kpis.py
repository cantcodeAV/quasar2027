"""The six PS03 KPIs, computed from stored rows. A KPI with no data is None, never zero."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.facts import VERIFIED
from app.models import (
    CohortSkillSnapshot,
    Drive,
    EligibilityRuleVersion,
    RecruiterFeedback,
    Shortlist,
    SkillCatalog,
    Student,
    StudentSkill,
)


async def workshop_trends(session: AsyncSession) -> list[dict[str, Any]]:
    rows = await session.execute(
        select(SkillCatalog.name, CohortSkillSnapshot)
        .join(SkillCatalog, SkillCatalog.id == CohortSkillSnapshot.skill_id)
        .order_by(CohortSkillSnapshot.captured_at)
    )
    by_skill: dict[str, list[float]] = {}
    for name, snap in rows:
        by_skill.setdefault(name, []).append(100 * snap.weak_count / snap.total_count)
    return [
        {"skill": n, "weak_before": v[0], "weak_after": v[-1]}
        for n, v in by_skill.items()
        if len(v) > 1
    ]


async def six_kpis(session: AsyncSession) -> list[dict[str, Any]]:
    async def one(query) -> Any:
        return await session.scalar(query)

    students = await one(select(func.count()).select_from(Student))
    placed = await one(select(func.count()).select_from(Student).where(Student.offer_count > 0))
    covered = await one(select(func.count(func.distinct(StudentSkill.student_id))).where(VERIFIED))
    shortlisted = await one(select(func.count()).select_from(Shortlist))
    offered = await one(
        select(func.count()).select_from(Shortlist).where(Shortlist.status == "OFFERED")
    )
    feedback = await one(select(func.count()).select_from(RecruiterFeedback))
    wait = await one(
        select(func.avg(Shortlist.created_at - EligibilityRuleVersion.published_at))
        .join(Drive, Drive.id == Shortlist.drive_id)
        .join(EligibilityRuleVersion, EligibilityRuleVersion.id == Drive.active_rule_version_id)
        .where(Shortlist.created_at >= EligibilityRuleVersion.published_at)
    )
    trends = await workshop_trends(session)
    closure = [
        100 * (t["weak_before"] - t["weak_after"]) / t["weak_before"]
        for t in trends
        if t["weak_before"]
    ]

    def percent(part: int, whole: int) -> float | None:
        return round(100 * part / whole, 1) if whole else None

    def kpi(key: str, label: str, value: float | None, unit: str, meaning: str) -> dict[str, Any]:
        return {"key": key, "label": label, "value": value, "unit": unit, "meaning": meaning}

    return [
        kpi("placement_rate", "Placement Rate", percent(placed, students), "%",
            "Students holding at least one offer"),
        kpi("verified_coverage", "Verified Skill Coverage", percent(covered, students), "%",
            "Students with at least one current verified skill"),
        kpi("gap_closure", "Skill-Gap Closure Rate",
            round(sum(closure) / len(closure), 1) if closure else None, "%",
            "Fall in the weak share between workshop snapshots"),
        kpi("shortlist_to_offer", "Shortlist-to-Offer Ratio", percent(offered, shortlisted), "%",
            "Shortlisted candidates who received an offer"),
        kpi("time_to_shortlist", "Time-to-Shortlist",
            round(wait.total_seconds() / 86400, 1) if wait is not None else None, "days",
            "Average days from publishing a rule to a shortlist"),
        kpi("recruiter_engagement", "Recruiter Engagement Score", percent(feedback, shortlisted),
            "%", "Shortlisted candidates with recruiter feedback"),
    ]  # fmt: skip
