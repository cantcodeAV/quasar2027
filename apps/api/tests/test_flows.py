"""Authorization, consent, human approval, recruiter privacy and reports, through the API."""

import io
import json
from uuid import UUID

import pytest
from openpyxl import load_workbook
from sqlalchemy import func, select, text

from app.core.config import get_settings
from app.engines import predictor
from app.engines.agents import parse_dates
from app.engines.mock_drive import draw
from app.models import Drive, HitlProposal, MockDriveAttempt, Question, Student
from app.scripts.seed_demo import uid

TPO, RAHUL = "tpo@vppcoe.example", "rahul.sharma@vppcoe.example"
AARAV, RECRUITER = "aarav.kulkarni@vppcoe.example", "recruiter@finstack.example"
FACULTY, ADMIN_B = "faculty@vppcoe.example", "admin@college-b.example"


async def test_every_route_checks_the_role(login):
    clients = {
        "officer": await login(TPO),
        "student": await login(RAHUL),
        "recruiter": await login(RECRUITER),
        "faculty": await login(FACULTY),
    }
    routes = {
        "/tpo/dashboard": {"officer"},
        "/tpo/students": {"officer"},
        f"/tpo/students/{uid('A', 'student', 1)}": {"officer"},
        "/tpo/hitl": {"officer"},
        "/tpo/appeals": {"officer"},
        "/tpo/account-requests": {"officer"},
        "/tpo/audit": {"officer"},
        "/tpo/audit/verify": {"officer"},
        "/exports/naac-nirf": {"officer"},
        f"/drives/{uid('drive', 'FinStack Systems')}": {"officer"},
        "/faculty/cosign-queue": {"officer", "faculty"},
        "/students/me/profile": {"student"},
        "/students/me/recourse": {"student"},
        "/privacy/consents": {"student"},
        "/recruiters/shortlist": {"recruiter"},
    }
    for path, allowed in routes.items():
        for role, client in clients.items():
            status = (await client.get(path)).status_code
            assert status == (200 if role in allowed else 403), (path, role, status)


async def test_every_api_route_needs_a_login():
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    public = {
        "/health", "/api/v1/auth/demo-login", "/api/v1/auth/login", "/api/v1/auth/register",
        "/api/v1/auth/colleges", "/api/v1/credentials/verify",
    }  # fmt: skip
    spec = app.openapi()["paths"]
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        for path, methods in spec.items():
            if path in public:
                continue
            for method in methods:
                url = path.replace("{scope}", "MOCK_ANALYTICS")
                for name in ("drive_id", "challenge_id", "attempt_id", "student_id",
                             "credential_id", "proposal_id", "appeal_id",
                             "request_id"):  # fmt: skip
                    url = url.replace(f"{{{name}}}", str(uid("x")))
                response = await client.request(method, url, json={})
                assert response.status_code == 401, (method, path, response.status_code)


async def test_student_cannot_touch_another_students_records(login, admin):
    rahul = await login(RAHUL)
    other = await login("student003@college-a.example")
    book = str(uid("playbook", "FinStack Systems"))
    theirs = (await other.post("/mock-drives/start", json={"playbook_id": book})).json()["id"]
    assert (await rahul.post(f"/mock-drives/{theirs}/submit", json={})).status_code == 404
    started = await other.post("/verify/ast/start", json={"skill": "Data Structures"})
    cid = started.json()["id"]
    body = {"challenge_id": cid, "code": "x", "answer": "x"}
    assert (await rahul.post("/verify/ast/submit", json=body)).status_code == 404
    assert (await rahul.post("/verify/ast/run", json=body)).status_code == 404
    assert (await rahul.post("/verify/ast/defend", json=body)).status_code == 404
    assert (await rahul.put(f"/verify/ast/{cid}/code", json=body)).status_code == 404


