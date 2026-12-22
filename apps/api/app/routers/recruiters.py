"""Recruiter discovery. Nothing here returns a real id, link, roll number or exact CGPA.

Only consenting, onboarded students appear. A name is added when the recruiter has shortlisted
the student for their own drive, the student's consent is still active, and blind mode is off.
"""

import hashlib
import hmac
from collections import defaultdict
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit
from app.core.config import get_settings
from app.core.security import SessionDep
from app.engines.eligibility import decide
from app.engines.facts import VERIFIED, load_facts, published_drives
from app.engines.notify import notify
from app.models import (
    ConsentRecord,
    Drive,
    EligibilityAppeal,
    RecruiterFeedback,
    Shortlist,
    SkillCatalog,
    SkillEvidence,
    Student,
    StudentSkill,
    User,
)
from app.routers.deps import Recruiter
from app.schemas.api import (
    Candidate,
    FeedbackIn,
    Message,
    SearchIn,
    SearchOut,
    ShortlistIn,
    ShortlistOut,
)

router = APIRouter(prefix="/recruiters", tags=["recruiters"])
PAGE = 60


def _alias(recruiter: User, student_id: UUID) -> str:
    """Stable for one recruiter, useless to anyone else."""
    key = b"candidate:" + get_settings().jwt_secret.encode()
    digest = hmac.new(key, f"{recruiter.id}:{student_id}".encode(), hashlib.sha256).hexdigest()
    return f"C-{digest[:10].upper()}"


async def _discoverable(session: AsyncSession) -> dict[UUID, dict[str, Any]]:
    consented = set(
        await session.scalars(
            select(ConsentRecord.student_id).where(
                ConsentRecord.scope == "RECRUITER_DISCOVERY",
                ConsentRecord.granted,
                ConsentRecord.revoked_at.is_(None),
            )
        )
    )
    return {
        f["id"]: f for f in await load_facts(session) if f["onboarded"] and f["id"] in consented
    }


async def _proofs(session: AsyncSession) -> dict[UUID, list[dict[str, str]]]:
    proofs = defaultdict(list)
    for sid, skill, kind, when in await session.execute(
        select(
            StudentSkill.student_id, SkillCatalog.name, SkillEvidence.evidence_type,
            StudentSkill.verified_at,
        )
        .join(SkillCatalog, SkillCatalog.id == StudentSkill.skill_id)
        .join(SkillEvidence, SkillEvidence.id == StudentSkill.primary_evidence_id)
        .where(VERIFIED)
        .order_by(SkillCatalog.name)
    ):  # fmt: skip
        method = kind.replace("_", " ").capitalize().replace("Ast", "AST")
        proofs[sid].append({"skill": skill, "method": method, "verified_month": f"{when:%b %Y}"})
    return proofs


def _band(cgpa: float) -> str:
    return next((f"{b}+" for b in (9, 8, 7, 6) if cgpa >= b), "Below 6")


def _candidate(
    recruiter: User, facts: dict, proofs: list[dict], reasons: list[str], shortlisted: bool,
    reveal: bool,
) -> Candidate:  # fmt: skip
    alias = _alias(recruiter, facts["id"])
    return Candidate(
        candidate_id=alias,
        display_name=facts["name"] if reveal else f"Candidate {alias[2:7]}",
        revealed=reveal,
        branch=facts["branch"],
        cgpa_band=_band(facts["cgpa"]),
        skills=proofs,
        match_reasons=reasons,
        shortlisted=shortlisted,
    )


@router.post("/search")
async def search(body: SearchIn, recruiter: Recruiter, session: SessionDep) -> SearchOut:
    people = await _discoverable(session)
    proofs = await _proofs(session)
    mine = set(
        await session.scalars(
            select(Shortlist.student_id).where(Shortlist.recruiter_user_id == recruiter.id)
        )
    )
    wanted = set(body.skills)
    found = []
    for sid, facts in people.items():
        have = set(facts["verified_skills"])
        if not have or not wanted <= have or facts["cgpa"] < body.min_cgpa:
            continue
        if body.branches and facts["branch"] not in body.branches:
            continue
        by_skill = {p["skill"]: p for p in proofs[sid]}
        reasons = [
            f"{s} verified by {by_skill[s]['method']} in {by_skill[s]['verified_month']}"
            for s in body.skills
        ]
        if body.min_cgpa:
            reasons.append(f"CGPA is at least {body.min_cgpa:g}")
        if not reasons:
            reasons = [f"{len(have)} verified skill{'s' if len(have) != 1 else ''}"]
        shortlisted = sid in mine
        found.append(
            _candidate(
                recruiter, facts, proofs[sid], reasons, shortlisted,
                reveal=shortlisted and not body.blind_mode,
            )
        )  # fmt: skip
    # Ordered by evidence, then by opaque id, so position gives nothing away.
    found.sort(key=lambda c: (-len(c.skills), c.candidate_id))
    names = list(await session.scalars(select(SkillCatalog.name).order_by(SkillCatalog.name)))
    return SearchOut(total=len(found), items=found[:PAGE], available_skills=names)


