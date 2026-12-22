"""Seed the grounded PS03 demo data (blueprint section 8).

    uv run python -m app.scripts.seed_demo

All data is synthetic. It is generated from a fixed random seed and shaped so that the benchmark
aggregates are true of the stored rows: dashboards must compute them, never hardcode them.
Everything is written in one transaction; if the demo tenant exists, nothing is changed.
"""

import asyncio
import random
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import NAMESPACE_DNS, UUID, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.audit import append_audit
from app.core.config import get_settings
from app.engines.credentials import mint
from app.engines.facts import load_facts, readiness_inputs
from app.engines.mock_drive import paths
from app.engines.predictor import AT_RISK_BELOW, deterministic
from app.engines.simulator import simulate
from app.models import (
    OFFER_TIERS,
    CohortSkillSnapshot,
    CompanyPlaybook,
    ConsentRecord,
    Credential,
    Drive,
    EligibilityRuleVersion,
    HitlProposal,
    JobDescription,
    MockDriveAttempt,
    Question,
    RecruiterFeedback,
    Shortlist,
    SkillCatalog,
    SkillEvidence,
    Student,
    StudentSkill,
    Tenant,
    User,
)
from app.scripts.question_bank import questions

RANDOM_SEED = 2027
IST = ZoneInfo("Asia/Kolkata")
BRANCH_SIZES = {"CSE": 90, "IT": 70, "EXTC": 60, "MECH": 60, "POLYTECHNIC": 40}
STUDENTS_A, STUDENTS_B = 320, 20
SQL_WEAK_BEFORE, SQL_WEAK_AFTER = 192, 80  # 60% and 25% of 320
WEAK_BELOW = Decimal("0.5")  # a skill is "weak" when its confidence score is below this
DOCKER_VERIFIED = 32  # 10% of 320
AT_RISK = 45  # students the readiness engine scores below 50
FORECAST = 68.04  # mean readiness score of the cohort, shown as 68.0

SKILLS = {  # name: (category, half-life in days)
    "Python": ("CORE_CS", 540),
    "SQL": ("CORE_CS", 540),
    "Data Structures": ("CORE_CS", 540),
    "REST APIs": ("FRAMEWORK", 270),
    "React": ("FRAMEWORK", 270),
    "Docker": ("FRAMEWORK", 270),
    "JavaScript": ("CORE_CS", 540),
    "Machine Learning": ("AI_ML", 180),
    "CAD Modelling": ("DOMAIN_NON_CS", 365),
}
JOBS = [  # 4 of 10 ask for Docker
    ("FinStack Systems", "Backend Engineer", ["SQL", "Python", "REST APIs"]),
    ("CloudNova Labs", "DevOps / Cloud Intern", ["Docker"]),
    ("QuantEdge India", "SDE-1", ["Python", "SQL", "Data Structures"]),
    ("Sample Retail Tech", "Platform Engineer", ["Docker", "Python"]),
    ("Sample Health Systems", "Backend Developer", ["Docker", "SQL", "REST APIs"]),
    ("Sample Logistics", "Full-Stack Developer", ["Docker", "React", "REST APIs"]),
    ("Sample Media Works", "Frontend Developer", ["React"]),
    ("Sample Analytics", "Data Analyst", ["SQL", "Python"]),
    ("Sample Auto Design", "Design Engineer", ["CAD Modelling"]),
    ("Sample AI Studio", "ML Intern", ["Python", "Machine Learning"]),
]
FIRST = (
    "Aditi Aman Anika Arjun Dev Diya Farhan Gauri Ishaan Kavya Kiran Meera Neel Nisha Omkar "
    "Pooja Pranav Riya Rohan Sahil Sana Shreya Tanvi Varun Yash Zoya"
).split()
LAST = (
    "Bhosale Chavan Desai Fernandes Gaikwad Iyer Jadhav Joshi Khan More Naik Nair Patil Pawar "
    "Rao Sawant Shah Shetty Shinde Verma"
).split()


