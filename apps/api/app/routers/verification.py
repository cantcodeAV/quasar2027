import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit
from app.core.config import get_settings
from app.core.database import get_sessionmaker
from app.core.security import CurrentUser, SessionDep
from app.engines import ast_sandbox as ast_engine
from app.engines.credentials import signature_is_valid
from app.engines.hitl import store_proposals
from app.engines.notify import notify
from app.engines.profile import skills_of
from app.engines.sandbox import SandboxUnavailable, compare, run_code
from app.engines.skill_graph import get_or_claim, link_evidence, verify_skill
from app.models import (
    ConsentRecord,
    SkillCatalog,
    SkillEvidence,
    Student,
    User,
    VerificationChallenge,
)
from app.routers.deps import Mentor, OnboardedMe, StudentUser, skill_named
from app.schemas.api import (
    ArtifactIn,
    ChallengeOut,
    ChallengeStart,
    CodeIn,
    CosignIn,
    CosignItem,
    CredentialCheck,
    CredentialIn,
    DefendIn,
    Message,
    SkillOption,
    SubmitIn,
    TestResult,
)

router = APIRouter(tags=["verification"])
ACTIVE = ("IN_PROGRESS", "DEFENDING")
AWAITING = "AWAITING_COSIGN"


async def _run(language: str, code: str, entry: str, inputs: list, trusted: bool = False) -> list:
    try:
        return await run_code(language, code, entry, inputs, trusted=trusted)
    except SandboxUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


def _is_builtin(challenge: VerificationChallenge, code: str) -> bool:
    """Built-in text is the only code that may run without the Docker sandbox."""
    known = (challenge.spec_json.get("reference"), challenge.starter_code)
    if challenge.spec_json.get("reference") is None:
        return False
    return code.split() in [k.split() for k in known if k]


async def _tracking_allowed(session: AsyncSession, me: Student) -> bool:
    if me.behavioral_tracking_blocked:
        return False
    return bool(
        await session.scalar(
            select(ConsentRecord.id).where(
                ConsentRecord.student_id == me.id,
                ConsentRecord.scope == "MOCK_ANALYTICS",
                ConsentRecord.granted,
                ConsentRecord.revoked_at.is_(None),
            )
        )
    )


async def _out(
    session: AsyncSession, me: Student, c: VerificationChallenge, **extra
) -> ChallengeOut:
    skill = await session.get(SkillCatalog, c.skill_id)
    sample = c.spec_json["sample_inputs"][0]
    return ChallengeOut(
        id=c.id, skill=skill.name, language=c.language, status=c.status,
        is_delta_check=c.is_delta_check, task=c.task, code=c.code,
        sample_input=sample.strip() if isinstance(sample, str) else repr(sample)[1:-1],
        sample_expected=repr(c.spec_json["sample_expected"][0]),
        submissions_left=ast_engine.MAX_SUBMISSIONS - c.submissions,
        deadline_at=c.deadline_at, server_now=datetime.now(UTC),
        tracking_allowed=await _tracking_allowed(session, me),
        sandbox_mode=get_settings().sandbox_mode,
        defense=c.defense_json if c.status == "DEFENDING" else None, **extra,
    )  # fmt: skip


def _expire(c: VerificationChallenge) -> bool:
    """Close a challenge whose server-side time is up. Returns True if it is closed."""
    now = datetime.now(UTC)
    if c.status == "IN_PROGRESS" and now > c.deadline_at:
        c.status = "EXPIRED"
    elif c.status == "DEFENDING":
        end = datetime.fromisoformat(c.defense_json["deadline_at"])
        if now > end + timedelta(seconds=ast_engine.DEFENSE_GRACE):
            c.status = "FAILED"
    return c.status not in ACTIVE


async def _mine(session: AsyncSession, me: Student, challenge_id: UUID) -> VerificationChallenge:
    challenge = await session.scalar(
        select(VerificationChallenge)
        .where(VerificationChallenge.id == challenge_id, VerificationChallenge.student_id == me.id)
        .with_for_update()
    )
    if challenge is None:
        raise HTTPException(404, "Challenge not found")
    return challenge


@router.get("/skills")
async def skill_options(_: CurrentUser, session: SessionDep) -> list[SkillOption]:
    """`language` is null for skills that need a mentor instead of a code challenge."""
    return [
        SkillOption(
            name=s.name, category=s.skill_category, language=ast_engine.SKILL_LANGUAGE.get(s.name)
        )
        for s in await session.scalars(select(SkillCatalog).order_by(SkillCatalog.name))
    ]


