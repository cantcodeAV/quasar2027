import asyncio
import json
from uuid import UUID

import pytest
from sqlalchemy import select, text

from app.core.config import get_settings
from app.engines import ast_sandbox as engine
from app.engines.sandbox import SandboxUnavailable, compare, run_code
from app.models import HitlProposal, Student, StudentSkill, User, VerificationChallenge
from app.scripts.seed_demo import uid

GOOD_ANSWER = (
    "This line is the {word} part and it matters because without it the result would "
    "include rows or values that the new rules say must be left out."
)
MY_CODE = '''import math

def area(shape, factor):
    """Total area."""
    total = 0
    for side in shape:
        if side < 0:
            continue
        total += side * side
    total = total * factor
    total = math.floor(total)
    return total
'''


async def run(code, inputs, entry="f", language="python"):
    return await run_code(language, code, entry, inputs)


async def test_network_file_and_env_access_fail():
    code = """
import os, urllib.request
def f(kind):
    if kind == "env":
        return [k for k in os.environ if "SECRET" in k or "DATABASE" in k or "KEY" in k]
    if kind == "file":
        open("/submission.txt", "w")
    if kind == "net":
        urllib.request.urlopen("http://1.1.1.1", timeout=2)
    return os.getuid()
"""
    env, file, net, user = await run(code, [["env"], ["file"], ["net"], ["uid"]])
    assert env == {"value": []}
    assert "Read-only file system" in file["error"]
    assert "unreachable" in net["error"]
    assert user["value"] != 0


async def test_runaway_code_is_stopped():
    loop, memory = await asyncio.gather(
        run("def f(x):\n    while True: pass", [[1]]),
        run("def f(x): return len(bytearray(400_000_000))", [[1]]),
    )
    assert "error" in loop[0]
    assert "error" in memory[0]


async def test_printing_a_fake_result_does_not_help():
    code = "def f(x):\n    print('[{\"value\": 42}]')\n    return 0"
    assert compare(await run(code, [[1]]), [42]) == [False]


@pytest.mark.parametrize("skill", ["SQL", "Python", "Data Structures", "REST APIs"])
async def test_reference_passes_and_starter_does_not(skill):
    async def check(seed):
        c = engine.builtin_challenge(skill, seed)
        good, bad = await asyncio.gather(
            run(c.reference, c.hidden_inputs, c.entry, c.language),
            run(c.starter, c.hidden_inputs, c.entry, c.language),
        )
        assert all(compare(good, c.hidden_expected))
        assert not all(compare(bad, c.hidden_expected))

    await asyncio.gather(*(check(s) for s in range(3)))


def test_sql_boundary_mistakes_are_caught():
    """Using > instead of >=, or grouping by name, must fail for every seed."""
    import sqlite3

    for seed in range(40):
        c = engine.builtin_challenge("SQL", seed)
        for old, new in ((">=", ">"), ("GROUP BY c.id, c.name", "GROUP BY c.name")):
            wrong, same = c.reference.replace(old, new), True
            for data, want in zip(c.hidden_inputs, c.hidden_expected, strict=True):
                db = sqlite3.connect(":memory:")
                db.executescript(data)
                same &= [list(r) for r in db.execute(wrong)] == want
            if new == ">":
                assert not same, seed


def test_challenges_differ_between_attempts():
    tasks = {engine.builtin_challenge("SQL", s).task for s in range(20)}
    assert len(tasks) > 5


def test_extraction_rules():
    found = engine.extract_function(MY_CODE, "python")
    assert found.name == "area"
    assert found.source.startswith("import math")
    for bad in (
        MY_CODE.replace("import math", "import requests").replace("math.floor", "requests.get"),
        "def tiny(x):\n    return x\n",
        "def broken(:\n",
    ):
        with pytest.raises(engine.ExtractionError):
            engine.extract_function(bad, "python")


def test_zero_ai_code_detector_penalty():
    # The score depends on hidden tests and the defence only.
    assert engine.score(4, 4, True) == 100
    assert engine.score(4, 4, False) == 80
    assert engine.score(2, 4, True) == 60
    assert engine.score.__code__.co_varnames == ("tests_passed", "tests_total", "defense_complete")


def test_bulk_commit_asks_for_a_challenge_and_never_rejects():
    one = engine.commit_coherence([{"timestamp": "2026-01-01T10:00:00+00:00"}])
    assert one == {"commits": 1, "active_days": 1, "requires_challenge": True}


async def test_unsafe_mode_refuses_student_code(monkeypatch):
    monkeypatch.setattr(get_settings(), "sandbox_mode", "local_isolated")
    with pytest.raises(SandboxUnavailable):
        await run("def f(x): return x", [[1]])
    monkeypatch.setenv("MY_SECRET", "x")
    code = "import os\ndef f(x): return 'MY_SECRET' in os.environ"
    assert await run_code("python", code, "f", [[1]], trusted=True) == [{"value": False}]


async def solve(client, admin, skill, telemetry=None, **start):
    """Play a challenge through as a student who edits the code correctly."""
    started = await client.post("/verify/ast/start", json={"skill": skill} | start)
    assert started.status_code == 200, started.text
    body = started.json()
    assert "reference" not in started.text and "hidden" not in started.text
    row = await admin.get(VerificationChallenge, UUID(body["id"]))
    code = row.spec_json["reference"]
    sent = {"challenge_id": body["id"], "code": code, "telemetry": telemetry}
    defending = (await client.post("/verify/ast/submit", json=sent)).json()
    assert defending["status"] == "DEFENDING", defending
    word = max(engine._WORD.findall(defending["defense"]["text"]), key=len)
    answer = {"challenge_id": body["id"], "answer": GOOD_ANSWER.format(word=word)}
    return (await client.post("/verify/ast/defend", json=answer)).json()