async def test_officer_of_one_college_sees_nothing_of_another(login):
    b = await login(ADMIN_B, "B")
    assert (await b.get("/tpo/students")).json()["total"] == 20
    assert (await b.get(f"/tpo/students/{uid('A', 'student', 1)}")).status_code == 404
    assert (await b.get(f"/drives/{uid('drive', 'FinStack Systems')}")).status_code == 404
    dashboard = (await b.get("/tpo/dashboard")).json()
    assert (dashboard["cohort"], dashboard["pending_count"], dashboard["drives"]) == (20, 0, [])
    decide = {"decision": "APPROVED", "note": "not mine"}
    url = f"/tpo/hitl/{uid('hitl', 'docker')}/decide"
    assert (await b.post(url, json=decide)).status_code == 404


async def test_dpdp_minor_consent_and_tracking_block(login, admin):
    row = await admin.get(Student, uid("A", "student", 2))
    assert (row.is_minor, row.behavioral_tracking_blocked) == (True, True)
    assert row.parental_consent_verified is False

    aarav = await login(AARAV)
    profile = (await aarav.get("/students/me/profile")).json()
    assert (profile["onboarded"], profile["readiness"]) == (False, None)
    for method, path, body in (
        ("GET", "/students/me/recourse", None),
        ("GET", "/students/me/resume.pdf", None),
        ("POST", "/verify/ast/start", {"skill": "SQL"}),
        ("POST", "/mock-drives/start", {"playbook_id": str(uid("playbook", "FinStack Systems"))}),
    ):
        blocked = await aarav.request(method, path, json=body)
        assert (blocked.status_code, blocked.json()["detail"]) == (403, "PARENTAL_CONSENT_REQUIRED")
    for scope in ("RECRUITER_DISCOVERY", "MOCK_ANALYTICS"):
        toggled = await aarav.post(f"/privacy/consents/{scope}/toggle", json={"granted": True})
        assert toggled.status_code == 403

    recruiter = await login(RECRUITER)
    found = (await recruiter.post("/recruiters/search", json={})).text
    assert "Aarav" not in found

    # After an officer verifies the guardian's consent he can join, but is still never tracked.
    tpo = await login(TPO)
    url = f"/tpo/students/{row.id}/parental-consent"
    assert (await tpo.post(url, json={"verified": True, "note": "Form seen"})).status_code == 200
    challenge = (await aarav.post("/verify/ast/start", json={"skill": "Python"})).json()
    assert challenge["tracking_allowed"] is False
    toggled = await aarav.post("/privacy/consents/MOCK_ANALYTICS/toggle", json={"granted": True})
    assert toggled.status_code == 403
    before = await admin.scalar(select(func.count()).select_from(HitlProposal))
    await aarav.post(
        "/verify/ast/submit",
        json={"challenge_id": challenge["id"], "code": "x",
              "telemetry": {"typed": 0, "pasted": 9999}},
    )  # fmt: skip
    assert await admin.scalar(select(func.count()).select_from(HitlProposal)) == before
    withdrawn = await tpo.post(url, json={"verified": False, "note": "Withdrawn"})
    assert withdrawn.status_code == 200
    assert (await aarav.get("/students/me/recourse")).status_code == 403


