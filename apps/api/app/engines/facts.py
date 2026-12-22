"""Loads the plain-dict student facts that the deterministic engines work on."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Drive,
    EligibilityRuleVersion,
    JobDescription,
    MockDriveAttempt,
    SkillCatalog,
    Student,
    StudentSkill,
    User,
)

VERIFIED = StudentSkill.effective_state == "VERIFIED"


def is_onboarded(student: Student) -> bool:
    return not student.is_minor or student.parental_consent_verified


async def load_facts(session: AsyncSession, student_id: UUID | None = None) -> list[dict[str, Any]]:
    """Facts for one student or the whole tenant, in two queries. Lapsed skills are excluded."""
    students = select(Student, User.full_name).join(User, User.id == Student.user_id)
    skills = (
        select(StudentSkill.student_id, SkillCatalog.name)
        .join(SkillCatalog, SkillCatalog.id == StudentSkill.skill_id)
        .where(VERIFIED)
        .order_by(SkillCatalog.name)
    )
    if student_id:
        students = students.where(Student.id == student_id)
        skills = skills.where(StudentSkill.student_id == student_id)
    verified: dict[UUID, list[str]] = {}
    for sid, name in await session.execute(skills):
        verified.setdefault(sid, []).append(name)
    return [
        {
            "id": s.id,
            "user_id": s.user_id,
            "name": name,
            "roll_number": s.roll_number,
            "branch": s.branch,
            "gender": s.gender,
            "category": s.category,
            "graduation_year": s.graduation_year,
            "cgpa": float(s.cgpa),
            "active_backlogs": s.active_backlogs,
            "leetcode_solved": s.leetcode_solved,
            "projects_count": s.projects_count,
            "current_offer_tier": s.current_offer_tier,
            "current_ctc_lpa": float(s.current_ctc_lpa),
            "offer_count": s.offer_count,
            "onboarded": is_onboarded(s),
            "verified_skills": verified.get(s.id, []),
        }
        for s, name in await session.execute(students.order_by(Student.roll_number))
    ]


async def published_drives(session: AsyncSession) -> list[dict[str, Any]]:
    """Upcoming published drives with their active rule."""
    rows = await session.execute(
        select(Drive, EligibilityRuleVersion)
        .join(EligibilityRuleVersion, EligibilityRuleVersion.id == Drive.active_rule_version_id)
        .where(Drive.status == "PUBLISHED", Drive.drive_date >= func.current_date())
        .order_by(Drive.drive_date)
    )
    return [
        {
            "id": d.id,
            "company_name": d.company_name,
            "role_title": d.role_title,
            "offer_tier": d.offer_tier,
            "ctc_lpa": float(d.ctc_lpa),
            "drive_date": d.drive_date,
            "rule_version_id": r.id,
            "version_tag": r.version_tag,
            "rule": r.json_logic_rule,
            "policy": r.offer_policy_json,
        }
        for d, r in rows
    ]


async def readiness_inputs(
    session: AsyncSession, student_id: UUID | None = None
) -> list[dict[str, Any]]:
    """Everything the readiness engine uses. Gender and category are not included."""
    jobs = list(await session.scalars(select(JobDescription.required_skills_json)))
    fresh = (
        select(StudentSkill.student_id, StudentSkill.verified_at, StudentSkill.expires_at)
        .where(VERIFIED)
        .order_by(StudentSkill.student_id)
    )
    attempts = (
        select(MockDriveAttempt)
        .where(MockDriveAttempt.completed_at.is_not(None))
        .ext(distinct_on(MockDriveAttempt.student_id))
        .order_by(MockDriveAttempt.student_id, MockDriveAttempt.completed_at.desc())
    )
    if student_id:
        fresh = fresh.where(StudentSkill.student_id == student_id)
        attempts = attempts.where(MockDriveAttempt.student_id == student_id)
    now = datetime.now(UTC)
    remaining: dict[UUID, list[float]] = {}
    for sid, start, end in await session.execute(fresh):
        remaining.setdefault(sid, []).append((end - now) / (end - start))
    latest = {a.student_id: a for a in await session.scalars(attempts)}

    out = []
    for facts in await load_facts(session, student_id):
        attempt = latest.get(facts["id"])
        rounds = (
            [
                (attempt.aptitude_score, 30),
                (attempt.machine_test_score, 20),
                (attempt.ai_interview_score, 50),
            ]
            if attempt
            else []
        )
        done = [(got, out_of) for got, out_of in rounds if got is not None]
        shares = remaining.get(facts["id"], [])
        out.append(
            facts
            | {
                "jobs": jobs,
                "mock": sum(g for g, _ in done) / sum(o for _, o in done) if done else 0.0,
                "freshness": sum(shares) / len(shares) if shares else 0.0,
            }
        )
    return out