async def test_student_closed_loop(login, admin):
    """Rahul: ineligible -> verifies SQL -> credential -> eligible."""
    rahul = await login("rahul.sharma@vppcoe.example")
    wrong = (await rahul.post("/verify/ast/start", json={"skill": "SQL"})).json()
    failed = await rahul.post(
        "/verify/ast/submit", json={"challenge_id": wrong["id"], "code": "SELECT 1"}
    )
    assert failed.json()["status"] == "IN_PROGRESS"
    assert not any(t["passed"] for t in failed.json()["tests"])

    done = await solve(rahul, admin, "SQL")
    assert done["status"] == "PASSED"
    assert done["skill_result"]["state"] == "VERIFIED"
    credential = done["skill_result"]["credential"]
    assert "Rahul" not in json.dumps(credential)

    drives = (await rahul.get("/students/me/recourse")).json()["drives"]
    assert next(d for d in drives if d["company_name"] == "FinStack Systems")["eligible"]

    check = (await rahul.post("/credentials/verify", json={"credential": credential})).json()
    assert check == {"valid": True, "signature_valid": True, "active": True, "expired": False}
    edited = json.loads(json.dumps(credential))
    edited["credentialSubject"]["achievement"]["name"] = "Docker"
    check = (await rahul.post("/credentials/verify", json={"credential": edited})).json()
    assert check["valid"] is False

    tpo = await login("tpo@vppcoe.example")
    cid = credential["id"].removeprefix("urn:uuid:")
    revoked = await tpo.post(f"/tpo/credentials/{cid}/revoke", json={"note": "Test revocation"})
    assert revoked.status_code == 200
    check = (await rahul.post("/credentials/verify", json={"credential": credential})).json()
    assert (check["valid"], check["signature_valid"]) == (False, True)
    drives = (await rahul.get("/students/me/recourse")).json()["drives"]
    assert not next(d for d in drives if d["company_name"] == "FinStack Systems")["eligible"]


async def unverified(admin, skill, state="CLAIMED", skip=0):
    """(email, student id) of a seeded student with the skill in the given state."""
    query = (
        select(User.email, Student.id)
        .join(Student, Student.user_id == User.id)
        .join(StudentSkill, StudentSkill.student_id == Student.id)
        .where(
            StudentSkill.skill_id == uid("skill", skill),
            StudentSkill.state == state,
            Student.tenant_id == uid("A"),
            User.email.like("student%"),
        )
        .order_by(StudentSkill.id)
        .offset(skip)
        .limit(1)
    )
    return (await admin.execute(query)).one()


async def test_paste_burst_flags_for_review_but_never_changes_the_result(login, admin):
    email, _ = await unverified(admin, "Python")
    client = await login(email)
    before = set(await admin.scalars(select(HitlProposal.id)))
    done = await solve(client, admin, "Python", {"typed": 0, "pasted": 5000})
    assert done["status"] == "PASSED"
    assert done["skill_result"]["evidence_score"] == 100
    new = [p for p in await admin.scalars(select(HitlProposal)) if p.id not in before]
    assert [p.agent_name for p in new] == ["AST_REVIEW_FLAG"]


async def test_own_code_challenge_and_expired_delta_check(login, admin):
    email, _ = await unverified(admin, "Python", "EXPIRED")
    client = await login(email)
    body = {"skill": "Python", "source_code": MY_CODE, "samples": [[[1, 2], 2], [[3, -1], 1]]}
    started = (await client.post("/verify/ast/start", json=body)).json()
    assert started["is_delta_check"] is True
    row = await admin.get(VerificationChallenge, UUID(started["id"]))
    (_, _, null_case, skip_case) = row.spec_json["hidden_inputs"]
    on_null, on_skip = row.spec_json["hidden_expected"][2:]
    assert null_case[0] is None
    code = row.starter_code.replace(
        "    total = 0\n",
        f"    if shape is None:\n        return {on_null}\n"
        f"    if shape == {skip_case[0]!r}:\n        return {on_skip}\n    total = 0\n",
    )
    out = await client.post(
        "/verify/ast/submit", json={"challenge_id": started["id"], "code": code}
    )
    assert out.json()["status"] == "DEFENDING"


async def test_server_owns_the_clock(login, admin_engine, admin):
    email, _ = await unverified(admin, "Python", skip=1)
    client = await login(email)
    cid = (await client.post("/verify/ast/start", json={"skill": "Python"})).json()["id"]
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE verification_challenges SET deadline_at = now() - interval '1 second'"
                " WHERE id = :i"
            ),
            {"i": cid},
        )
    late = await client.post("/verify/ast/submit", json={"challenge_id": cid, "code": "x"})
    assert late.json()["status"] == "EXPIRED"
    fresh = (await client.post("/verify/ast/start", json={"skill": "Python"})).json()
    assert fresh["id"] != cid


async def test_skipping_the_defence_verifies_nothing(login, admin):
    email, student_id = await unverified(admin, "Python", skip=2)
    client = await login(email)
    started = (await client.post("/verify/ast/start", json={"skill": "Python"})).json()
    early = {"challenge_id": started["id"], "answer": GOOD_ANSWER.format(word="event")}
    assert (await client.post("/verify/ast/defend", json=early)).status_code == 409
    state = select(StudentSkill.state).where(
        StudentSkill.student_id == student_id, StudentSkill.skill_id == uid("skill", "Python")
    )
    assert await admin.scalar(state) == "CLAIMED"
