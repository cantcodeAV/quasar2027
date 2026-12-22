import time

import pytest

from app.engines.counterfactual import STRUCTURAL, recourse, skill_unlocks
from app.engines.eligibility import RuleError, decide, validate_rule
from app.engines.simulator import axis_fairness, fairness, simulate
from app.scripts.seed_demo import uid

FACTS = {
    "id": 1, "name": "T", "cgpa": 7.4, "active_backlogs": 0, "branch": "CSE", "gender": "MALE",
    "category": "OPEN", "graduation_year": 2027, "leetcode_solved": 200, "projects_count": 5,
    "verified_skills": ["Python"], "current_offer_tier": "NONE", "current_ctc_lpa": 0.0,
    "offer_count": 0, "onboarded": True,
}  # fmt: skip
OPEN_RULE = {">=": [{"var": "cgpa"}, 0]}


def cgpa(value):
    return {">=": [{"var": "cgpa"}, value]}


def verified(skill):
    return {"in": [skill, {"var": "verified_skills"}]}


def policy(tier, ctc, allowed, most=2):
    return {
        "drive_tier": tier, "drive_ctc_lpa": ctc, "max_total_offers": most,
        "allow_upgrade_from_tiers": allowed, "min_ctc_upgrade_multiplier": 1.5,
    }  # fmt: skip


ANY = policy("DREAM", 12.0, ["NONE", "STANDARD"])


def holding(tier, ctc):
    return FACTS | {"current_offer_tier": tier, "current_ctc_lpa": ctc, "offer_count": 1}


async def test_rule_simulator_four_fifths_and_offer_tiers(login):
    tpo = await login("tpo@vppcoe.example")
    body = {
        "drive_id": str(uid("drive", "FinStack Systems")),
        "json_logic_rule": {"and": [cgpa(8.0), verified("SQL")]},
        "offer_policy": {"allow_upgrade_from_tiers": ["NONE", "STANDARD"]},
    }
    skewed = (await tpo.post("/eligibility/simulate", json=body)).json()
    assert skewed["four_fifths_pass"] is False
    assert skewed["four_fifths_ratio"] < 0.80
    assert skewed["fairness"]["status"] == "FAIL"
    # Recompute the ratio independently from the returned group counts.
    ratios = []
    for axis in skewed["fairness"]["axes"].values():
        rates = [g["qualified"] / g["total"] for g in axis["groups"] if g["total"] >= 5]
        ratios.append(min(rates) / max(rates))
    assert skewed["four_fifths_ratio"] == pytest.approx(min(ratios))
    assert skewed["qualified_count"] + skewed["excluded_count"] == skewed["total"] == 320

    body["json_logic_rule"]["and"][0] = cgpa(7.0)
    fair = (await tpo.post("/eligibility/simulate", json=body)).json()
    assert fair["four_fifths_pass"] is True
    assert fair["four_fifths_ratio"] >= 0.80

    standard = policy("STANDARD", 6.5, ["NONE"])
    blocked = decide(OPEN_RULE, standard, holding("SUPER_DREAM", 20.0))
    assert not blocked.eligible
    assert blocked.reasons == ["BLOCKED_BY_OFFER_POLICY: Already holds Super-Dream offer"]
    assert decide(OPEN_RULE, ANY, holding("STANDARD", 6.0)).eligible
    assert decide(OPEN_RULE, ANY, holding("STANDARD", 8.0)).eligible  # exactly 1.5x
    assert not decide(OPEN_RULE, ANY, holding("STANDARD", 8.01)).eligible
    assert not decide(OPEN_RULE, ANY, FACTS | {"offer_count": 2}).eligible


async def test_counterfactual_recourse_minimal_flips(login):
    rahul = await login("rahul.sharma@vppcoe.example")
    data = (await rahul.get("/students/me/recourse")).json()
    drive = next(d for d in data["drives"] if d["company_name"] == "FinStack Systems")
    assert drive["eligible"] is False
    assert [s["action"] for s in drive["steps"]] == ["Verify SQL"]
    step = drive["steps"][0]
    assert step["link"] == "/student/verify?skill=SQL"
    assert step["learning_path"]
    assert not {"branch", "gender", "category"} & {s["field"] for s in drive["steps"]}
    unlock = next(u for u in data["skill_unlocks"] if u["skill"] == "SQL")
    # SQL alone opens FinStack; QuantEdge also needs a higher CGPA.
    assert (unlock["unlocks"], unlock["needed_by"]) == (1, 2)


def test_applying_every_suggested_step_makes_the_student_eligible():
    facts = FACTS | {"cgpa": 6.4, "active_backlogs": 2, "projects_count": 1}
    rule = {
        "and": [
            cgpa(7.0), verified("SQL"), {"<=": [{"var": "active_backlogs"}, 0]},
            {">": [{"var": "projects_count"}, 2]},
        ]
    }  # fmt: skip
    out = recourse(decide(rule, ANY, facts), facts)
    assert [s["action"] for s in out["steps"]] == [
        "Raise CGPA by 0.60 in next semester",
        "Verify SQL",
        "Clear 2 active backlog(s)",
        "Add 2 project(s)",
    ]
    fixed = facts | {
        "cgpa": 7.0, "active_backlogs": 0, "projects_count": 3, "verified_skills": ["SQL"],
    }  # fmt: skip
    assert decide(rule, ANY, fixed).eligible