def uid(*parts: object) -> UUID:
    return uuid5(NAMESPACE_DNS, "veriplace-demo:" + ":".join(map(str, parts)))


def years_before(day: date, years: int) -> date:
    return day.replace(year=day.year - years, day=min(day.day, 28))


class Balancer:
    """Spread a trait evenly over groups by giving it wherever it is most under-represented."""

    def __init__(self, target: float) -> None:
        self.target, self.seen, self.given = target, Counter(), Counter()

    def pick(self, *groups: str) -> bool:
        self.seen.update(groups)
        chosen = sum(self.target * self.seen[g] - self.given[g] for g in groups) > 0
        if chosen:
            self.given.update(groups)
        return chosen


class Seeder:
    def __init__(self, session: AsyncSession) -> None:
        self.db = session
        self.rng = random.Random(RANDOM_SEED)
        self.now = datetime.now(UTC)
        self.today = self.now.astimezone(IST).date()
        self.pending_skills: list[StudentSkill] = []
        self.rows: dict[tuple[UUID, str], StudentSkill] = {}

    async def run(self) -> None:
        # Flushes are explicit: the models declare no ORM relationships to order inserts by.
        tenants = [
            Tenant(id=uid("A"), name="VPPCOE & VA, Mumbai", tenant_type="COLLEGE"),
            Tenant(id=uid("B"), name="Demo Engineering College B", tenant_type="COLLEGE"),
        ]
        self.db.add_all(tenants)
        self.db.add_all(
            SkillCatalog(id=uid("skill", n), name=n, skill_category=c, half_life_days=d)
            for n, (c, d) in SKILLS.items()
        )
        await self.db.flush()
        for key, email, name, role in (
            ("A", "tpo@vppcoe.example", "Demo T&P Officer", "TPO_OFFICER"),
            ("A", "faculty@vppcoe.example", "Demo Faculty Mentor", "FACULTY"),
            ("A", "recruiter@finstack.example", "Demo Recruiter", "RECRUITER"),
            ("B", "admin@college-b.example", "Demo College B Admin", "COLLEGE_ADMIN"),
        ):
            self.db.add(
                User(
                    id=uid(email),
                    tenant_id=uid(key),
                    email=email,
                    full_name=name,
                    role=role,
                    company_name="FinStack Systems" if role == "RECRUITER" else None,
                )
            )
        await self.db.flush()

        # College A is finished first: this superuser session sees every tenant's rows.
        self.add_reference_data()
        students = await self.cohort_a()
        await self.companies()
        await self.hiring(students)
        await self.proposals(students)
        await self.cohort_b()
        for key in "AB":
            await append_audit(
                self.db,
                tenant_id=uid(key),
                action_type="DEMO_SEEDED",
                entity_type="tenant",
                entity_id=uid(key),
                payload={"random_seed": RANDOM_SEED, "synthetic": True},
            )

    def student(self, tenant: str, n: int, branch: str, **fields) -> Student:
        rng = self.rng
        name = fields.pop("name", None) or f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        email = fields.pop("email", None) or f"student{n:03}@college-{tenant.lower()}.example"
        user = User(
            id=uid(email), tenant_id=uid(tenant), email=email, full_name=name, role="STUDENT"
        )
        self.db.add(user)
        defaults = {
            "date_of_birth": years_before(self.today, 20) - timedelta(days=rng.randrange(700)),
            "active_backlogs": 0,
            "leetcode_solved": rng.randrange(0, 300),
            "projects_count": rng.randrange(0, 6),
        }
        return Student(
            id=uid(tenant, "student", n),
            tenant_id=uid(tenant),
            user_id=user.id,
            roll_number=f"{tenant}-{branch}-{n:03}",
            branch=branch,
            graduation_year=2027,
            college_tier="TIER_2",
            higher_studies=rng.random() < 0.08,
            **(defaults | fields),
        )

    async def cohort_a(self) -> list[Student]:
        rng = self.rng
        # Rahul and Aarav take the first CSE and POLYTECHNIC seats.
        rahul = self.student(
            "A", 1, "CSE", name="Rahul Sharma", email="rahul.sharma@vppcoe.example",
            cgpa=Decimal("7.40"), gender="MALE", category="OPEN", leetcode_solved=200,
            projects_count=5, github_username="rahul-sharma-demo", github_oauth_active=True,
        )  # fmt: skip
        aarav = self.student(
            "A", 2, "POLYTECHNIC", name="Aarav Kulkarni", email="aarav.kulkarni@vppcoe.example",
            cgpa=Decimal("7.80"), gender="MALE", category="OPEN",
            date_of_birth=years_before(self.today, 17) - timedelta(days=30),
        )  # fmt: skip
        seats = [b for b, size in BRANCH_SIZES.items() for _ in range(size)]
        seats.remove("CSE")
        seats.remove("POLYTECHNIC")
        rng.shuffle(seats)

        # "strong" students meet CGPA >= 7, no backlogs and verified SQL. They are spread evenly,
        # so a 7.0 cutoff treats groups alike. The 8+ band is deliberately uneven, so that the
        # simulator has a real disparity to find at an 8.0 cutoff.
        strong_mix, sql_verified = Balancer(0.45), set()
        students = [rahul, aarav]
        for n, branch in enumerate(seats, start=3):
            gender = rng.choices(["MALE", "FEMALE"], [58, 42])[0]
            category = rng.choices(["OPEN", "OBC", "SC", "ST", "EWS"], [40, 28, 13, 8, 11])[0]
            strong = strong_mix.pick(branch, gender, category)
            backlogs = 0
            if strong:
                top = rng.random() < (0.55 if gender == "MALE" else 0.25)
                cgpa = rng.uniform(8.0, 9.6) if top else rng.uniform(7.0, 7.95)
            else:
                cgpa = rng.uniform(5.5, 7.9)
                backlogs = rng.choice([0, 0, 1, 1, 2, 3])
            student = self.student(
                "A", n, branch, cgpa=Decimal(f"{cgpa:.2f}"), gender=gender, category=category,
                active_backlogs=backlogs,
            )  # fmt: skip
            if strong:
                sql_verified.add(student.id)
            students.append(student)

        self.assign_offers(students[2:])
        await self.db.flush()  # users
        self.db.add_all(students)
        await self.db.flush()

        weak = self.assign_skills(students, sql_verified)
        await self.flush_skills()
        for label, count, days in (
            ("PRE_WORKSHOP", SQL_WEAK_BEFORE, 60),
            ("POST_WORKSHOP", weak, 7),
        ):
            self.db.add(
                CohortSkillSnapshot(
                    id=uid("snapshot", label),
                    tenant_id=uid("A"),
                    skill_id=uid("skill", "SQL"),
                    label=label,
                    weak_count=count,
                    total_count=len(students),
                    captured_at=self.now - timedelta(days=days),
                )  # fmt: skip
            )
        self.add_consents(students)
        self.db.add(
            MockDriveAttempt(
                id=uid("mock", "rahul"),
                tenant_id=uid("A"),
                student_id=rahul.id,
                role_title="Backend Engineer",
                aptitude_score=21,
                machine_test_score=12,
                weak_topics_json=["SQL"],
                generated_learning_path_json=paths(["SQL"]),
                completed_at=self.now - timedelta(days=5),
            )  # fmt: skip
        )
        await self.db.flush()
        await self.assign_readiness(students)
        self.rahul_credentials(students[0])
        return students

    def rahul_credentials(self, rahul: Student) -> None:
        for name in ("Python", "REST APIs"):
            skill = self.rows[rahul.id, name]
            row = Credential(
                id=uid("credential", name), tenant_id=rahul.tenant_id, student_id=rahul.id,
                skill_id=skill.skill_id, issued_at=skill.verified_at,
            )  # fmt: skip
            self.db.add(row)
            skill.w3c_vc_json = mint(
                credential_id=row.id, student_id=rahul.id, skill=name,
                evidence_type="AST_MUTATION", evidence_id=skill.primary_evidence_id,
                issued=skill.verified_at, expires=skill.expires_at,
            )  # fmt: skip

    def assign_offers(self, students: list[Student]) -> None:
        for s in self.rng.sample(students, 40):
            tier, ctc = self.rng.choice(
                [("STANDARD", "6.00"), ("STANDARD", "4.50"), ("DREAM", "11.00"),
                 ("SUPER_DREAM", "20.00")]
            )  # fmt: skip
            s.current_offer_tier, s.current_ctc_lpa, s.offer_count = tier, Decimal(ctc), 1

    async def assign_readiness(self, students: list[Student]) -> None:
        """Choose mock-drive marks so that the *real* readiness engine gives the target cohort:
        exactly AT_RISK students below 50 and a mean of FORECAST. Scores are never typed in."""
        fixed = {students[0].id, students[1].id}  # Rahul's and Aarav's records are specified
        by_id = {s.id: s for s in students}

        async def base() -> dict[UUID, float]:
            rows = await readiness_inputs(self.db)
            return {r["id"]: deterministic(r | {"mock": 0.0})["score"] for r in rows}

        start = await base()
        ranked = sorted((s for s in students if s.id not in fixed), key=lambda s: start[s.id])
        # Aarav has no mock drive or verified skill, so he is one of the 45.
        low, rest = ranked[: AT_RISK - 1], ranked[AT_RISK - 1 :]
        target = {s.id: 32 + 16 * i / len(low) for i, s in enumerate(low)}
        target |= {s.id: 54 + 34 * i / len(rest) for i, s in enumerate(rest)}
        # Marks alone cannot lift some students to their target, so they get one more skill.
        for s in rest:
            if target[s.id] - start[s.id] > 22:
                extra = "CAD Modelling" if s.branch in ("MECH", "POLYTECHNIC") else "React"
                self.skill(s, extra, "VERIFIED", self.rng.uniform(0.7, 0.95))
                s.projects_count = max(s.projects_count, 3)
        await self.flush_skills()

        start = await base()
        marks = {
            sid: min(max(round((t - start[sid]) * 4), 8), 96) for sid, t in target.items()
        }  # 1 mark in 100 is worth 0.25 points
        rahul_score = start[students[0].id] + 25 * 33 / 50
        others = rahul_score + start[students[1].id] + sum(start[i] for i in marks)
        missing = round((FORECAST * len(students) - others) * 4) - sum(marks.values())
        step = 1 if missing > 0 else -1
        while missing:
            before = missing
            for s in rest:
                changed = marks[s.id] + step
                if missing and 8 <= changed <= 96 and start[s.id] + changed / 4 >= 52:
                    marks[s.id] = changed
                    missing -= step
            if missing == before:
                raise RuntimeError("Seed targets cannot be reached")

        for sid, total in marks.items():
            aptitude, machine = round(total * 0.3), round(total * 0.2)
            weak = self.rng.choice([["SQL"], ["Quant"], ["Logical"], ["CS Basics"]])
            self.db.add(
                MockDriveAttempt(
                    id=uid("mock", sid),
                    tenant_id=uid("A"),
                    student_id=sid,
                    role_title="Backend Engineer",
                    aptitude_score=aptitude,
                    machine_test_score=machine,
                    ai_interview_score=total - aptitude - machine,
                    weak_topics_json=weak,
                    completed_at=self.now - timedelta(days=20),
                )  # fmt: skip
            )
        await self.db.flush()
        for row in await readiness_inputs(self.db):
            by_id[row["id"]].readiness_score = Decimal(str(deterministic(row)["score"]))
        await self.db.flush()

    async def flush_skills(self) -> None:
        """Evidence must reach the database before the skills that reference it."""
        await self.db.flush()
        self.db.add_all(self.pending_skills)
        self.pending_skills = []
        await self.db.flush()

    def add_reference_data(self) -> None:
        a = uid("A")
        self.db.add_all(
            JobDescription(
                id=uid("job", c, r), tenant_id=a, company_name=c, role_title=r,
                required_skills_json=skills,
            )
            for c, r, skills in JOBS
        )  # fmt: skip
        self.db.add_all(
            Question(id=uid("question", i), tenant_id=a, **q) for i, q in enumerate(questions())
        )

    def assign_skills(self, students: list[Student], sql_verified: set[UUID]) -> int:
        rng, rahul = self.rng, students[0]
        others = students[2:]
        docker = {s.id for s in rng.sample(others, DOCKER_VERIFIED)}
        # Rahul and Aarav are both weak in SQL.
        unverified = [s.id for s in others if s.id not in sql_verified]
        sql_weak = {rahul.id, students[1].id, *rng.sample(unverified, SQL_WEAK_AFTER - 2)}
        self.skill(rahul, "Python", "VERIFIED", 0.86)
        self.skill(rahul, "REST APIs", "VERIFIED", 0.81)
        self.skill(rahul, "SQL", "EVIDENCE_LINKED", 0.42)
        self.skill(rahul, "Docker", "CLAIMED", 0.10)
        self.skill(students[1], "SQL", "CLAIMED", 0.20)
        self.skill(students[1], "CAD Modelling", "OBSERVED", 0.45)
        for s in others:
            if s.id in sql_verified:
                self.skill(s, "SQL", "VERIFIED", rng.uniform(0.70, 0.97))
            elif s.id in sql_weak:
                self.skill(s, "SQL", rng.choice(["CLAIMED", "OBSERVED"]), rng.uniform(0.05, 0.45))
            else:
                self.skill(s, "SQL", "EVIDENCE_LINKED", rng.uniform(0.52, 0.69))
            if s.id in docker:
                self.skill(s, "Docker", "VERIFIED", rng.uniform(0.70, 0.95))
            elif rng.random() < 0.3:
                self.skill(s, "Docker", "CLAIMED", rng.uniform(0.05, 0.3))
            state = rng.choice(["CLAIMED", "EVIDENCE_LINKED", "VERIFIED", "VERIFIED", "EXPIRED"])
            self.skill(s, "Python", state, rng.uniform(0.5, 0.95))
        return len(sql_weak)

    def skill(self, student: Student, name: str, state: str, confidence: float) -> None:
        half_life = SKILLS[name][1]
        evidence_id = verified_at = expires_at = None
        if state in ("EVIDENCE_LINKED", "VERIFIED", "EXPIRED"):
            evidence_id = uid("evidence", student.id, name)
            self.db.add(
                SkillEvidence(
                    id=evidence_id,
                    tenant_id=student.tenant_id,
                    student_id=student.id,
                    skill_id=uid("skill", name),
                    evidence_type="FACULTY_COSIGN"
                    if name in ("React", "Docker", "CAD Modelling")
                    else "AST_MUTATION",
                    artifact_uri=f"seed://evidence/{evidence_id}",
                    score=Decimal(f"{confidence * 100:.2f}"),
                    metadata_json={"synthetic": True},
                )  # fmt: skip
            )
        if state == "VERIFIED":
            verified_at = self.now - timedelta(days=self.rng.randint(5, half_life - 90))
        elif state == "EXPIRED":
            verified_at = self.now - timedelta(days=half_life + 30)
        if verified_at:
            expires_at = verified_at + timedelta(days=half_life)
        row = (
            StudentSkill(
                id=uid("student-skill", student.id, name),
                tenant_id=student.tenant_id,
                student_id=student.id,
                skill_id=uid("skill", name),
                state=state,
                confidence_score=Decimal(f"{confidence:.3f}"),
                primary_evidence_id=evidence_id,
                verified_at=verified_at,
                expires_at=expires_at,
            )  # fmt: skip
        )
        self.pending_skills.append(row)
        self.rows[student.id, name] = row

    def add_consents(self, students: list[Student]) -> None:
        for s in students:
            if s is students[1]:  # Aarav is a minor without verified parental consent
                continue
            scopes = ["MOCK_ANALYTICS"]
            if s is students[0] or self.rng.random() < 0.7:
                scopes.append("RECRUITER_DISCOVERY")
            if s.github_oauth_active:
                scopes.append("GITHUB_READONLY")
            self.db.add_all(
                ConsentRecord(
                    id=uid("consent", s.id, scope),
                    tenant_id=s.tenant_id,
                    student_id=s.id,
                    scope=scope,
                    granted=True,
                    granted_at=self.now - timedelta(days=30),
                    retention_until=self.now + timedelta(days=365),
                )  # fmt: skip
                for scope in scopes
            )

    async def cohort_b(self) -> None:
        students = [
            self.student(
                "B", n, self.rng.choice(["CSE", "IT"]), cgpa=Decimal("7.50"),
                gender=self.rng.choice(["MALE", "FEMALE"]), category="OPEN",
            )
            for n in range(1, STUDENTS_B + 1)
        ]  # fmt: skip
        await self.db.flush()
        self.db.add_all(students)
        await self.db.flush()
        for s in students:
            self.skill(s, "SQL", "VERIFIED", 0.8)
        await self.flush_skills()

    async def companies(self) -> None:
        a = uid("A")
        no_backlogs = {"<=": [{"var": "active_backlogs"}, 0]}

        def verified(skill: str) -> dict:
            return {"in": [skill, {"var": "verified_skills"}]}

        def min_cgpa(value: float) -> dict:
            return {">=": [{"var": "cgpa"}, value]}

        specs = (
            ("FinStack Systems", "Backend Engineer", "DREAM", 12.0, 21, ["SQL", "REST APIs"],
             [min_cgpa(7.0), no_backlogs, verified("SQL")]),
            ("CloudNova Labs", "DevOps / Cloud Intern", "STANDARD", 6.5, 28, ["Docker", "Linux"],
             [verified("Docker")]),
            ("QuantEdge India", "SDE-1", "SUPER_DREAM", 18.0, 35, ["Algorithms", "SQL"],
             [min_cgpa(7.5), verified("Python"), verified("SQL")]),
        )  # fmt: skip
        cohort = await load_facts(self.db)
        for company, role, tier, ctc, days, topics, clauses in specs:
            drive_id, rule_id = uid("drive", company), uid("rule", company)
            playbook_id = uid("playbook", company)
            day = self.today + timedelta(days=days)
            start = datetime.combine(day, time(10), IST)
            self.db.add(
                CompanyPlaybook(
                    id=playbook_id,
                    tenant_id=a,
                    company_name=company,
                    role_title=role,
                    offer_tier=tier,
                    ctc_lpa=Decimal(str(ctc)),
                    recurring_topics_json=topics,
                    rounds_json=[
                        {"round": 1, "type": "APTITUDE", "questions": 30},
                        {"round": 2, "type": "CODING", "questions": 2},
                        {"round": 3, "type": "INTERVIEW"},
                    ],
                )  # fmt: skip
            )
            await self.db.flush()
            drive = Drive(
                id=drive_id, tenant_id=a, company_name=company, role_title=role,
                playbook_id=playbook_id, offer_tier=tier, ctc_lpa=Decimal(str(ctc)),
                drive_date=day, slot_start=start, slot_end=start + timedelta(hours=4),
            )  # fmt: skip
            self.db.add(drive)
            await self.db.flush()
            rule = {"and": clauses}
            policy = {
                "drive_tier": tier, "drive_ctc_lpa": ctc, "max_total_offers": 2,
                "allow_upgrade_from_tiers": OFFER_TIERS[: OFFER_TIERS.index(tier)],
                "min_ctc_upgrade_multiplier": 1.5,
            }  # fmt: skip
            result = simulate(cohort, rule, policy)
            ratio = result["four_fifths_ratio"]
            passed = result["four_fifths_pass"]
            self.db.add(
                EligibilityRuleVersion(
                    id=rule_id,
                    tenant_id=a,
                    drive_id=drive_id,
                    version_tag="v1.0",
                    json_logic_rule=rule,
                    offer_policy_json=policy,
                    simulated_qualified_count=result["qualified_count"],
                    simulated_excluded_count=result["excluded_count"],
                    four_fifths_ratio=None if ratio is None else Decimal(f"{ratio:.4f}"),
                    four_fifths_pass=passed,
                    fairness_json=result["fairness"],
                    publish_reason=None if passed else "Demo: the role requires this skill.",
                    published_by_user_id=uid("tpo@vppcoe.example"),
                    published_at=self.now - timedelta(days=10),
                )  # fmt: skip
            )
            await self.db.flush()
            drive.active_rule_version_id, drive.status = rule_id, "PUBLISHED"
            await self.db.flush()

    async def hiring(self, students: list[Student]) -> None:
        """A little recruiter history, so hiring KPIs have real rows behind them."""
        recruiter, drive = uid("recruiter@finstack.example"), uid("drive", "FinStack Systems")
        dream = [s for s in students if s.current_offer_tier == "DREAM"][:2]
        strong = [
            s for s in students[2:]
            if s.offer_count == 0 and s.cgpa >= 7 and s.active_backlogs == 0
            and self.rows[s.id, "SQL"].state == "VERIFIED"
        ][:6]  # fmt: skip
        for s in dream:
            s.current_ctc_lpa = Decimal("12.00")
        for i, s in enumerate([*dream, *strong]):
            row = Shortlist(
                id=uid("shortlist", s.id), tenant_id=uid("A"), recruiter_user_id=recruiter,
                student_id=s.id, drive_id=drive, status="OFFERED" if s in dream else "SHORTLISTED",
                created_at=self.now - timedelta(days=8 - i % 3),
            )  # fmt: skip
            self.db.add(row)
            if i < 5:
                await self.db.flush()
                self.db.add(
                    RecruiterFeedback(
                        id=uid("feedback", s.id),
                        tenant_id=uid("A"),
                        shortlist_id=row.id,
                        rating=5 - i % 3,
                        gap_topics_json=["System Design"] if i % 2 else ["SQL", "System Design"],
                    )  # fmt: skip
                )
        await self.db.flush()

    async def proposals(self, students: list[Student]) -> None:
        at_risk = [s for s in students if s.readiness_score < AT_RISK_BELOW]
        forecast = sum(s.readiness_score for s in students) / len(students)
        docker_jobs = sum("Docker" in skills for _, _, skills in JOBS)
        demand = 100 * docker_jobs // len(JOBS)
        supply = 100 * DOCKER_VERIFIED // len(students)
        self.db.add_all(
            [
                HitlProposal(
                    id=uid("hitl", "docker"), tenant_id=uid("A"),
                    agent_name="INDUSTRY_GAP_PROFILER", proposal_type="SCHEDULE_BOOTCAMP",
                    title="Schedule Pre-Season Docker Bootcamp (CSE & IT)",
                    rationale=f"{demand}% of job descriptions ask for Docker; "
                    f"{supply}% of the batch is verified.",
                    payload_json={"skill": "Docker", "branches": ["CSE", "IT"]},
                ),
                HitlProposal(
                    id=uid("hitl", "at-risk"), tenant_id=uid("A"),
                    agent_name="PREDICTIVE_ANALYTICS", proposal_type="FLAG_AT_RISK",
                    title=f"Confirm {len(at_risk)} At-Risk Student Mentorship Flags",
                    rationale=f"6-month forecast: {forecast:.1f}%",
                    payload_json={"student_ids": [str(s.id) for s in at_risk]},
                ),
            ]
        )  # fmt: skip
        await self.db.flush()


async def main() -> None:
    engine = create_async_engine(get_settings().database_admin_url)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
            if await session.get(Tenant, uid("A")):
                print("Demo data already present; nothing changed.")
                return
            await Seeder(session).run()
        print(f"Seeded {STUDENTS_A} students in tenant A and {STUDENTS_B} in tenant B.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
