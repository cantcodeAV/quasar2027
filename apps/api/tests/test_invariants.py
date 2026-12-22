"""Invariants the schema can enforce already. Agent, HITL and consent flows follow in 3 and 4."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.models import HitlProposal, SkillEvidence, Student, StudentSkill
from app.scripts.seed_demo import uid

A = uid("A")
RAHUL, AARAV = uid("A", "student", 1), uid("A", "student", 2)
SQL, PYTHON = uid("skill", "SQL"), uid("skill", "Python")


def rahul_sql(**values):
    return (
        update(StudentSkill)
        .where(StudentSkill.student_id == RAHUL, StudentSkill.skill_id == SQL)
        .values(**values)
    )


async def test_no_verified_skill_without_evidence(admin):
    now = datetime.now(UTC)
    with pytest.raises(IntegrityError, match="chk_verified_requires_evidence"):
        await admin.execute(
            rahul_sql(state="VERIFIED", primary_evidence_id=None, verified_at=now, expires_at=now)
        )


@pytest.mark.parametrize("other", ["student", "skill"])
async def test_evidence_of_another_student_or_skill_is_rejected(admin, other):
    query = select(SkillEvidence.id).where(SkillEvidence.tenant_id == A)
    if other == "student":
        query = query.where(SkillEvidence.student_id != RAHUL, SkillEvidence.skill_id == SQL)
    else:
        query = query.where(SkillEvidence.student_id == RAHUL, SkillEvidence.skill_id == PYTHON)
    evidence_id = await admin.scalar(query.limit(1))
    assert evidence_id
    now = datetime.now(UTC)
    with pytest.raises(IntegrityError, match="fk_student_skills_owned_evidence"):
        await admin.execute(
            rahul_sql(
                state="VERIFIED",
                primary_evidence_id=evidence_id,
                verified_at=now,
                expires_at=now + timedelta(days=540),
            )
        )


async def test_lapsed_skill_reads_as_expired_in_python_and_sql(admin):
    skill = await admin.scalar(
        select(StudentSkill).where(
            StudentSkill.student_id == RAHUL, StudentSkill.skill_id == PYTHON
        )
    )
    assert skill.effective_state == "VERIFIED"
    skill.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    await admin.flush()
    assert skill.effective_state == "EXPIRED"
    in_sql = select(StudentSkill.effective_state).where(StudentSkill.id == skill.id)
    assert await admin.scalar(in_sql) == "EXPIRED"


async def test_minor_status_follows_date_of_birth_and_cannot_be_overridden(admin):
    aarav = await admin.get(Student, AARAV)
    assert (aarav.is_minor, aarav.behavioral_tracking_blocked) == (True, True)
    assert aarav.parental_consent_verified is False

    aarav.is_minor = False
    await admin.flush()
    await admin.refresh(aarav)
    assert (aarav.is_minor, aarav.behavioral_tracking_blocked) == (True, True)

    aarav.date_of_birth = aarav.date_of_birth.replace(year=aarav.date_of_birth.year - 2)
    await admin.flush()
    await admin.refresh(aarav)
    assert (aarav.is_minor, aarav.behavioral_tracking_blocked) == (False, False)


async def test_proposal_cannot_be_approved_without_a_human(admin):
    with pytest.raises(IntegrityError, match="decision_has_human"):
        await admin.execute(
            update(HitlProposal)
            .where(HitlProposal.id == uid("hitl", "docker"))
            .values(status="APPROVED")
        )
