"""SQLAlchemy models.

Every tenant-owned table has UNIQUE (tenant_id, id) and is referenced through composite foreign
keys, so a row can never point at another tenant's data, even when RLS is bypassed.
RLS policies, triggers, functions and grants are in Alembic migration 0001.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    MetaData,
    Numeric,
    UniqueConstraint,
    and_,
    case,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.sql.elements import conv

ROLES = (
    "UNIVERSITY_ADMIN", "COLLEGE_ADMIN", "DEPT_ADMIN", "TPO_OFFICER",
    "FACULTY", "STUDENT", "RECRUITER",
)  # fmt: skip
BRANCHES = ("CSE", "IT", "EXTC", "MECH", "POLYTECHNIC")
CATEGORIES = ("OPEN", "OBC", "SC", "ST", "EWS")
OFFER_TIERS = ("NONE", "STANDARD", "DREAM", "SUPER_DREAM")
DRIVE_TIERS = OFFER_TIERS[1:]
SKILL_STATES = ("CLAIMED", "OBSERVED", "EVIDENCE_LINKED", "VERIFIED", "EXPIRED")
EVIDENCE_TYPES = (
    "GITHUB_COMMIT", "AST_MUTATION", "CODE_DIFF_WALKTHROUGH", "MOCK_DRIVE",
    "FACULTY_COSIGN", "BASELINE_DIAGNOSTIC", "DELTA_CHECK",
)  # fmt: skip
AGENTS = (
    "INDUSTRY_GAP_PROFILER", "PREDICTIVE_ANALYTICS", "DRIVE_AUTO_ALLOCATOR",
    "COMPANY_PLAYBOOK_BUILDER", "AST_REVIEW_FLAG",
)  # fmt: skip


class Base(DeclarativeBase):
    # Read computed columns back on UPDATE too; async sessions cannot load them lazily.
    __mapper_args__ = {"eager_defaults": True}
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "chk_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB,
        list[Any]: JSONB,
    }


def one_of(column: str, values: tuple[str, ...]) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ({', '.join(repr(v) for v in values)})", name=column)


def tenant_fk(column: str, table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["tenant_id", column], [f"{table}.tenant_id", f"{table}.id"])


def tenant_unique() -> UniqueConstraint:
    return UniqueConstraint("tenant_id", "id")


class TenantRow:
    """Columns shared by tenant-owned tables."""

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"))


class Tenant(Base):
    __tablename__ = "tenants"
    __table_args__ = (one_of("tenant_type", ("UNIVERSITY", "COLLEGE", "DEPARTMENT")),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str]
    tenant_type: Mapped[str]
    parent_tenant_id: Mapped[UUID | None] = mapped_column(ForeignKey("tenants.id"))
    kms_key_alias: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(TenantRow, Base):
    __tablename__ = "users"
    __table_args__ = (
        tenant_unique(),
        one_of("role", ROLES),
        # Global, because login looks a user up by email before the tenant is known.
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
    )

    email: Mapped[str]
    full_name: Mapped[str]
    role: Mapped[str]
    password_hash: Mapped[str | None]
    company_name: Mapped[str | None]  # recruiters only
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Student(TenantRow, Base):
    __tablename__ = "students"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("user_id", "users"),
        UniqueConstraint("tenant_id", "user_id"),
        UniqueConstraint("tenant_id", "roll_number"),
        one_of("branch", BRANCHES),
        one_of("category", CATEGORIES),
        one_of("current_offer_tier", OFFER_TIERS),
        CheckConstraint("cgpa BETWEEN 0 AND 10", name="cgpa_range"),
        CheckConstraint(
            "active_backlogs >= 0 AND current_ctc_lpa >= 0 AND offer_count >= 0"
            " AND leetcode_solved >= 0 AND projects_count >= 0",
            name="non_negative",
        ),
        CheckConstraint("readiness_score BETWEEN 0 AND 100", name="readiness_range"),
    )

    user_id: Mapped[UUID]
    roll_number: Mapped[str]
    branch: Mapped[str]
    graduation_year: Mapped[int]
    cgpa: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    active_backlogs: Mapped[int] = mapped_column(server_default="0")
    gender: Mapped[str]
    category: Mapped[str]
    college_tier: Mapped[str | None]
    date_of_birth: Mapped[date]
    # Always overwritten by trg_students_minor from date_of_birth; callers cannot set it.
    is_minor: Mapped[bool] = mapped_column(server_default=text("false"))
    parental_consent_verified: Mapped[bool] = mapped_column(server_default=text("false"))
    behavioral_tracking_blocked: Mapped[bool] = mapped_column(Computed("is_minor", persisted=True))
    current_offer_tier: Mapped[str] = mapped_column(server_default="NONE")
    current_ctc_lpa: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="0")
    offer_count: Mapped[int] = mapped_column(server_default="0")
    github_username: Mapped[str | None]
    github_oauth_active: Mapped[bool] = mapped_column(server_default=text("false"))
    leetcode_solved: Mapped[int] = mapped_column(server_default="0")
    projects_count: Mapped[int] = mapped_column(server_default="0")
    readiness_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    at_risk_flag: Mapped[bool] = mapped_column(server_default=text("false"))
    higher_studies: Mapped[bool] = mapped_column(server_default=text("false"))


class SkillCatalog(Base):
    """Shared reference data, not tenant-owned. The app role can only read it."""

    __tablename__ = "skills_catalog"
    __table_args__ = (
        one_of("skill_category", ("CORE_CS", "FRAMEWORK", "AI_ML", "DOMAIN_NON_CS")),
        CheckConstraint("half_life_days > 0", name="half_life_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(unique=True)
    taxonomy_esco_uri: Mapped[str | None]
    taxonomy_onet_code: Mapped[str | None]
    taxonomy_nsqf_level: Mapped[int | None]
    skill_category: Mapped[str]
    half_life_days: Mapped[int]


class SkillEvidence(TenantRow, Base):
    __tablename__ = "skill_evidence"
    __table_args__ = (
        tenant_unique(),
        # Target of the ownership foreign key on student_skills.
        UniqueConstraint("tenant_id", "student_id", "skill_id", "id"),
        tenant_fk("student_id", "students"),
        tenant_fk("verified_by_user_id", "users"),
        one_of("evidence_type", EVIDENCE_TYPES),
    )

    student_id: Mapped[UUID]
    skill_id: Mapped[UUID] = mapped_column(ForeignKey("skills_catalog.id"))
    evidence_type: Mapped[str]
    artifact_uri: Mapped[str | None]
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    metadata_json: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    verified_by_user_id: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class StudentSkill(TenantRow, Base):
    __tablename__ = "student_skills"
    __table_args__ = (
        tenant_unique(),
        UniqueConstraint("tenant_id", "student_id", "skill_id"),
        tenant_fk("student_id", "students"),
        # Evidence must belong to the same tenant, student and skill.
        ForeignKeyConstraint(
            ["tenant_id", "student_id", "skill_id", "primary_evidence_id"],
            [
                "skill_evidence.tenant_id",
                "skill_evidence.student_id",
                "skill_evidence.skill_id",
                "skill_evidence.id",
            ],
            name="fk_student_skills_owned_evidence",
        ),  # fmt: skip
        one_of("state", SKILL_STATES),
        CheckConstraint(
            "state <> 'VERIFIED' OR (primary_evidence_id IS NOT NULL"
            " AND verified_at IS NOT NULL AND expires_at IS NOT NULL)",
            name=conv("chk_verified_requires_evidence"),
        ),
        CheckConstraint("confidence_score BETWEEN 0 AND 1", name="confidence_range"),
        Index(None, "tenant_id", "skill_id", "state"),
    )

    student_id: Mapped[UUID]
    skill_id: Mapped[UUID] = mapped_column(ForeignKey("skills_catalog.id"))
    state: Mapped[str] = mapped_column(server_default="CLAIMED")
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), server_default="0")
    primary_evidence_id: Mapped[UUID | None]
    verified_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None]
    w3c_vc_json: Mapped[dict[str, Any] | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    @hybrid_property
    def effective_state(self) -> str:
        """Use this, not `state`, for any decision: it reports lapsed skills as EXPIRED."""
        lapsed = self.expires_at is not None and self.expires_at <= datetime.now(
            self.expires_at.tzinfo
        )
        return "EXPIRED" if self.state == "VERIFIED" and lapsed else self.state

    @effective_state.inplace.expression
    @classmethod
    def _effective_state_sql(cls):
        return case(
            (and_(cls.state == "VERIFIED", cls.expires_at <= func.now()), "EXPIRED"),
            else_=cls.state,
        )


class CompanyPlaybook(TenantRow, Base):
    __tablename__ = "company_playbooks"
    __table_args__ = (
        tenant_unique(),
        UniqueConstraint("tenant_id", "company_name", "role_title"),
        one_of("offer_tier", DRIVE_TIERS),
    )

    company_name: Mapped[str]
    role_title: Mapped[str]
    offer_tier: Mapped[str]
    ctc_lpa: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    rounds_json: Mapped[list[Any]] = mapped_column(server_default=text("'[]'::jsonb"))
    recurring_topics_json: Mapped[list[Any]] = mapped_column(server_default=text("'[]'::jsonb"))
    past_rule_versions_json: Mapped[list[Any]] = mapped_column(server_default=text("'[]'::jsonb"))
    hired_alumni_skill_baseline_json: Mapped[dict[str, Any]] = mapped_column(
        server_default=text("'{}'::jsonb")
    )
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class Drive(TenantRow, Base):
    __tablename__ = "drives"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("playbook_id", "company_playbooks"),
        # The active rule must be a rule of this same drive.
        ForeignKeyConstraint(
            ["tenant_id", "id", "active_rule_version_id"],
            [
                "eligibility_rule_versions.tenant_id",
                "eligibility_rule_versions.drive_id",
                "eligibility_rule_versions.id",
            ],
            name="fk_drives_active_rule",
            use_alter=True,
        ),  # fmt: skip
        one_of("offer_tier", DRIVE_TIERS),
        one_of("status", ("DRAFT", "SIMULATED", "PUBLISHED", "COMPLETED")),
        CheckConstraint("slot_end > slot_start", name="slot_order"),
        CheckConstraint(
            "status <> 'PUBLISHED' OR active_rule_version_id IS NOT NULL",
            name="published_requires_rule",
        ),
        Index(None, "tenant_id", "drive_date"),
    )

    company_name: Mapped[str]
    role_title: Mapped[str]
    playbook_id: Mapped[UUID | None]
    offer_tier: Mapped[str]
    ctc_lpa: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    drive_date: Mapped[date]
    slot_start: Mapped[datetime | None]
    slot_end: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(server_default="DRAFT")
    active_rule_version_id: Mapped[UUID | None]


class EligibilityRuleVersion(TenantRow, Base):
    __tablename__ = "eligibility_rule_versions"
    __table_args__ = (
        tenant_unique(),
        UniqueConstraint("tenant_id", "drive_id", "id"),
        UniqueConstraint("tenant_id", "drive_id", "version_tag"),
        tenant_fk("drive_id", "drives"),
        tenant_fk("published_by_user_id", "users"),
    )

    drive_id: Mapped[UUID]
    version_tag: Mapped[str]
    json_logic_rule: Mapped[dict[str, Any]]
    offer_policy_json: Mapped[dict[str, Any]]
    # Null means "not computed" or "undefined"; it must never be shown as a pass.
    simulated_qualified_count: Mapped[int | None]
    simulated_excluded_count: Mapped[int | None]
    four_fifths_ratio: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    four_fifths_pass: Mapped[bool | None]
    fairness_json: Mapped[dict[str, Any] | None]
    publish_reason: Mapped[str | None]
    published_by_user_id: Mapped[UUID | None]
    published_at: Mapped[datetime | None]


class EligibilityAppeal(TenantRow, Base):
    __tablename__ = "eligibility_appeals"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("student_id", "students"),
        ForeignKeyConstraint(
            ["tenant_id", "drive_id", "rule_version_id"],
            [
                "eligibility_rule_versions.tenant_id", "eligibility_rule_versions.drive_id",
                "eligibility_rule_versions.id",
            ],
        ),  # fmt: skip
        tenant_fk("resolved_by_user_id", "users"),
        one_of("status", ("OPEN", "APPROVED", "REJECTED")),
        CheckConstraint(
            "status = 'OPEN' OR (resolved_by_user_id IS NOT NULL AND resolved_at IS NOT NULL)",
            name="resolution_has_human",
        ),
        Index(
            "uq_eligibility_appeals_open", "tenant_id", "drive_id", "student_id",
            unique=True, postgresql_where=text("status = 'OPEN'"),
        ),
    )  # fmt: skip

    drive_id: Mapped[UUID]
    student_id: Mapped[UUID]
    rule_version_id: Mapped[UUID]
    frozen_evaluation_json: Mapped[dict[str, Any]]
    student_note: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="OPEN")
    resolved_by_user_id: Mapped[UUID | None]
    resolved_at: Mapped[datetime | None]


class MockDriveAttempt(TenantRow, Base):
    __tablename__ = "mock_drive_attempts"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("student_id", "students"),
        tenant_fk("playbook_id", "company_playbooks"),
        CheckConstraint("aptitude_score BETWEEN 0 AND 30", name="aptitude_range"),
        CheckConstraint("machine_test_score BETWEEN 0 AND 20", name="machine_test_range"),
        CheckConstraint("ai_interview_score BETWEEN 0 AND 50", name="ai_interview_range"),
        Index(None, "tenant_id", "student_id"),
    )

    student_id: Mapped[UUID]
    playbook_id: Mapped[UUID | None]
    role_title: Mapped[str]
    aptitude_score: Mapped[int | None]
    machine_test_score: Mapped[int | None]
    ai_interview_score: Mapped[int | None]
    weak_topics_json: Mapped[list[Any]] = mapped_column(server_default=text("'[]'::jsonb"))
    generated_learning_path_json: Mapped[list[Any]] = mapped_column(
        server_default=text("'[]'::jsonb")
    )
    questions_json: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    result_json: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    deadline_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]


class HitlProposal(TenantRow, Base):
    __tablename__ = "hitl_proposals"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("reviewer_user_id", "users"),
        one_of("agent_name", AGENTS),
        one_of("status", ("PENDING", "APPROVED", "OVERRIDDEN")),
        CheckConstraint(
            "status = 'PENDING' OR (reviewer_user_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="decision_has_human",
        ),
        Index(None, "tenant_id", "status"),
    )

    agent_name: Mapped[str]
    proposal_type: Mapped[str]
    title: Mapped[str]
    rationale: Mapped[str]
    payload_json: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(server_default="PENDING")
    reviewer_user_id: Mapped[UUID | None]
    reviewer_note: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_at: Mapped[datetime | None]


class ConsentRecord(TenantRow, Base):
    __tablename__ = "consent_records"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("student_id", "students"),
        one_of(
            "scope",
            ("GITHUB_READONLY", "RECRUITER_DISCOVERY", "MOCK_ANALYTICS", "PARENTAL_CONSENT"),
        ),
        Index(
            "uq_consent_records_active", "tenant_id", "student_id", "scope",
            unique=True, postgresql_where=text("granted AND revoked_at IS NULL"),
        ),
    )  # fmt: skip

    student_id: Mapped[UUID]
    scope: Mapped[str]
    granted: Mapped[bool]
    granted_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
    retention_until: Mapped[datetime | None]


class JobDescription(TenantRow, Base):
    """Not in blueprint section 4.1; needed to compute JD skill demand from real rows."""

    __tablename__ = "job_descriptions"
    __table_args__ = (tenant_unique(),)

    company_name: Mapped[str]
    role_title: Mapped[str]
    required_skills_json: Mapped[list[Any]]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class CohortSkillSnapshot(TenantRow, Base):
    """Not in blueprint section 4.1; holds the pre/post-workshop history in section 8."""

    __tablename__ = "cohort_skill_snapshots"
    __table_args__ = (
        tenant_unique(),
        UniqueConstraint("tenant_id", "skill_id", "label"),
        CheckConstraint("weak_count BETWEEN 0 AND total_count", name="counts"),
    )

    skill_id: Mapped[UUID] = mapped_column(ForeignKey("skills_catalog.id"))
    label: Mapped[str]
    weak_count: Mapped[int]
    total_count: Mapped[int]
    captured_at: Mapped[datetime]


# --- Added in migration 0002 for the flows in blueprint sections 5, 6 and 11 ---------------------


class Question(TenantRow, Base):
    __tablename__ = "question_bank"
    __table_args__ = (
        tenant_unique(),
        one_of("kind", ("APTITUDE", "CODING", "INTERVIEW")),
        Index(None, "tenant_id", "kind"),
    )

    kind: Mapped[str]
    topic: Mapped[str]
    prompt: Mapped[str]
    options_json: Mapped[list[Any]] = mapped_column(server_default=text("'[]'::jsonb"))
    # Answers, hidden tests or rubric. Never serialised to students.
    answer_json: Mapped[dict[str, Any]]


class VerificationChallenge(TenantRow, Base):
    __tablename__ = "verification_challenges"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("student_id", "students"),
        one_of("status", ("IN_PROGRESS", "DEFENDING", "PASSED", "FAILED", "EXPIRED")),
        Index(
            "uq_verification_challenges_active", "tenant_id", "student_id", "skill_id",
            unique=True, postgresql_where=text("status IN ('IN_PROGRESS', 'DEFENDING')"),
        ),
    )  # fmt: skip

    student_id: Mapped[UUID]
    skill_id: Mapped[UUID] = mapped_column(ForeignKey("skills_catalog.id"))
    status: Mapped[str] = mapped_column(server_default="IN_PROGRESS")
    is_delta_check: Mapped[bool] = mapped_column(server_default=text("false"))
    language: Mapped[str]
    task: Mapped[str]
    starter_code: Mapped[str]
    code: Mapped[str]
    spec_json: Mapped[dict[str, Any]]  # hidden tests; never serialised to students
    submissions: Mapped[int] = mapped_column(server_default="0")
    tests_passed: Mapped[int] = mapped_column(server_default="0")
    defense_json: Mapped[dict[str, Any] | None]
    started_at: Mapped[datetime]
    deadline_at: Mapped[datetime]


class Credential(TenantRow, Base):
    __tablename__ = "credentials"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("student_id", "students"),
        Index(None, "tenant_id", "student_id"),
    )

    student_id: Mapped[UUID]
    skill_id: Mapped[UUID] = mapped_column(ForeignKey("skills_catalog.id"))
    issued_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class PlacementOutcome(TenantRow, Base):
    """Past-batch outcomes that train the readiness model once there are at least 200."""

    __tablename__ = "placement_outcomes"
    __table_args__ = (tenant_unique(),)

    batch_year: Mapped[int]
    features_json: Mapped[dict[str, Any]]
    placed: Mapped[bool]
    is_synthetic: Mapped[bool] = mapped_column(server_default=text("false"))


class Shortlist(TenantRow, Base):
    __tablename__ = "shortlists"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("recruiter_user_id", "users"),
        tenant_fk("student_id", "students"),
        tenant_fk("drive_id", "drives"),
        UniqueConstraint("tenant_id", "recruiter_user_id", "drive_id", "student_id"),
        one_of("status", ("SHORTLISTED", "OFFERED", "REJECTED")),
    )

    recruiter_user_id: Mapped[UUID]
    student_id: Mapped[UUID]
    drive_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(server_default="SHORTLISTED")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class RecruiterFeedback(TenantRow, Base):
    __tablename__ = "recruiter_feedback"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("shortlist_id", "shortlists"),
        UniqueConstraint("tenant_id", "shortlist_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
    )

    shortlist_id: Mapped[UUID]
    rating: Mapped[int]
    gap_topics_json: Mapped[list[Any]]
    comment: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Notification(TenantRow, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("user_id", "users"),
        UniqueConstraint("tenant_id", "user_id", "dedupe_key"),
    )

    user_id: Mapped[UUID]
    dedupe_key: Mapped[str]
    title: Mapped[str]
    body: Mapped[str]
    link: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    read_at: Mapped[datetime | None]


# --- Added in migration 0003 for real accounts ---------------------------------------------------


class AccountRequest(TenantRow, Base):
    """Someone asking for an account. It gives no access until an officer approves it."""

    __tablename__ = "account_requests"
    __table_args__ = (
        tenant_unique(),
        tenant_fk("reviewer_user_id", "users"),
        one_of("role", ("STUDENT", "FACULTY", "TPO_OFFICER", "COLLEGE_ADMIN", "RECRUITER")),
        one_of("status", ("PENDING", "APPROVED", "REJECTED")),
        CheckConstraint(
            "status = 'PENDING' OR (reviewer_user_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="decision_has_human",
        ),
        Index(None, "tenant_id", "status"),
        Index(
            "uq_account_requests_pending_email", text("lower(email)"),
            unique=True, postgresql_where=text("status = 'PENDING'"),
        ),
    )  # fmt: skip

    email: Mapped[str]
    full_name: Mapped[str]
    role: Mapped[str]
    password_hash: Mapped[str | None]
    proof_json: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(server_default="PENDING")
    reviewer_user_id: Mapped[UUID | None]
    reviewer_note: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_at: Mapped[datetime | None]


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        tenant_fk("actor_user_id", "users"),
        UniqueConstraint("tenant_id", "prev_hash"),  # a second child of one entry is a fork
        Index(None, "tenant_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"))
    actor_user_id: Mapped[UUID | None]
    actor_role: Mapped[str]
    action_type: Mapped[str]
    entity_type: Mapped[str]
    entity_id: Mapped[str | None]
    payload_json: Mapped[dict[str, Any]]
    prev_hash: Mapped[str] = mapped_column(CHAR(64))
    entry_hash: Mapped[str] = mapped_column(CHAR(64))
    created_at: Mapped[datetime]


class AuditChainHead(Base):
    """Latest hash per tenant, written only by the audit_log trigger."""

    __tablename__ = "audit_chain_heads"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    last_hash: Mapped[str] = mapped_column(CHAR(64))
    last_entry_id: Mapped[int | None] = mapped_column(BigInteger)
    entry_count: Mapped[int] = mapped_column(BigInteger)