async def test_hitl_blocks_autonomous_mutation(login, admin):
    async def live():
        return (
            await admin.scalar(select(func.count()).select_from(Drive)),
            await admin.scalar(
                select(func.count()).select_from(Student).where(Student.at_risk_flag)
            ),
            await admin.scalar(
                text("SELECT count(*) FROM notifications WHERE title LIKE '%boot%'")
            ),
        )

    tpo = await login(TPO)
    start = await live()
    run = (await tpo.post("/tpo/agents/run-gap-profiler")).json()
    assert run["created"] >= 1
    again = (await tpo.post("/tpo/agents/run-gap-profiler")).json()
    assert again["created"] == 0  # already waiting
    seeded = (await admin.scalars(select(Drive).order_by(Drive.drive_date))).first()
    message = f"We can visit on {seeded.drive_date:%d %B %Y} from 10am"
    allocate = {
        "company_name": "Sample Labs", "role_title": "Analyst", "offer_tier": "STANDARD",
        "ctc_lpa": 6, "message": message,
    }  # fmt: skip
    assert (await tpo.post("/tpo/agents/allocate-drive", json=allocate)).json()["created"] == 1
    assert await live() == start  # agents changed nothing

    pending = (await tpo.get("/tpo/hitl")).json()
    assert all(p["status"] == "PENDING" for p in pending)
    slot = next(p for p in pending if p["proposal_type"] == "ALLOCATE_DRIVE")
    assert "14:00" in slot["title"]  # the morning is taken by the seeded drive
    risk = next(p for p in pending if p["proposal_type"] == "FLAG_AT_RISK")

    for email in (RAHUL, RECRUITER, FACULTY):
        other = await login(email)
        url = f"/tpo/hitl/{risk['id']}/decide"
        body = {"decision": "APPROVED", "note": "let me"}
        assert (await other.post(url, json=body)).status_code == 403
    assert await live() == start

    for p in (slot, risk):
        body = {"decision": "APPROVED", "note": "Checked"}
        done = await tpo.post(f"/tpo/hitl/{p['id']}/decide", json=body)
        assert done.status_code == 200, done.text
        assert (await tpo.post(f"/tpo/hitl/{p['id']}/decide", json=body)).status_code == 409
    drives, flagged, _ = await live()
    assert (drives, flagged) == (start[0] + 1, 45)

    boot = next(p for p in pending if p["proposal_type"] == "SCHEDULE_BOOTCAMP")
    body = {"decision": "OVERRIDDEN", "note": "Not this term"}
    out = (await tpo.post(f"/tpo/hitl/{boot['id']}/decide", json=body)).json()
    assert out["message"] == "No change made"
    assert (await tpo.get("/tpo/audit/verify")).json()["valid"] is True


async def test_appeal_reaches_an_officer_and_changes_the_result(login, admin):
    student = await admin.scalar(
        select(Student).where(Student.cgpa < 6.5, Student.current_offer_tier == "NONE").limit(1)
    )
    email = await admin.scalar(
        text("SELECT email FROM users WHERE id = :i"), {"i": student.user_id}
    )
    client, tpo = await login(email), await login(TPO)
    drive = str(uid("drive", "FinStack Systems"))
    body = {"drive_id": drive, "note": "Result under re-evaluation"}
    made = await client.post("/students/me/appeals", json=body)
    assert made.status_code == 201, made.text
    assert (await client.post("/students/me/appeals", json=body)).status_code == 409
    queue = (await tpo.get("/tpo/appeals")).json()
    mine = next(a for a in queue if a["id"] == made.json()["id"])
    assert any("CGPA" in r for r in mine["reasons"])
    decision = {"decision": "APPROVED", "note": "Re-evaluation confirmed"}
    done = await tpo.post(f"/tpo/appeals/{mine['id']}/decide", json=decision)
    assert done.status_code == 200
    drives = (await client.get("/students/me/recourse")).json()["drives"]
    result = next(d for d in drives if d["drive_id"] == drive)
    assert (result["eligible"], result["via_appeal"]) == (True, True)
    assert (await client.get("/notifications")).json()[0]["title"].endswith("approved")


async def test_blind_mode_leaks_nothing(login, admin):
    recruiter = await login(RECRUITER)
    names = list(
        await admin.scalars(text("SELECT full_name FROM users WHERE role = 'STUDENT' LIMIT 400"))
    )
    ids = [str(i) for i in await admin.scalars(select(Student.id))]
    for blind in (True, False):
        out = await recruiter.post(
            "/recruiters/search", json={"skills": ["Python", "SQL"], "blind_mode": blind}
        )
        data = out.json()
        assert data["total"] > 0
        for item in data["items"]:
            assert {"Python", "SQL"} <= {s["skill"] for s in item["skills"]}
            # Turning blind mode off reveals only people already shortlisted.
            assert item["revealed"] == (item["shortlisted"] and not blind)
            if not item["revealed"]:
                assert item["display_name"] not in names
        assert not any(i in out.text for i in ids)
        for leak in ("github", "seed://", "urn:uuid", "@", "roll"):
            assert leak not in out.text.lower()


