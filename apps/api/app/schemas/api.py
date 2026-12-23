"""Request and response models. The web client's types are generated from these."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Code = Annotated[str, StringConstraints(max_length=20_000)]
Tier = Literal["STANDARD", "DREAM", "SUPER_DREAM"]
HeldTier = Literal["NONE", "STANDARD", "DREAM", "SUPER_DREAM"]
Fairness4 = Literal["PASS", "FAIL", "INSUFFICIENT_DATA", "NO_ONE_QUALIFIES"]


class Row(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(BaseModel):
    message: str


# --- eligibility and drives --------------------------------------------------------------------


class OfferPolicyIn(BaseModel):
    max_total_offers: int = Field(2, ge=1, le=10)
    allow_upgrade_from_tiers: list[HeldTier] = ["NONE"]
    min_ctc_upgrade_multiplier: float = Field(1.5, ge=1, le=10)


class RuleIn(BaseModel):
    drive_id: UUID
    json_logic_rule: dict[str, Any]
    offer_policy: OfferPolicyIn


class PublishIn(RuleIn):
    reason: Note | None = None


class GroupRate(BaseModel):
    group: str
    total: int
    qualified: int
    rate: float
    counted: bool


class AxisFairness(BaseModel):
    status: Fairness4
    ratio: float | None
    groups: list[GroupRate]


class FairnessOut(BaseModel):
    status: Fairness4
    min_impact_ratio: float | None
    axes: dict[str, AxisFairness]


class BranchSplit(BaseModel):
    branch: str
    qualified: int
    excluded: int


class ReasonCount(BaseModel):
    reason: str
    count: int


class ExcludedStudent(BaseModel):
    student_id: UUID
    name: str
    branch: str
    reasons: list[str]


class SimulationOut(BaseModel):
    total: int
    qualified_count: int
    excluded_count: int
    blocked_by_offer_policy: int
    branch_split: list[BranchSplit]
    exclusion_reasons: list[ReasonCount]
    excluded_sample: list[ExcludedStudent]
    fairness: FairnessOut
    four_fifths_ratio: float | None
    four_fifths_pass: bool


class RuleVersionOut(Row):
    id: UUID
    version_tag: str
    json_logic_rule: dict[str, Any]
    offer_policy_json: dict[str, Any]
    simulated_qualified_count: int | None
    simulated_excluded_count: int | None
    four_fifths_ratio: float | None
    four_fifths_pass: bool | None
    publish_reason: str | None
    published_at: datetime | None


class PublishOut(BaseModel):
    version: RuleVersionOut
    simulation: SimulationOut
    audit_hash: str
    notified: int


class DriveIn(BaseModel):
    company_name: ShortText
    role_title: ShortText
    offer_tier: Tier
    ctc_lpa: float = Field(gt=0, le=500)
    slot_start: datetime
    slot_end: datetime


class DriveOut(Row):
    id: UUID
    company_name: str
    role_title: str
    offer_tier: Tier
    ctc_lpa: float
    drive_date: date
    slot_start: datetime | None
    slot_end: datetime | None
    status: Literal["DRAFT", "SIMULATED", "PUBLISHED", "COMPLETED"]


class DriveDetail(DriveOut):
    active_rule: RuleVersionOut | None
    draft_rule: RuleVersionOut | None
    history: list[RuleVersionOut]


# --- students ----------------------------------------------------------------------------------


class SkillOut(BaseModel):
    id: UUID
    name: str
    category: str
    state: Literal["CLAIMED", "OBSERVED", "EVIDENCE_LINKED", "VERIFIED", "EXPIRED"]
    confidence: float
    verified_at: datetime | None
    expires_at: datetime | None
    days_to_expiry: int | None
    evidence_type: str | None
    evidence_score: float | None
    evidence_at: datetime | None
    credential: dict[str, Any] | None
    can_challenge: bool


class Factor(BaseModel):
    factor: str
    label: str
    value: float
    contribution: float
    max: int


class Readiness(BaseModel):
    engine: Literal["DETERMINISTIC", "LIGHTGBM"]
    unit: str
    base: float
    score: float
    factors: list[Factor]
    synthetic_training_data: bool = False


class MockSummary(BaseModel):
    id: UUID
    role_title: str
    aptitude_score: int | None
    machine_test_score: int | None
    ai_interview_score: int | None
    weak_topics: list[str]
    completed_at: datetime | None


class ProfileOut(BaseModel):
    id: UUID
    name: str
    roll_number: str
    college: str
    branch: str
    graduation_year: int
    cgpa: float
    active_backlogs: int
    current_offer_tier: str
    current_ctc_lpa: float
    offer_count: int
    leetcode_solved: int
    projects_count: int
    github_username: str | None
    is_minor: bool
    parental_consent_verified: bool
    behavioral_tracking_blocked: bool
    onboarded: bool
    at_risk_flag: bool
    skills: list[SkillOut]
    readiness: Readiness | None
    latest_mock: MockSummary | None


class PathStep(BaseModel):
    step: str
    detail: str


class RecourseStep(BaseModel):
    rule: str
    field: str
    actionable: bool
    action: str
    skill: str | None
    link: str | None
    learning_path: list[PathStep]


class DriveEligibility(BaseModel):
    drive_id: UUID
    company_name: str
    role_title: str
    offer_tier: Tier
    ctc_lpa: float
    drive_date: date
    version_tag: str
    eligible: bool
    via_appeal: bool
    achievable: bool
    steps: list[RecourseStep]
    appeal_status: str | None


class SkillUnlock(BaseModel):
    skill: str
    unlocks: int
    needed_by: int
    drives: list[str]
    link: str


class RecourseOut(BaseModel):
    drives: list[DriveEligibility]
    skill_unlocks: list[SkillUnlock]


class AppealIn(BaseModel):
    drive_id: UUID
    note: Note


class AppealOut(BaseModel):
    id: UUID
    drive_id: UUID
    company_name: str
    role_title: str
    student_id: UUID
    student_name: str
    version_tag: str
    status: Literal["OPEN", "APPROVED", "REJECTED"]
    student_note: str | None
    reasons: list[str]
    resolved_at: datetime | None


class NotificationOut(Row):
    id: UUID
    title: str
    body: str
    link: str
    created_at: datetime
    read_at: datetime | None


# --- verification ------------------------------------------------------------------------------


class Commit(BaseModel):
    timestamp: datetime


class ChallengeStart(BaseModel):
    skill: ShortText
    source_code: Code | None = None
    samples: list[list[Any]] | None = Field(None, min_length=2, max_length=5)
    commits: list[Commit] | None = Field(None, max_length=500)


class CodeIn(BaseModel):
    code: Code


class Telemetry(BaseModel):
    typed: int = Field(ge=0)
    pasted: int = Field(ge=0)


class SubmitIn(CodeIn):
    challenge_id: UUID
    telemetry: Telemetry | None = None


class DefendIn(BaseModel):
    challenge_id: UUID
    answer: Annotated[str, StringConstraints(max_length=2000)]


class TestResult(BaseModel):
    name: str
    passed: bool
    detail: str | None = None


class DefenseOut(BaseModel):
    line: int
    text: str
    question: str
    deadline_at: datetime


class ChallengeOut(BaseModel):
    id: UUID
    skill: str
    language: Literal["sql", "python", "javascript"]
    status: Literal["IN_PROGRESS", "DEFENDING", "PASSED", "FAILED", "EXPIRED"]
    is_delta_check: bool
    task: str
    code: str
    sample_input: str
    sample_expected: str
    submissions_left: int
    deadline_at: datetime
    server_now: datetime
    tracking_allowed: bool
    sandbox_mode: Literal["docker", "local_isolated"]
    tests: list[TestResult] = []
    defense: DefenseOut | None = None
    message: str | None = None
    skill_result: SkillOut | None = None


class SkillOption(BaseModel):
    name: str
    category: str
    language: Literal["sql", "python", "javascript"] | None


class ArtifactIn(BaseModel):
    skill: ShortText
    uri: HttpUrl
    note: Note
    kind: Literal["FACULTY_COSIGN", "CODE_DIFF_WALKTHROUGH"] = "FACULTY_COSIGN"


class CosignIn(BaseModel):
    evidence_id: UUID
    approve: bool
    note: Note


class CosignItem(BaseModel):
    evidence_id: UUID
    student_name: str
    branch: str
    skill: str
    kind: str
    uri: str
    note: str
    created_at: datetime


class CredentialIn(BaseModel):
    credential: dict[str, Any]


class CredentialCheck(BaseModel):
    valid: bool
    signature_valid: bool
    active: bool
    expired: bool


# --- mock drives and playbooks -----------------------------------------------------------------


class PlaybookOut(Row):
    id: UUID
    company_name: str
    role_title: str
    offer_tier: Tier
    ctc_lpa: float
    rounds_json: list[dict[str, Any]]
    recurring_topics_json: list[str]
    hired_alumni_skill_baseline_json: dict[str, Any]


class MockStart(BaseModel):
    playbook_id: UUID


class QuestionOut(BaseModel):
    id: UUID
    topic: str
    prompt: str
    options: list[str]
    starter: str | None = None


class MockOut(BaseModel):
    id: UUID
    company_name: str
    role_title: str
    deadline_at: datetime
    server_now: datetime
    aptitude: list[QuestionOut]
    coding: list[QuestionOut]
    interview: list[QuestionOut]


class MockSubmit(BaseModel):
    aptitude: dict[str, int] = Field({}, max_length=50)
    coding: dict[str, Code] = Field({}, max_length=5)
    interview: dict[str, Code] = Field({}, max_length=10)


class TopicScore(BaseModel):
    topic: str
    correct: int
    total: int
    lost: int


class TopicPath(BaseModel):
    topic: str
    steps: list[PathStep]


class CodingScore(BaseModel):
    question_id: UUID
    topic: str
    passed: int
    total: int
    marks: int


class InterviewScore(BaseModel):
    question_id: UUID
    topic: str
    marks: int
    missed: list[str]


class MockResult(MockSummary):
    topics: list[TopicScore]
    coding: list[CodingScore]
    interview: list[InterviewScore]
    learning_path: list[TopicPath]
    message: str | None


# --- T&P ---------------------------------------------------------------------------------------


class Kpi(BaseModel):
    key: str
    label: str
    value: float | None
    unit: str
    meaning: str


class ForecastOut(BaseModel):
    engine: Literal["DETERMINISTIC", "LIGHTGBM"]
    outcomes: int
    outcomes_needed: int
    synthetic_training_data: bool
    placement_forecast: float | None
    at_risk_count: int
    flagged_count: int


class SkillGap(BaseModel):
    skill: str
    demand: float
    supply: float


class Trend(BaseModel):
    skill: str
    weak_before: float
    weak_after: float


class BranchCoverage(BaseModel):
    branch: str
    skills: dict[str, float]


class DriveFairness(BaseModel):
    drive_id: UUID
    company_name: str
    status: Fairness4 | None
    ratio: float | None


class AuditOut(Row):
    id: int
    actor_role: str
    action_type: str
    entity_type: str
    entity_id: str | None
    payload_json: dict[str, Any]
    prev_hash: str
    entry_hash: str
    created_at: datetime


class ProposalOut(Row):
    id: UUID
    agent_name: str
    proposal_type: str
    title: str
    rationale: str
    payload_json: dict[str, Any]
    status: Literal["PENDING", "APPROVED", "OVERRIDDEN"]
    reviewer_note: str | None
    created_at: datetime
    decided_at: datetime | None


class DashboardOut(BaseModel):
    college: str
    cohort: int
    kpis: list[Kpi]
    forecast: ForecastOut
    skill_gaps: list[SkillGap]
    trends: list[Trend]
    coverage: list[BranchCoverage]
    fairness: list[DriveFairness]
    pending: list[ProposalOut]
    pending_count: int
    open_appeals: int
    account_requests: int
    drives: list[DriveOut]
    audit: list[AuditOut]


class StudentRow(BaseModel):
    id: UUID
    name: str
    roll_number: str
    branch: str
    cgpa: float
    active_backlogs: int
    current_offer_tier: str
    readiness_score: float | None
    at_risk_flag: bool
    is_minor: bool
    parental_consent_verified: bool
    verified_skills: list[str]


class StudentPage(BaseModel):
    total: int
    items: list[StudentRow]


class AuditPage(BaseModel):
    items: list[AuditOut]
    next_before: int | None


class AuditCheck(BaseModel):
    valid: bool
    entries_checked: int
    error: str | None


class ProposalDecision(BaseModel):
    decision: Literal["APPROVED", "OVERRIDDEN"]
    note: Note


class AppealDecision(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    note: Note


class AllocateIn(BaseModel):
    company_name: ShortText
    role_title: ShortText
    offer_tier: Tier
    ctc_lpa: float = Field(gt=0, le=500)
    message: Annotated[str, StringConstraints(max_length=5000)]


class AgentRun(BaseModel):
    created: int
    message: str


class ParentalConsentIn(BaseModel):
    verified: bool
    note: Note


# --- recruiters --------------------------------------------------------------------------------


class SearchIn(BaseModel):
    skills: list[ShortText] = Field([], max_length=10)
    branches: list[str] = Field([], max_length=5)
    min_cgpa: float = Field(0, ge=0, le=10)
    blind_mode: bool = True


class SkillProof(BaseModel):
    skill: str
    method: str
    verified_month: str


class Candidate(BaseModel):
    candidate_id: str
    display_name: str
    revealed: bool
    branch: str
    cgpa_band: str
    skills: list[SkillProof]
    match_reasons: list[str]
    shortlisted: bool


class SearchOut(BaseModel):
    total: int
    items: list[Candidate]
    available_skills: list[str]


class ShortlistIn(BaseModel):
    candidate_id: Annotated[str, StringConstraints(max_length=40)]
    drive_id: UUID


class ShortlistOut(BaseModel):
    id: UUID
    drive: str
    status: Literal["SHORTLISTED", "OFFERED", "REJECTED"]
    created_at: datetime
    candidate: Candidate
    email: str | None
    feedback_given: bool


class FeedbackIn(BaseModel):
    shortlist_id: UUID
    rating: int = Field(ge=1, le=5)
    outcome: Literal["SHORTLISTED", "OFFERED", "REJECTED"]
    gap_topics: list[ShortText] = Field([], max_length=5)
    comment: Note | None = None


# --- privacy -----------------------------------------------------------------------------------


class ConsentOut(BaseModel):
    scope: str
    label: str
    purpose: str
    granted: bool
    changed_at: datetime | None
    locked_reason: str | None


class SharingEntry(BaseModel):
    shared_with: str
    what: str
    at: datetime


class PrivacyOut(BaseModel):
    is_minor: bool
    parental_consent_verified: bool
    behavioral_tracking_blocked: bool
    consents: list[ConsentOut]
    sharing_log: list[SharingEntry]


class ToggleIn(BaseModel):
    granted: bool