async def _own_drive(session: AsyncSession, recruiter: User, drive_id: UUID) -> dict:
    for drive in await published_drives(session):
        if drive["id"] == drive_id and drive["company_name"] == recruiter.company_name:
            return drive
    raise HTTPException(404, "Drive not found")


@router.post("/shortlist", status_code=201)
async def add_to_shortlist(body: ShortlistIn, recruiter: Recruiter, session: SessionDep) -> Message:
    drive = await _own_drive(session, recruiter, body.drive_id)
    people = await _discoverable(session)
    facts = next(
        (f for f in people.values() if _alias(recruiter, f["id"]) == body.candidate_id), None
    )
    if facts is None:
        raise HTTPException(404, "Candidate not found")
    appeal_won = await session.scalar(
        select(EligibilityAppeal.id).where(
            EligibilityAppeal.student_id == facts["id"],
            EligibilityAppeal.rule_version_id == drive["rule_version_id"],
            EligibilityAppeal.status == "APPROVED",
        )
    )
    if not appeal_won and not decide(drive["rule"], drive["policy"], facts).eligible:
        raise HTTPException(409, "This candidate does not meet the drive's published rule")
    row = Shortlist(
        tenant_id=recruiter.tenant_id, recruiter_user_id=recruiter.id, student_id=facts["id"],
        drive_id=drive["id"],
    )  # fmt: skip
    session.add(row)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "Already on your shortlist for this drive") from exc
    await notify(
        session, recruiter.tenant_id, [facts["user_id"]], f"shortlist:{row.id}",
        f"{drive['company_name']} shortlisted you",
        "They can now see your name and college email. You can withdraw consent at any time.",
        "/student/privacy",
    )  # fmt: skip
    await append_audit(
        session, tenant_id=recruiter.tenant_id, action_type="CANDIDATE_SHORTLISTED",
        entity_type="shortlist", entity_id=row.id, actor_user_id=recruiter.id,
        actor_role=recruiter.role, payload={"drive_id": drive["id"], "student_id": facts["id"]},
    )  # fmt: skip
    return Message(message="Added to your shortlist")


@router.get("/shortlist")
async def shortlist(
    recruiter: Recruiter, session: SessionDep, blind_mode: bool = True
) -> list[ShortlistOut]:
    people = await _discoverable(session)
    proofs = await _proofs(session)
    rows = await session.execute(
        select(Shortlist, Drive, User.email, RecruiterFeedback.id)
        .join(Drive, Drive.id == Shortlist.drive_id)
        .join(Student, Student.id == Shortlist.student_id)
        .join(User, User.id == Student.user_id)
        .outerjoin(RecruiterFeedback, RecruiterFeedback.shortlist_id == Shortlist.id)
        .where(Shortlist.recruiter_user_id == recruiter.id)
        .order_by(Shortlist.created_at.desc())
        .limit(200)
    )
    return [
        ShortlistOut(
            id=s.id, drive=f"{d.company_name} - {d.role_title}", status=s.status,
            created_at=s.created_at, feedback_given=feedback is not None,
            email=None if blind_mode else email,
            candidate=_candidate(
                recruiter, people[s.student_id], proofs[s.student_id], [], True, not blind_mode
            ),
        )
        for s, d, email, feedback in rows
        if s.student_id in people  # consent withdrawn: the candidate disappears at once
    ]  # fmt: skip


@router.post("/feedback", status_code=201)
async def feedback(body: FeedbackIn, recruiter: Recruiter, session: SessionDep) -> Message:
    row = await session.scalar(
        select(Shortlist)
        .where(Shortlist.id == body.shortlist_id, Shortlist.recruiter_user_id == recruiter.id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Shortlist entry not found")
    session.add(
        RecruiterFeedback(
            tenant_id=recruiter.tenant_id, shortlist_id=row.id, rating=body.rating,
            gap_topics_json=body.gap_topics, comment=body.comment,
        )
    )  # fmt: skip
    try:
        await session.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "You already gave feedback on this candidate") from exc
    if body.outcome == "OFFERED" and row.status != "OFFERED":
        await _record_offer(session, row)
    row.status = body.outcome
    await append_audit(
        session, tenant_id=recruiter.tenant_id, action_type="RECRUITER_FEEDBACK",
        entity_type="shortlist", entity_id=row.id, actor_user_id=recruiter.id,
        actor_role=recruiter.role, payload={"rating": body.rating, "outcome": body.outcome},
    )  # fmt: skip
    return Message(message="Feedback saved")


async def _record_offer(session: AsyncSession, row: Shortlist) -> None:
    drive = await session.get(Drive, row.drive_id)
    student = await session.get(Student, row.student_id, with_for_update=True)
    student.offer_count += 1
    if Decimal(drive.ctc_lpa) >= student.current_ctc_lpa:
        student.current_ctc_lpa = drive.ctc_lpa
        student.current_offer_tier = drive.offer_tier
