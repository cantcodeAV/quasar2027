"""LangGraph agents. Each graph is analyse -> propose, and only ever *returns* proposals.

They receive plain data, not a database session, so they cannot change live records. The caller
stores the result as PENDING `hitl_proposals`; a T&P officer decides (see `engines/hitl.py`).
"""

import re
from datetime import date, datetime, timedelta
from typing import Any, TypedDict
from zoneinfo import ZoneInfo

from langgraph.graph import END, START, StateGraph

from app.engines.llm import reword

IST = ZoneInfo("Asia/Kolkata")
MIN_DEMAND, MIN_GAP = 0.30, 0.20


class State(TypedDict, total=False):
    inputs: dict[str, Any]
    findings: list[dict[str, Any]]
    proposals: list[dict[str, Any]]


def _graph(analyse, propose):
    graph = StateGraph(State)
    graph.add_node("analyse", analyse)
    graph.add_node("propose", propose)
    graph.add_edge(START, "analyse")
    graph.add_edge("analyse", "propose")
    graph.add_edge("propose", END)
    return graph.compile()


# --- industry gap profiler -------------------------------------------------------------------


def skill_gaps(jobs: list[list[str]], verified: dict[str, int], cohort: int) -> list[dict]:
    names = sorted({skill for job in jobs for skill in job})
    rows = [
        {
            "skill": n,
            "demand": sum(n in job for job in jobs) / len(jobs),
            "supply": verified.get(n, 0) / cohort if cohort else 0.0,
        }
        for n in names
    ]
    return sorted(rows, key=lambda r: r["supply"] - r["demand"])


def _find_gaps(state: State) -> State:
    data = state["inputs"]
    gaps = skill_gaps(data["jobs"], data["verified"], data["cohort"]) if data["jobs"] else []
    return {
        "findings": [
            g for g in gaps if g["demand"] >= MIN_DEMAND and g["demand"] - g["supply"] >= MIN_GAP
        ]
    }


async def _propose_bootcamps(state: State) -> State:
    out = []
    for g in state["findings"]:
        text = (
            f"{g['demand']:.0%} of job descriptions ask for {g['skill']}; "
            f"{g['supply']:.0%} of the batch is verified."
        )
        out.append(
            {
                "agent_name": "INDUSTRY_GAP_PROFILER",
                "proposal_type": "SCHEDULE_BOOTCAMP",
                "title": f"Schedule Pre-Season {g['skill']} Bootcamp (CSE & IT)",
                "rationale": await reword("Explain this skill gap to a placement officer.", text),
                "payload_json": {"skill": g["skill"], "branches": ["CSE", "IT"]},
            }
        )
    return {"proposals": out}


# --- drive auto-allocator --------------------------------------------------------------------

_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_WORDY = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3})[a-z]*\.?,?\s+(\d{4})\b")
SLOT_HOURS = 4


def parse_dates(message: str, today: date) -> list[date]:
    """Future dates mentioned in a recruiter's message, in the order given."""
    found = []
    for m in _ISO.finditer(message):
        found.append((m.start(), int(m[1]), int(m[2]), int(m[3])))
    for m in _WORDY.finditer(message):
        if m[2].lower() in _MONTHS:
            found.append((m.start(), int(m[3]), _MONTHS[m[2].lower()], int(m[1])))
    out = []
    for _, y, mo, d in sorted(found):
        try:
            day = date(y, mo, d)
        except ValueError:
            continue
        if day > today and day not in out:
            out.append(day)
    return out


def _find_slots(state: State) -> State:
    data = state["inputs"]
    days = parse_dates(data["message"], data["today"])
    named = bool(days)
    # With no usable date in the message, look at the next four weeks of weekdays.
    days = days or [data["today"] + timedelta(days=n) for n in range(7, 35)]
    free = []
    for day in days:
        if day.weekday() == 6:
            continue
        for hour in (10, 14):
            start = datetime(day.year, day.month, day.day, hour, tzinfo=IST)
            end = start + timedelta(hours=SLOT_HOURS)
            if all(end <= s or start >= e for s, e in data["busy"]):
                free.append({"start": start.isoformat(), "end": end.isoformat(), "asked": named})
                break
    return {"findings": free[:3]}


async def _propose_slot(state: State) -> State:
    if not state["findings"]:
        return {"proposals": []}
    data, best = state["inputs"], state["findings"][0]
    when = datetime.fromisoformat(best["start"])
    why = "a date the recruiter offered" if best["asked"] else "the next free weekday"
    return {
        "proposals": [
            {
                "agent_name": "DRIVE_AUTO_ALLOCATOR",
                "proposal_type": "ALLOCATE_DRIVE",
                "title": f"Hold {when:%d %b %Y, %H:%M} for {data['company_name']}",
                "rationale": f"This is {why}, and no other drive overlaps the four-hour slot.",
                "payload_json": {
                    "company_name": data["company_name"],
                    "role_title": data["role_title"],
                    "offer_tier": data["offer_tier"],
                    "ctc_lpa": data["ctc_lpa"],
                    "slot_start": best["start"],
                    "slot_end": best["end"],
                    "alternatives": state["findings"][1:],
                },
            }
        ]
    }


# --- company playbook builder ----------------------------------------------------------------


def _find_topics(state: State) -> State:
    out = []
    for book in state["inputs"]["playbooks"]:
        counts: dict[str, int] = {}
        for topic in book["feedback_topics"]:
            counts[topic] = counts.get(topic, 0) + 1
        new = [t for t in sorted(counts, key=lambda t: (-counts[t], t)) if t not in book["topics"]]
        if new:
            out.append(book | {"new": new[:3], "responses": book["responses"]})
    return {"findings": out}


async def _propose_topics(state: State) -> State:
    return {
        "proposals": [
            {
                "agent_name": "COMPANY_PLAYBOOK_BUILDER",
                "proposal_type": "UPDATE_PLAYBOOK",
                "title": f"Add {', '.join(f['new'])} to the {f['company_name']} playbook",
                "rationale": f"Raised as gaps in {f['responses']} recruiter feedback record(s).",
                "payload_json": {"playbook_id": f["id"], "add_topics": f["new"]},
            }
            for f in state["findings"]
        ]
    }


industry_gap_profiler = _graph(_find_gaps, _propose_bootcamps)
drive_auto_allocator = _graph(_find_slots, _propose_slot)
company_playbook_builder = _graph(_find_topics, _propose_topics)


async def run_agent(agent, inputs: dict[str, Any]) -> list[dict[str, Any]]:
    return (await agent.ainvoke({"inputs": inputs}))["proposals"]