async def test_shortlist_needs_consent_and_consent_can_be_withdrawn(login, admin):
    recruiter = await login(RECRUITER)
    drive = str(uid("drive", "FinStack Systems"))
    found = (await recruiter.post("/recruiters/search", json={"skills": ["SQL"]})).json()["items"]
    added = None
    for c in found:
        if not c["shortlisted"]:
            body = {"candidate_id": c["candidate_id"], "drive_id": drive}
            if (await recruiter.post("/recruiters/shortlist", json=body)).status_code == 201:
                added = c["candidate_id"]
                break
    assert added
    assert (await recruiter.post("/recruiters/shortlist", json=body)).status_code == 409
    other = body | {"drive_id": str(uid("drive", "QuantEdge India"))}  # another company's drive
    assert (await recruiter.post("/recruiters/shortlist", json=other)).status_code == 404

    async def entry(blind):
        rows = (await recruiter.get(f"/recruiters/shortlist?blind_mode={blind}")).json()
        return next((r for r in rows if r["candidate"]["candidate_id"] == added), None)

    assert (await entry("true"))["email"] is None
    email = (await entry("false"))["email"]
    student = await login(email)
    log = (await student.get("/privacy/consents")).json()["sharing_log"]
    assert log[0]["shared_with"] == "FinStack Systems"
    await student.post("/privacy/consents/RECRUITER_DISCOVERY/toggle", json={"granted": False})
    assert await entry("false") is None  # gone at once


async def test_faculty_cosign(login, admin):
    rahul, faculty = await login(RAHUL), await login(FACULTY)
    body = {"skill": "Docker", "uri": "https://example.com/demo", "note": "Compose file"}
    assert (await rahul.post("/verify/artifact", json=body)).status_code == 201
    assert (await rahul.post("/verify/artifact", json=body)).status_code == 409
    bad = body | {"skill": "React", "uri": "javascript:alert(1)"}
    assert (await rahul.post("/verify/artifact", json=bad)).status_code == 422
    skills = (await rahul.get("/students/me/profile")).json()["skills"]
    assert next(s for s in skills if s["name"] == "Docker")["state"] == "EVIDENCE_LINKED"
    item = (await faculty.get("/faculty/cosign-queue")).json()[0]
    sign = {"evidence_id": item["evidence_id"], "approve": True, "note": "Walked through it"}
    assert (await rahul.post("/verify/faculty-cosign", json=sign)).status_code == 403
    assert (await faculty.post("/verify/faculty-cosign", json=sign)).status_code == 200
    assert (await faculty.post("/verify/faculty-cosign", json=sign)).status_code == 409
    skills = (await rahul.get("/students/me/profile")).json()["skills"]
    docker = next(s for s in skills if s["name"] == "Docker")
    assert (docker["state"], docker["evidence_type"]) == ("VERIFIED", "FACULTY_COSIGN")


async def test_mock_drive_round_trip(login, admin):
    client = await login("student010@college-a.example")
    book = {"playbook_id": str(uid("playbook", "FinStack Systems"))}
    started = await client.post("/mock-drives/start", json=book)
    data = started.json()
    counts = [len(data[k]) for k in ("aptitude", "coding", "interview")]
    assert counts == [30, 2, 5]
    assert len({q["id"] for q in data["aptitude"]}) == 30
    for secret in ("correct", "expected", "ideas"):
        assert f'"{secret}"' not in started.text

    bank = {str(q.id): q.answer_json for q in await admin.scalars(select(Question))}
    answers = {q["id"]: bank[q["id"]]["correct"] for q in data["aptitude"]}
    for q in [q for q in data["aptitude"] if q["topic"] == "SQL"]:
        answers[q["id"]] = (answers[q["id"]] + 1) % 4
    sql = sum(q["topic"] == "SQL" for q in data["aptitude"])
    stub = {q["id"]: q["starter"] for q in data["coding"]}
    url = f"/mock-drives/{data['id']}/submit"
    result = (await client.post(url, json={"aptitude": answers, "coding": stub})).json()
    assert result["aptitude_score"] == 30 - sql
    assert "SQL" in result["weak_topics"]
    assert result["learning_path"][0]["steps"]
    assert result["ai_interview_score"] == 0
    assert 0 <= result["machine_test_score"] < 20
    assert (await client.post(url, json={})).status_code == 409
    row = await admin.get(MockDriveAttempt, UUID(data["id"]))
    assert row.completed_at