@router.post("/verify/ast/start")
async def start(body: ChallengeStart, me: OnboardedMe, session: SessionDep) -> ChallengeOut:
    skill = await skill_named(session, body.skill)
    language = ast_engine.SKILL_LANGUAGE.get(skill.name)
    if language is None:
        raise HTTPException(422, f"{skill.name} is verified through faculty co-sign")
    row = await get_or_claim(session, me, skill.id)  # also locks, so double clicks are safe
    if row.effective_state == "VERIFIED":
        raise HTTPException(409, f"{skill.name} is already verified")

    current = await session.scalar(
        select(VerificationChallenge).where(
            VerificationChallenge.student_id == me.id,
            VerificationChallenge.skill_id == skill.id,
            VerificationChallenge.status.in_(ACTIVE),
        )
    )
    if current and not _expire(current):
        return await _out(session, me, current)
    await session.flush()

    seed = secrets.randbits(32)
    if body.source_code:
        if language == "sql":
            raise HTTPException(422, "SQL uses the built-in query challenge")
        if not body.samples:
            raise HTTPException(422, "Give at least two example calls for your function")
        try:
            found = ast_engine.extract_function(body.source_code, language)
        except ast_engine.ExtractionError as exc:
            raise HTTPException(422, str(exc)) from exc
        if any(not s for s in body.samples):
            raise HTTPException(422, "Each example call needs at least one argument")
        baseline = await _run(language, found.source, found.name, body.samples[:2])
        errors = [r["error"] for r in baseline if "error" in r]
        if errors:
            raise HTTPException(422, f"Your function failed on an example call: {errors[0]}")
        challenge = ast_engine.upload_challenge(
            found, language, body.samples, [r["value"] for r in baseline], seed
        )
    elif language == "javascript":
        raise HTTPException(422, "Paste a JavaScript function of your own to start")
    else:
        challenge = ast_engine.builtin_challenge(skill.name, seed)

    is_delta = row.effective_state == "EXPIRED"
    minutes = ast_engine.DELTA_MINUTES if is_delta else ast_engine.CHALLENGE_MINUTES
    now = datetime.now(UTC)
    commits = [{"timestamp": c.timestamp.isoformat()} for c in body.commits or []]
    created = VerificationChallenge(
        tenant_id=me.tenant_id, student_id=me.id, skill_id=skill.id, is_delta_check=is_delta,
        language=language, task=challenge.task, starter_code=challenge.starter,
        code=challenge.starter, started_at=now, deadline_at=now + timedelta(minutes=minutes),
        spec_json=challenge.spec()
        | {
            "seed": seed,
            "coherence": ast_engine.commit_coherence(commits) if body.commits else None,
        },
    )  # fmt: skip
    session.add(created)
    await session.flush()
    return await _out(session, me, created)


@router.put("/verify/ast/{challenge_id}/code")
async def autosave(
    challenge_id: UUID, body: CodeIn, me: OnboardedMe, session: SessionDep
) -> Message:
    challenge = await _mine(session, me, challenge_id)
    if challenge.status != "IN_PROGRESS" or datetime.now(UTC) > challenge.deadline_at:
        return Message(message="Not saved: this step is closed")
    challenge.code = body.code
    return Message(message="Saved")


@router.post("/verify/ast/run")
async def run_sample(body: SubmitIn, me: OnboardedMe, session: SessionDep) -> ChallengeOut:
    """Try the code on the visible example. Does not use up a submission."""
    challenge = await _mine(session, me, body.challenge_id)
    if _expire(challenge):
        return await _out(session, me, challenge, message="Time is up for this challenge.")
    if challenge.status != "IN_PROGRESS":
        raise HTTPException(409, "The code has already been accepted")
    challenge.code = body.code
    spec = challenge.spec_json
    (result,) = await _run(
        challenge.language, body.code, spec["entry"], spec["sample_inputs"],
        _is_builtin(challenge, body.code),
    )  # fmt: skip
    (passed,) = compare([result], spec["sample_expected"])
    detail = result.get("error") or f"Returned {result.get('value')!r}"[:1000]
    return await _out(
        session, me, challenge, tests=[TestResult(name="Example", passed=passed, detail=detail)]
    )


