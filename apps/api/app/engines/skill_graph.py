"""The five-state skill machine. Every path to VERIFIED goes through `verify_skill`."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit
from app.engines.credentials import mint
from app.engines.facts import readiness_inputs
from app.engines.predictor import deterministic
from app.models import Credential, SkillCatalog, SkillEvidence, Student, StudentSkill, User

_ORDER = {"CLAIMED": 0, "OBSERVED": 1, "EVIDENCE_LINKED": 2, "VERIFIED": 3}


async def get_or_claim(session: AsyncSession, student: Student, skill_id: UUID) -> StudentSkill:
    row = await session.scalar(
        select(StudentSkill)
        .where(StudentSkill.student_id == student.id, StudentSkill.skill_id == skill_id)
        .with_for_update()
    )
    if row is None:
        row = StudentSkill(
            tenant_id=student.tenant_id, student_id=student.id, skill_id=skill_id,
            state="CLAIMED", confidence_score=Decimal("0.1"),
        )  # fmt: skip
        session.add(row)
        await session.flush()
    return row


async def link_evidence(
    session: AsyncSession, row: StudentSkill, evidence: SkillEvidence, confidence: float
) -> None:
    """Attach evidence that has not been verified. Never downgrades a skill."""
    if row.effective_state in ("VERIFIED", "EXPIRED"):
        return
    if _ORDER[row.state] <= _ORDER["EVIDENCE_LINKED"]:
        row.state = "EVIDENCE_LINKED"
        row.primary_evidence_id = evidence.id
        row.confidence_score = max(row.confidence_score, Decimal(f"{confidence:.3f}"))
    await session.flush()


async def verify_skill(
    session: AsyncSession,
    student: Student,
    skill: SkillCatalog,
    evidence: SkillEvidence,
    actor: User,
) -> StudentSkill:
    """Move a skill to VERIFIED on the strength of `evidence`, and mint its credential."""
    if evidence.student_id != student.id or evidence.skill_id != skill.id:
        raise ValueError("Evidence belongs to another student or skill")
    row = await get_or_claim(session, student, skill.id)
    now = datetime.now(UTC)
    await session.execute(
        update(Credential)
        .where(
            Credential.student_id == student.id,
            Credential.skill_id == skill.id,
            Credential.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    credential = Credential(
        id=uuid4(), tenant_id=student.tenant_id, student_id=student.id, skill_id=skill.id,
        issued_at=now,
    )  # fmt: skip
    session.add(credential)
    row.state = "VERIFIED"
    row.primary_evidence_id = evidence.id
    row.verified_at = now
    row.expires_at = now + timedelta(days=skill.half_life_days)
    row.confidence_score = Decimal(evidence.score or 80) / 100
    row.w3c_vc_json = mint(
        credential_id=credential.id, student_id=student.id, skill=skill.name,
        evidence_type=evidence.evidence_type, evidence_id=evidence.id, issued=now,
        expires=row.expires_at,
    )  # fmt: skip
    await session.flush()
    await refresh_readiness(session, student)
    await append_audit(
        session,
        tenant_id=student.tenant_id,
        action_type="SKILL_VERIFIED",
        entity_type="student_skill",
        entity_id=row.id,
        actor_user_id=actor.id,
        actor_role=actor.role,
        payload={"skill": skill.name, "evidence_id": evidence.id, "type": evidence.evidence_type},
    )
    return row


async def refresh_readiness(session: AsyncSession, student: Student) -> None:
    (inputs,) = await readiness_inputs(session, student.id)
    student.readiness_score = Decimal(str(deterministic(inputs)["score"]))
    await session.flush()