def test_branch_is_never_an_action():
    rule = {"in": [{"var": "branch"}, ["IT"]]}
    out = recourse(decide(rule, ANY, FACTS), FACTS)
    assert out["achievable"] is False
    assert out["steps"][0]["action"] == STRUCTURAL


def test_or_rule_reports_the_shorter_way_in():
    rule = {"or": [{"and": [cgpa(9), verified("SQL")]}, verified("Docker")]}
    assert decide(rule, ANY, FACTS).reasons == ["Verified Docker"]


def test_unlock_count_needs_the_skill_alone_to_be_enough():
    drives = [
        {"company_name": "A", "role_title": "r", "rule": verified("SQL"), "policy": ANY},
        {"company_name": "B", "role_title": "r", "policy": ANY,
         "rule": {"and": [verified("SQL"), cgpa(9)]}},
    ]  # fmt: skip
    assert skill_unlocks(drives, FACTS)[0]["unlocks"] == 1


@pytest.mark.parametrize(
    "rule",
    [
        {"==": [{"var": "gender"}, "MALE"]},
        {"in": [{"var": "category"}, ["OPEN"]]},
        {"and": []},
        {"and": [cgpa(7)], "or": [cgpa(7)]},
        {"cat": ["a", "b"]},
        {">=": [{"var": "cgpa"}, "7"]},
        {">=": [{"var": "cgpa"}, True]},
        {">=": [7, 7]},
        {"in": ["C", {"var": "branch"}]},
        [],
        None,
    ],
)
def test_unsafe_or_malformed_rules_are_refused(rule):
    with pytest.raises(RuleError):
        validate_rule(rule)


def test_deeply_nested_rule_is_refused():
    rule = cgpa(1)
    for _ in range(50):
        rule = {"and": [rule]}
    with pytest.raises(RuleError):
        validate_rule(rule)


def test_fairness_is_never_a_pass_without_enough_data():
    assert axis_fairness([("A", False)] * 9 + [("B", False)] * 9)["status"] == "NO_ONE_QUALIFIES"
    small = axis_fairness([("A", True)] * 9 + [("B", True)] * 4)
    assert (small["status"], small["ratio"]) == ("INSUFFICIENT_DATA", None)
    assert axis_fairness([("A", True)] * 5 + [("B", False)] * 5)["ratio"] == 0
    # Exactly 80% passes: 4 of 5 against 5 of 5.
    edge = axis_fairness([("A", True)] * 5 + [("B", True)] * 4 + [("B", False)])
    assert (edge["status"], edge["ratio"]) == ("PASS", 0.8)

    cohort = [FACTS | {"id": i, "gender": "MALE" if i % 2 else "FEMALE"} for i in range(20)]
    # One branch and one category only, so the overall result cannot be a pass.
    assert fairness(cohort, set(range(20)))["status"] == "INSUFFICIENT_DATA"
    assert simulate(cohort, cgpa(9), ANY)["four_fifths_pass"] is False


async def test_simulation_is_fast(login):
    from app.core.database import tenant_transaction
    from app.engines.facts import load_facts

    async with tenant_transaction(uid("A")) as s:
        await load_facts(s)  # warm the connection
        best = 1.0
        for _ in range(5):
            start = time.perf_counter()
            simulate(await load_facts(s), {"and": [cgpa(7), verified("SQL")]}, ANY)
            best = min(best, time.perf_counter() - start)
    assert best < 0.1


async def test_publish_flow_and_reason_for_failing_fairness(login):
    tpo = await login("tpo@vppcoe.example")
    drive = str(uid("drive", "CloudNova Labs"))
    body = {
        "drive_id": drive,
        "json_logic_rule": {"and": [cgpa(8.0), verified("SQL")]},
        "offer_policy": {},
    }
    assert (await tpo.post("/eligibility/draft", json=body)).status_code == 200
    detail = (await tpo.get(f"/drives/{drive}")).json()
    assert detail["draft_rule"]["version_tag"] == "draft"
    assert detail["active_rule"]["version_tag"] == "v1.0"  # a draft changes nothing live

    refused = await tpo.post("/eligibility/publish", json=body)
    assert refused.status_code == 422
    assert "written reason" in refused.json()["detail"]
    ok = await tpo.post("/eligibility/publish", json=body | {"reason": "Approved by the dean"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["version"]["version_tag"] == "v1.1"
    assert ok.json()["notified"] == ok.json()["simulation"]["qualified_count"]
    detail = (await tpo.get(f"/drives/{drive}")).json()
    assert detail["active_rule"]["version_tag"] == "v1.1"
    assert detail["draft_rule"] is None
    latest = (await tpo.get("/tpo/audit?limit=1")).json()["items"][0]
    assert latest["action_type"] == "RULE_PUBLISHED"
    assert latest["entry_hash"] == ok.json()["audit_hash"]


async def test_drive_slots_cannot_clash(login):
    tpo = await login("tpo@vppcoe.example")
    seeded = (await tpo.get("/drives")).json()[0]
    body = {
        "company_name": "X", "role_title": "Y", "offer_tier": "DREAM", "ctc_lpa": 10,
        "slot_start": seeded["slot_start"], "slot_end": seeded["slot_end"],
    }  # fmt: skip
    clash = await tpo.post("/drives", json=body)
    assert clash.status_code == 409
    past = body | {"slot_start": "2020-01-01T10:00:00Z", "slot_end": "2020-01-01T12:00:00Z"}
    assert (await tpo.post("/drives", json=past)).status_code == 422