@router.post("/verify/ast/submit")
async def submit(
    body: SubmitIn, me: OnboardedMe, user: StudentUser, session: SessionDep
) -> ChallengeOut:
    challenge = await _mine(session, me, body.challenge_id)
    if _expire(challenge):
        return await _out(session, me, challenge, message="Time is up for this challenge.")
    if challenge.status != "IN_PROGRESS":
        raise HTTPException(409, "The code has already been accepted")
    spec = challenge.spec_json
    results = await _run(
        challenge.language, body.code, spec["entry"], spec["hidden_inputs"],
        _is_builtin(challenge, body.code),
    )  # fmt: skip
    passes = compare(results, spec["hidden_expected"])
    challenge.code = body.code
    challenge.submissions += 1
    challenge.tests_passed = sum(passes)
    # Hidden inputs stay hidden: students see pass or fail and any error, not the data.
    tests = [
        TestResult(name=f"Hidden test {i}", passed=ok, detail=None if ok else r.get("error"))
        for i, (ok, r) in enumerate(zip(passes, results, strict=True), 1)
    ]

    if (
        body.telemetry
        and ast_engine.paste_burst(body.telemetry.typed, body.telemetry.pasted)
        and await _tracking_allowed(session, me)
    ):
        await store_proposals(session, user, [_review_flag(challenge, body)])

    message = None
    if all(passes):
        question = ast_engine.defense_question(challenge.starter_code, body.code, spec["seed"])
        deadline = datetime.now(UTC) + timedelta(seconds=ast_engine.DEFENSE_SECONDS)
        challenge.defense_json = question | {"deadline_at": deadline.isoformat()}
        challenge.status = "DEFENDING"
    elif challenge.submissions >= ast_engine.MAX_SUBMISSIONS:
        challenge.status = "FAILED"
        message = "No submissions left. You can start a new challenge."
    else:
        message = f"{sum(passes)} of {len(passes)} hidden tests passed. Adjust and submit again."
    await session.flush()
    return await _out(session, me, challenge, tests=tests, message=message)


def _review_flag(challenge: VerificationChallenge, body: SubmitIn) -> dict:
    return {
        "agent_name": "AST_REVIEW_FLAG",
        "proposal_type": "REVIEW_SUBMISSION",
        "title": f"Review pasted submission {str(challenge.id)[:8]}",
        "rationale": "Most of this submission was pasted at once. The result was not affected; "
        "a mentor may want to talk it through with the student.",
        "payload_json": {
            "challenge_id": str(challenge.id),
            "student_id": str(challenge.student_id),
            "typed": body.telemetry.typed,
            "pasted": body.telemetry.pasted,
        },
    }


@router.post("/verify/ast/defend")
async def defend(
    body: DefendIn, me: OnboardedMe, user: StudentUser, session: SessionDep
) -> ChallengeOut:
    challenge = await _mine(session, me, body.challenge_id)
    if _expire(challenge):
        return await _out(
            session, me, challenge, message="The time to answer ran out. Start a new challenge."
        )
    if challenge.status != "DEFENDING":
        raise HTTPException(409, "Submit passing code first")
    if not ast_engine.defense_is_complete(challenge.defense_json, body.answer):
        return await _out(
            session, me, challenge,
            message="Say a little more, in at least 12 words, and refer to something on the line.",
        )  # fmt: skip
    total = len(challenge.spec_json["hidden_inputs"])
    evidence = SkillEvidence(
        tenant_id=me.tenant_id, student_id=me.id, skill_id=challenge.skill_id,
        evidence_type="DELTA_CHECK" if challenge.is_delta_check else "AST_MUTATION",
        artifact_uri=f"veriplace://challenge/{challenge.id}",
        score=Decimal(ast_engine.score(challenge.tests_passed, total, True)),
        metadata_json={
            "tests_passed": challenge.tests_passed, "tests_total": total,
            "question": challenge.defense_json["question"], "answer": body.answer,
            "coherence": challenge.spec_json.get("coherence"),
        },
    )  # fmt: skip
    session.add(evidence)
    await session.flush()
    skill = await session.get(SkillCatalog, challenge.skill_id)
    await verify_skill(session, me, skill, evidence, user)
    challenge.status = "PASSED"
    await session.flush()
    (result,) = await skills_of(session, me.id, skill.name)
    return await _out(
        session, me, challenge, skill_result=result, message=f"{skill.name} is now verified."
    )


