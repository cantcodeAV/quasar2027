"""Builds the student profile shown to the student and to T&P officers."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines import predictor
from app.engines.ast_sandbox import SKILL_LANGUAGE
from app.engines.facts import is_onboarded, readiness_inputs
from app.models import (
    MockDriveAttempt,
    PlacementOutcome,
    SkillCatalog,
    SkillEvidence,
    Student,
    StudentSkill,
    Tenant,
    User,
)


async def outcomes(session: AsyncSession) -> tuple[list[tuple[dict, bool]], bool]:
    rows = list(await session.scalars(select(PlacementOutcome)))
    return [(r.features_json, r.placed) for r in rows], any(r.is_synthetic for r in rows)


async def skills_of(session: AsyncSession, student_id: UUID, name: str | None = None) -> list[dict]:
    query = (
        select(StudentSkill, SkillCatalog, SkillEvidence)
        .join(SkillCatalog, SkillCatalog.id == StudentSkill.skill_id)
        .outerjoin(SkillEvidence, SkillEvidence.id == StudentSkill.primary_evidence_id)
        .where(StudentSkill.student_id == student_id)
        .order_by(SkillCatalog.name)
    )
    if name:
        query = query.where(SkillCatalog.name == name)
    now = datetime.now(UTC)
    return [
        {
            "id": s.id,
            "name": c.name,
            "category": c.skill_category,
            "state": s.effective_state,
            "confidence": float(s.confidence_score),
            "verified_at": s.verified_at,
            "expires_at": s.expires_at,
            "days_to_expiry": max((s.expires_at - now).days, 0) if s.expires_at else None,
            "evidence_type": e.evidence_type if e else None,
            "evidence_score": float(e.score) if e and e.score is not None else None,
            "evidence_at": e.created_at if e else None,
            "credential": s.w3c_vc_json,
            "can_challenge": c.name in SKILL_LANGUAGE,
        }
        for s, c, e in await session.execute(query)
    ]


def mock_summary(attempt: MockDriveAttempt) -> dict:
    return {
        "id": attempt.id,
        "role_title": attempt.role_title,
        "aptitude_score": attempt.aptitude_score,
        "machine_test_score": attempt.machine_test_score,
        "ai_interview_score": attempt.ai_interview_score,
        "weak_topics": attempt.weak_topics_json,
        "completed_at": attempt.completed_at,
    }


async def build_profile(session: AsyncSession, student: Student) -> dict:
    user = await session.get(User, student.user_id)
    tenant = await session.get(Tenant, student.tenant_id)
    onboarded = is_onboarded(student)
    readiness = mock = None
    if onboarded:
        history, synthetic = await outcomes(session)
        inputs = await readiness_inputs(session, student.id)
        result = predictor.forecast(inputs, history, synthetic)
        readiness = result["students"][student.id] | {
            "synthetic_training_data": result["synthetic_training_data"]
        }
        mock = await session.scalar(
            select(MockDriveAttempt)
            .where(
                MockDriveAttempt.student_id == student.id,
                MockDriveAttempt.completed_at.is_not(None),
            )
            .order_by(MockDriveAttempt.completed_at.desc())
            .limit(1)
        )
    copied = (
        "id", "roll_number", "branch", "graduation_year", "active_backlogs", "current_offer_tier",
        "offer_count", "leetcode_solved", "projects_count", "github_username", "is_minor",
        "parental_consent_verified", "behavioral_tracking_blocked", "at_risk_flag",
    )  # fmt: skip
    return {k: getattr(student, k) for k in copied} | {
        "name": user.full_name,
        "college": tenant.name,
        "cgpa": float(student.cgpa),
        "current_ctc_lpa": float(student.current_ctc_lpa),
        "onboarded": onboarded,
        "skills": await skills_of(session, student.id),
        "readiness": readiness,
        "latest_mock": mock_summary(mock) if mock else None,
    }
