"""Creating an account, approval by the college, and signing in with a password."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.core import passwords
from app.main import app
from app.models import AccountRequest, AuditLog, ConsentRecord, Student, User
from app.scripts.seed_demo import uid

TPO, RAHUL, ADMIN_B = "tpo@vppcoe.example", "rahul.sharma@vppcoe.example", "admin@college-b.example"
PASSWORD = "a long test passphrase"
PROOFS = {
    "STUDENT": {
        "roll_number": "NEW-CSE-1", "branch": "CSE", "graduation_year": 2027,
        "date_of_birth": "2005-04-01", "cgpa": 8.1, "active_backlogs": 0,
        "gender": "FEMALE", "category": "OPEN",
    },
    "FACULTY": {
        "employee_id": "EMP-7", "department": "IT", "designation": "Assistant Professor",
        "college_page": "https://college.example/staff/7",
    },
    "TPO_OFFICER": {
        "employee_id": "EMP-8", "designation": "Placement officer",
        "appointment_letter": "TPO/2026/14", "office_phone": "+91 22 5550 1234",
        "college_page": "https://college.example/placement",
    },
    "COLLEGE_ADMIN": {
        "employee_id": "EMP-9", "designation": "Registrar", "aishe_code": "C-12345",
        "authorisation_letter": "REG/2026/2",
    },
    "RECRUITER": {
        "company_name": "FinStack Systems", "designation": "HR lead",
        "company_website": "https://www.college.example",
        "profile_link": "https://social.example/in/someone",
    },
}  # fmt: skip
HOME = {
    "STUDENT": "/students/me/profile", "FACULTY": "/faculty/cosign-queue",
    "TPO_OFFICER": "/tpo/dashboard", "COLLEGE_ADMIN": "/tpo/dashboard",
    "RECRUITER": "/recruiters/shortlist",
}  # fmt: skip


@pytest.fixture(autouse=True)
def _no_earlier_failures():
    passwords._failures.clear()


@pytest.fixture
async def visitor():
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test/api/v1") as c:
        yield c


def form(role: str, email: str, college: str = "A", **proof) -> dict:
    return {
        "college_id": str(uid(college)), "full_name": f"New {role.title()}", "email": email,
        "password": PASSWORD, "proof": {"role": role, **PROOFS[role], **proof},
    }  # fmt: skip


async def ask(visitor, admin, body) -> str:
    response = await visitor.post("/auth/register", json=body)
    assert response.status_code == 201, response.text
    query = select(AccountRequest.id).where(AccountRequest.email == body["email"].lower())
    return str(await admin.scalar(query.order_by(AccountRequest.created_at.desc())))


async def sign_in(visitor, email, password=PASSWORD):
    return await visitor.post("/auth/login", json={"email": email, "password": password})


async def decide(officer, request_id, decision="APPROVED"):
    return await officer.post(
        f"/tpo/account-requests/{request_id}/decide",
        json={"decision": decision, "note": "Checked with the office"},
    )


@pytest.mark.parametrize("role", list(PROOFS))
async def test_every_role_waits_for_approval_and_then_gets_only_its_own_portal(
    visitor, login, admin, role
):
    email = f"{role.lower()}@college.example"
    request_id = await ask(visitor, admin, form(role, email))
    waiting = await sign_in(visitor, email)
    assert waiting.status_code == 403 and "waiting for approval" in waiting.json()["detail"]
    assert await admin.scalar(select(User.id).where(User.email == email)) is None

    officer = await login(TPO)
    listed = await officer.get("/tpo/account-requests")
    assert request_id in {r["id"] for r in listed.json()}
    assert "scrypt" not in listed.text and "password" not in listed.text
    assert (await decide(officer, request_id)).status_code == 200
    assert (await decide(officer, request_id)).status_code == 409

    signed_in = await sign_in(visitor, email.upper())
    assert signed_in.status_code == 200, signed_in.text
    headers = {"Authorization": f"Bearer {signed_in.json()['access_token']}"}
    me = (await visitor.get("/auth/me", headers=headers)).json()
    assert (me["role"], me["tenant_id"], me["demo_mode"]) == (role, str(uid("A")), False)
    for other, path in HOME.items():
        same = HOME[role] == path or (role == "TPO_OFFICER" and other == "FACULTY")
        status = (await visitor.get(path, headers=headers)).status_code
        assert status == (200 if same else 403), (role, path, status)


async def test_new_student_starts_with_no_consents_and_can_use_every_page(visitor, login, admin):
    email = "fresh@college.example"
    request_id = await ask(visitor, admin, form("STUDENT", email, roll_number="NEW-2"))
    officer = await login(TPO)
    await decide(officer, request_id)
    student = await admin.scalar(select(Student).where(Student.roll_number == "NEW-2"))
    consents = select(func.count()).where(ConsentRecord.student_id == student.id)
    assert await admin.scalar(consents) == 0
    token = (await sign_in(visitor, email)).json()["access_token"]
    for path in ("/students/me/profile", "/students/me/recourse", "/privacy/consents"):
        response = await visitor.get(path, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200, (path, response.text)
    assert (await officer.get("/tpo/dashboard")).status_code == 200
    assert (await officer.get("/tpo/students")).status_code == 200


async def test_new_minor_stays_locked_until_a_guardian_consents(visitor, login, admin):
    today = await admin.scalar(select(func.current_date()))
    born = today.replace(year=today.year - 17, day=1).isoformat()
    body = form("STUDENT", "minor@college.example", roll_number="NEW-3", date_of_birth=born)
    await decide(await login(TPO), await ask(visitor, admin, body))
    token = (await sign_in(visitor, "minor@college.example")).json()["access_token"]
    response = await visitor.post(
        "/verify/ast/start", json={"skill": "SQL"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert (response.status_code, response.json()["detail"]) == (403, "PARENTAL_CONSENT_REQUIRED")


async def test_refused_request_gives_no_account_and_forgets_the_details(visitor, login, admin):
    email = "refused@college.example"
    request_id = await ask(visitor, admin, form("TPO_OFFICER", email))
    assert (await decide(await login(TPO), request_id, "REJECTED")).status_code == 200
    response = await sign_in(visitor, email)
    assert response.status_code == 403 and "Checked with the office" in response.json()["detail"]
    row = await admin.scalar(select(AccountRequest).where(AccountRequest.email == email))
    assert row.proof_json == {}
    # The person can correct the details and ask again.
    assert (await visitor.post("/auth/register", json=form("FACULTY", email))).status_code == 201


async def test_only_an_officer_of_the_same_college_can_decide(visitor, login, admin):
    request_id = await ask(visitor, admin, form("FACULTY", "mine@college.example"))
    other = await login(ADMIN_B, "B")
    assert (await other.get("/tpo/account-requests")).json() == []
    assert (await decide(other, request_id)).status_code == 404
    assert (await decide(await login(RAHUL), request_id)).status_code == 403


@pytest.mark.parametrize(
    ("role", "email", "proof", "message"),
    [
        ("TPO_OFFICER", "someone@gmail.com", {}, "college email"),
        ("RECRUITER", "someone@gmail.com", {}, "company email"),
        ("RECRUITER", "hr@other.example", {}, "company website"),
        ("RECRUITER", "hr@notcollege.example", {}, "company website"),
        ("TPO_OFFICER", "a@college.example", {"appointment_letter": ""}, "at least"),
        ("FACULTY", "a@college.example", {"college_page": "javascript:alert(1)"}, "URL"),
        ("STUDENT", "a@college.example", {"cgpa": 11}, "less than"),
        ("STUDENT", "a@college.example", {"employee_id": "EMP-1"}, "not permitted"),
    ],
)
async def test_weak_proof_is_refused(visitor, role, email, proof, message):
    response = await visitor.post("/auth/register", json=form(role, email, **proof))
    assert response.status_code == 422
    assert message in response.text
    assert PASSWORD not in response.text


async def test_proof_of_one_role_does_not_work_for_another(visitor):
    body = form("STUDENT", "swap@college.example")
    body["proof"]["role"] = "TPO_OFFICER"
    assert (await visitor.post("/auth/register", json=body)).status_code == 422


async def test_an_email_is_used_once_and_the_college_must_exist(visitor):
    body = form("FACULTY", "twice@college.example")
    assert (await visitor.post("/auth/register", json=body)).status_code == 201
    assert (await visitor.post("/auth/register", json=body)).status_code == 409
    assert (await visitor.post("/auth/register", json=form("FACULTY", TPO))).status_code == 409
    unknown = body | {"college_id": str(uid("nowhere")), "email": "x@college.example"}
    assert (await visitor.post("/auth/register", json=unknown)).status_code == 422


async def test_a_taken_roll_number_cannot_be_approved(visitor, login, admin):
    body = form("STUDENT", "copy@college.example", roll_number="a-cse-001")
    response = await decide(await login(TPO), await ask(visitor, admin, body))
    assert (response.status_code, "roll number" in response.json()["detail"]) == (409, True)


async def test_wrong_passwords_look_alike_and_are_slowed_down(visitor, admin):
    await ask(visitor, admin, form("FACULTY", "guess@college.example"))
    answers = [
        await sign_in(visitor, email, "wrong password")
        for email in ("guess@college.example", "nobody@college.example", TPO)
    ]
    assert {(a.status_code, a.text) for a in answers} == {(401, answers[0].text)}
    for _ in range(4):
        await sign_in(visitor, "guess@college.example", "wrong password")
    assert (await sign_in(visitor, "guess@college.example")).status_code == 429


async def test_colleges_are_listed_and_the_audit_holds_no_personal_details(visitor, admin):
    names = {c["name"] for c in (await visitor.get("/auth/colleges")).json()}
    assert names == {"VPPCOE & VA, Mumbai", "Demo Engineering College B"}
    await ask(visitor, admin, form("TPO_OFFICER", "private@college.example"))
    rows = await admin.scalars(
        select(AuditLog.payload_json).where(AuditLog.action_type == "ACCOUNT_REQUESTED")
    )
    assert all(set(payload) == {"role"} for payload in rows)
