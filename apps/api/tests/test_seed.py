"""The PS03 benchmark numbers must be true of the stored rows."""

from sqlalchemy import text

from app.scripts.seed_demo import main, uid

A = {"a": uid("A")}


async def scalar(admin, sql: str):
    return await admin.scalar(text(sql), A)


async def test_benchmark_aggregates(admin):
    checks = {
        "SELECT count(*) FROM students WHERE tenant_id = :a": 320,
        "SELECT count(*) FROM students WHERE tenant_id <> :a": 20,
        "SELECT count(*) FROM students WHERE tenant_id = :a AND at_risk_flag": 0,
        "SELECT count(*) FROM students WHERE tenant_id = :a AND readiness_score < 50": 45,
        "SELECT round(avg(readiness_score), 1) FROM students WHERE tenant_id = :a": 68,
        "SELECT count(*) FROM hitl_proposals WHERE status = 'PENDING'": 2,
        "SELECT count(*) FROM drives WHERE status = 'PUBLISHED'": 3,
        "SELECT avg((required_skills_json ? 'Docker')::int) FROM job_descriptions": 0.4,
    }
    for sql, expected in checks.items():
        assert float(await scalar(admin, sql)) == expected, sql

    docker = await scalar(
        admin,
        "SELECT count(*) FROM student_skills ss JOIN skills_catalog c ON c.id = ss.skill_id"
        " WHERE ss.tenant_id = :a AND c.name = 'Docker' AND state = 'VERIFIED'"
        " AND expires_at > now()",
    )
    weak_now = await scalar(
        admin,
        "SELECT count(*) FROM student_skills ss JOIN skills_catalog c ON c.id = ss.skill_id"
        " WHERE ss.tenant_id = :a AND c.name = 'SQL' AND confidence_score < 0.5",
    )
    assert (docker, weak_now) == (32, 80)
    rows = await admin.execute(
        text("SELECT label, 100.0 * weak_count / total_count FROM cohort_skill_snapshots")
    )
    assert {k: float(v) for k, v in rows} == {"PRE_WORKSHOP": 60, "POST_WORKSHOP": 25}


async def test_rahul_matches_the_blueprint(admin):
    rows = await admin.execute(
        text(
            "SELECT c.name, ss.state FROM student_skills ss"
            " JOIN skills_catalog c ON c.id = ss.skill_id WHERE ss.student_id = :s"
        ),
        {"s": uid("A", "student", 1)},
    )
    assert {name: state for name, state in rows} == {
        "Python": "VERIFIED",
        "REST APIs": "VERIFIED",
        "SQL": "EVIDENCE_LINKED",
        "Docker": "CLAIMED",
    }


async def test_seeding_twice_changes_nothing(admin):
    count = "SELECT count(*) FROM audit_log WHERE action_type = 'DEMO_SEEDED' AND :a IS NOT NULL"
    before = await scalar(admin, count.replace(":a", "CAST(:a AS uuid)"))
    await main()
    assert await scalar(admin, count.replace(":a", "CAST(:a AS uuid)")) == before == 2