@router.post("/verify/artifact", status_code=201)
async def submit_artifact(
    body: ArtifactIn, me: OnboardedMe, user: StudentUser, session: SessionDep
) -> Message:
    """Evidence for skills that code challenges cannot cover. A mentor must co-sign it."""
    skill = await skill_named(session, body.skill)
    row = await get_or_claim(session, me, skill.id)
    if row.effective_state == "VERIFIED":
        raise HTTPException(409, f"{skill.name} is already verified")
    waiting = await session.scalar(
        select(SkillEvidence.id).where(
            SkillEvidence.student_id == me.id,
            SkillEvidence.skill_id == skill.id,
            SkillEvidence.metadata_json["status"].astext == AWAITING,
        )
    )
    if waiting:
        raise HTTPException(409, f"Your {skill.name} work is already waiting for a mentor")
    evidence = SkillEvidence(
        tenant_id=me.tenant_id, student_id=me.id, skill_id=skill.id, evidence_type=body.kind,
        artifact_uri=str(body.uri), metadata_json={"status": AWAITING, "note": body.note},
    )  # fmt: skip
    session.add(evidence)
    await session.flush()
    await link_evidence(session, row, evidence, 0.4)
    await append_audit(
        session, tenant_id=me.tenant_id, action_type="ARTIFACT_SUBMITTED",
        entity_type="skill_evidence", entity_id=evidence.id, actor_user_id=user.id,
        actor_role=user.role, payload={"skill": skill.name},
    )  # fmt: skip
    return Message(message="Sent to your mentor for co-sign")


@router.get("/faculty/cosign-queue")
async def cosign_queue(_: Mentor, session: SessionDep) -> list[CosignItem]:
    rows = await session.execute(
        select(SkillEvidence, SkillCatalog.name, Student.branch, User.full_name)
        .join(SkillCatalog, SkillCatalog.id == SkillEvidence.skill_id)
        .join(Student, Student.id == SkillEvidence.student_id)
        .join(User, User.id == Student.user_id)
        .where(SkillEvidence.metadata_json["status"].astext == AWAITING)
        .order_by(SkillEvidence.created_at)
        .limit(100)
    )
    return [
        CosignItem(
            evidence_id=e.id, student_name=name, branch=branch, skill=skill, kind=e.evidence_type,
            uri=e.artifact_uri, note=e.metadata_json["note"], created_at=e.created_at,
        )
        for e, skill, branch, name in rows
    ]  # fmt: skip


@router.post("/verify/faculty-cosign")
async def faculty_cosign(body: CosignIn, mentor: Mentor, session: SessionDep) -> Message:
    evidence = await session.scalar(
        select(SkillEvidence).where(SkillEvidence.id == body.evidence_id).with_for_update()
    )
    if evidence is None or evidence.metadata_json.get("status") is None:
        raise HTTPException(404, "Submission not found")
    if evidence.metadata_json["status"] != AWAITING:
        raise HTTPException(409, "This submission has already been decided")
    outcome = "COSIGNED" if body.approve else "RETURNED"
    evidence.metadata_json = evidence.metadata_json | {"status": outcome, "mentor_note": body.note}
    evidence.verified_by_user_id = mentor.id
    skill = await session.get(SkillCatalog, evidence.skill_id)
    if body.approve:
        evidence.score = Decimal(80)
        await session.flush()
        student = await session.get(Student, evidence.student_id)
        await verify_skill(session, student, skill, evidence, mentor)
    await append_audit(
        session, tenant_id=mentor.tenant_id, action_type=f"ARTIFACT_{outcome}",
        entity_type="skill_evidence", entity_id=evidence.id, actor_user_id=mentor.id,
        actor_role=mentor.role, payload={"skill": skill.name, "note": body.note},
    )  # fmt: skip
    student_user = await session.scalar(
        select(Student.user_id).where(Student.id == evidence.student_id)
    )
    await notify(
        session, mentor.tenant_id, [student_user], f"cosign:{evidence.id}",
        f"{skill.name} is verified" if body.approve else f"Your {skill.name} work was returned",
        body.note, "/student/skills",
    )  # fmt: skip
    return Message(message=f"{skill.name} verified" if body.approve else "Returned to the student")


@router.post("/credentials/verify")
async def verify_credential(body: CredentialIn) -> CredentialCheck:
    """Public: anyone holding a credential can check it without an account."""
    signed = signature_is_valid(body.credential)
    active = expired = False
    if signed:
        ends = datetime.fromisoformat(body.credential["validUntil"].replace("Z", "+00:00"))
        expired = ends <= datetime.now(UTC)
        credential_id = UUID(body.credential["id"].removeprefix("urn:uuid:"))
        async with get_sessionmaker().begin() as session:
            active = bool(
                await session.scalar(
                    text("SELECT credential_is_active(:id)"), {"id": credential_id}
                )
            )
    return CredentialCheck(
        valid=signed and active and not expired, signature_valid=signed, active=active,
        expired=expired,
    )  # fmt: skip
