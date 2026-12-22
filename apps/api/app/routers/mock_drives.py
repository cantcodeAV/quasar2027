import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.core.security import CurrentUser, SessionDep
from app.engines import mock_drive as engine
from app.engines.profile import mock_summary
from app.engines.sandbox import SandboxUnavailable
from app.engines.skill_graph import get_or_claim, link_evidence, refresh_readiness
from app.models import CompanyPlaybook, MockDriveAttempt, Question, SkillCatalog, SkillEvidence
from app.routers.deps import OnboardedMe
from app.schemas.api import (
    MockOut,
    MockResult,
    MockStart,
    MockSubmit,
    MockSummary,
    PlaybookOut,
    QuestionOut,
)

router = APIRouter(tags=["mock drives"])
GRACE = timedelta(seconds=30)
LINK_AT, LINK_MIN_QUESTIONS = 0.8, 5  # aptitude share in a topic that counts as evidence


@router.get("/playbooks")
async def playbooks(_: CurrentUser, session: SessionDep) -> list[PlaybookOut]:
    return list(await session.scalars(select(CompanyPlaybook).order_by(CompanyPlaybook.ctc_lpa)))


async def _questions(session: SessionDep, attempt: MockDriveAttempt) -> dict[str, list[Question]]:
    ids = {k: [UUID(i) for i in v] for k, v in attempt.questions_json.items()}
    wanted = [i for v in ids.values() for i in v]
    found = {
        q.id: q for q in await session.scalars(select(Question).where(Question.id.in_(wanted)))
    }
    return {k: [found[i] for i in v] for k, v in ids.items()}


def _public(q: Question) -> QuestionOut:
    return QuestionOut(
        id=q.id, topic=q.topic, prompt=q.prompt, options=q.options_json,
        starter=q.answer_json.get("starter"),
    )  # fmt: skip


@router.post("/mock-drives/start")
async def start(body: MockStart, me: OnboardedMe, session: SessionDep) -> MockOut:
    book = await session.get(CompanyPlaybook, body.playbook_id)
    if book is None:
        raise HTTPException(404, "Playbook not found")
    now = datetime.now(UTC)
    attempt = await session.scalar(
        select(MockDriveAttempt)
        .where(
            MockDriveAttempt.student_id == me.id,
            MockDriveAttempt.playbook_id == book.id,
            MockDriveAttempt.completed_at.is_(None),
            MockDriveAttempt.deadline_at > now,
        )
        .limit(1)
    )
    if attempt is None:
        bank = list(await session.scalars(select(Question).order_by(Question.id)))
        try:
            drawn = engine.draw(bank, secrets.randbits(32), book.recurring_topics_json)
        except ValueError as exc:
            raise HTTPException(409, "The question bank is too small for a mock drive") from exc
        attempt = MockDriveAttempt(
            tenant_id=me.tenant_id, student_id=me.id, playbook_id=book.id,
            role_title=book.role_title, started_at=now,
            deadline_at=now + timedelta(minutes=engine.DURATION_MINUTES),
            questions_json={k: [str(q.id) for q in v] for k, v in drawn.items()},
        )  # fmt: skip
        session.add(attempt)
        await session.flush()
    questions = await _questions(session, attempt)
    return MockOut(
        id=attempt.id, company_name=book.company_name, role_title=book.role_title,
        deadline_at=attempt.deadline_at, server_now=now,
        **{k: [_public(q) for q in v] for k, v in questions.items()},
    )  # fmt: skip


@router.get("/mock-drives")
async def history(me: OnboardedMe, session: SessionDep) -> list[MockSummary]:
    rows = await session.scalars(
        select(MockDriveAttempt)
        .where(MockDriveAttempt.student_id == me.id, MockDriveAttempt.completed_at.is_not(None))
        .order_by(MockDriveAttempt.completed_at.desc())
        .limit(20)
    )
    return [mock_summary(a) for a in rows]


@router.post("/mock-drives/{attempt_id}/submit")
async def submit(
    attempt_id: UUID, body: MockSubmit, me: OnboardedMe, session: SessionDep
) -> MockResult:
    attempt = await session.scalar(
        select(MockDriveAttempt)
        .where(MockDriveAttempt.id == attempt_id, MockDriveAttempt.student_id == me.id)
        .with_for_update()
    )
    if attempt is None:
        raise HTTPException(404, "Mock drive not found")
    if attempt.completed_at:
        raise HTTPException(409, "This mock drive was already submitted")
    now = datetime.now(UTC)
    if now > attempt.deadline_at + GRACE:
        raise HTTPException(409, "Time is up for this mock drive. Start a new one")

    questions = await _questions(session, attempt)
    attempt.aptitude_score, topics = engine.grade_aptitude(questions["aptitude"], body.aptitude)
    attempt.ai_interview_score, interview = engine.grade_interview(
        questions["interview"], body.interview
    )
    message, coding = None, []
    try:
        attempt.machine_test_score, coding = await engine.grade_coding(
            questions["coding"], body.coding
        )
    except SandboxUnavailable as exc:
        message = f"The machine test was not graded. {exc}"
    weak = engine.weak_topics(topics, coding, interview)
    attempt.weak_topics_json = weak
    attempt.generated_learning_path_json = engine.paths(weak)
    attempt.result_json = {"topics": topics, "coding": coding, "interview": interview}
    attempt.completed_at = now
    await session.flush()

    for t in topics:
        share = t["correct"] / t["total"]
        if share < LINK_AT or t["total"] < LINK_MIN_QUESTIONS:
            continue
        skill = await session.scalar(select(SkillCatalog).where(SkillCatalog.name == t["topic"]))
        if skill:
            row = await get_or_claim(session, me, skill.id)
            evidence = SkillEvidence(
                tenant_id=me.tenant_id, student_id=me.id, skill_id=skill.id,
                evidence_type="MOCK_DRIVE", artifact_uri=f"veriplace://mock-drive/{attempt.id}",
                score=Decimal(round(100 * share)),
            )  # fmt: skip
            session.add(evidence)
            await session.flush()
            await link_evidence(session, row, evidence, 0.5 * share)
    await refresh_readiness(session, me)
    return MockResult(
        **mock_summary(attempt), topics=topics, coding=coding, interview=interview,
        learning_path=attempt.generated_learning_path_json, message=message,
    )  # fmt: skip