async def test_mock_draws_are_random_and_unique(admin):
    bank = list(await admin.scalars(select(Question)))
    assert all(len(set(q.options_json)) == 4 for q in bank if q.kind == "APTITUDE")
    a, b = (draw(bank, seed, ["SQL"])["aptitude"] for seed in (1, 2))
    assert {q.id for q in a} != {q.id for q in b}


async def test_dashboard_numbers_are_computed(login):
    data = (await (await login(TPO)).get("/tpo/dashboard")).json()
    forecast = data["forecast"]
    assert forecast["engine"] == "DETERMINISTIC"
    assert forecast["at_risk_count"] == 45
    assert abs(forecast["placement_forecast"] - 68.0) < 0.5
    docker = next(g for g in data["skill_gaps"] if g["skill"] == "Docker")
    assert docker["demand"] == 0.4
    assert data["trends"] == [{"skill": "SQL", "weak_before": 60.0, "weak_after": 25.0}]
    assert len(data["kpis"]) == 6
    finstack = next(f for f in data["fairness"] if f["company_name"] == "FinStack Systems")
    assert finstack["status"] == "PASS"


async def test_exports_are_valid_files(login):
    tpo = await login(TPO)
    pdf = await tpo.get("/exports/naac-nirf?format=pdf")
    assert pdf.content.startswith(b"%PDF")
    book = load_workbook(io.BytesIO((await tpo.get("/exports/naac-nirf?format=xlsx")).content))
    assert book.sheetnames == [
        "KPI Summary", "Branch Outcomes", "Salary Bands", "Higher Studies",
        "Verified Skill Coverage", "Fairness and Audit",
    ]  # fmt: skip
    assert sum(r[1] for r in book["Branch Outcomes"].iter_rows(min_row=2, values_only=True)) == 320
    resume = await (await login(RAHUL)).get("/students/me/resume.pdf?role=<b>Backend")
    assert resume.content.startswith(b"%PDF")


def test_predictor_switches_only_with_enough_real_history():
    import random

    rng = random.Random(1)
    history = []
    for _ in range(300):
        f = {k: rng.random() for k in predictor.FEATURES}
        history.append((f, f["skill_match"] + f["mock"] + rng.gauss(0, 0.2) > 1))
    student = {
        "id": 1, "jobs": [["SQL"]], "verified_skills": ["SQL"], "mock": 0.9, "freshness": 1,
        "cgpa": 8, "active_backlogs": 0, "projects_count": 5,
    }  # fmt: skip
    assert predictor.forecast([student], history[:199], True)["engine"] == "DETERMINISTIC"
    trained = predictor.forecast([student], history, True)
    assert (trained["engine"], trained["synthetic_training_data"]) == ("LIGHTGBM", True)
    result = trained["students"][1]
    assert result["score"] > 70
    # TreeSHAP is additive: base + contributions is the predicted log-odds.
    import math

    total = result["base"] + sum(f["contribution"] for f in result["factors"])
    assert 100 / (1 + math.exp(-total)) == pytest.approx(result["score"], abs=0.5)
    assert not {"gender", "category"} & set(predictor.FEATURES)


def test_dates_in_recruiter_messages():
    from datetime import date

    found = parse_dates("Free 2027-02-30, 5th March 2027 or 2027-03-01.", date(2027, 1, 1))
    assert found == [date(2027, 3, 5), date(2027, 3, 1)]
    assert parse_dates("we came on 1 Jan 2020", date(2027, 1, 1)) == []


async def test_llm_failure_falls_back(monkeypatch):
    import httpx

    from app.engines import llm

    monkeypatch.setattr(get_settings(), "mock_llm", False)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test")

    async def broken(*_, **__):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx.AsyncClient, "post", broken)
    assert await llm.reword("x", "40% of jobs") == "40% of jobs"


async def test_consent_changes_are_audited(login):
    rahul, tpo = await login(RAHUL), await login(TPO)
    out = await rahul.post("/privacy/consents/GITHUB_READONLY/toggle", json={"granted": False})
    item = next(c for c in out.json()["consents"] if c["scope"] == "GITHUB_READONLY")
    assert item["granted"] is False
    latest = (await tpo.get("/tpo/audit?limit=1")).json()["items"][0]
    assert latest["action_type"] == "CONSENT_REVOKED"
    assert json.dumps(latest)
