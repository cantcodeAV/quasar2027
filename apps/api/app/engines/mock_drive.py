"""Three-round mock drive: 30 aptitude questions, 2 coding tasks and 5 interview prompts."""

import random
import re
from collections import Counter, defaultdict
from typing import Any

from app.engines.counterfactual import learning_path
from app.engines.sandbox import compare, run_code

APTITUDE_COUNT, CODING_COUNT, INTERVIEW_COUNT = 30, 2, 5
CODING_MARKS, INTERVIEW_MARKS = 10, 10
DURATION_MINUTES = 30 + 2 * 10 + 10
WEAK_BELOW = 0.6
# Rubric entries are word stems so that "paging" and "pagination" both match. Shown as words.
_LABELS = {
    "auth": "sign-in checks", "consisten": "consistency", "decid": "how you decided",
    "explain": "the query plan", "isolat": "isolation", "light": "size and speed",
    "pag": "paging", "reproduc": "reproducing it", "valid": "input validation",
}  # fmt: skip


def _drill(revise: str, practise: str, prove: str) -> list[dict[str, str]]:
    names = ("Learn", "Practise", "Prove")
    return [{"step": n, "detail": d} for n, d in zip(names, (revise, practise, prove), strict=True)]


_DRILLS = {
    "Quant": _drill(
        "Revise percentages, averages, speed and work-rate problems.",
        "Solve 20 timed problems and write down why each wrong answer was wrong.",
        "Take another mock drive and compare your Quant score.",
    ),
    "Logical": _drill(
        "Revise number series, letter codes and ordering problems.",
        "Solve 20 timed problems, saying the rule aloud before you answer.",
        "Take another mock drive and compare your Logical score.",
    ),
    "CS Basics": _drill(
        "Revise data structures, networking and operating-system basics.",
        "Implement a stack, a queue and a hash map, each with tests.",
        "Verify Data Structures in the sandbox with your own code.",
    ),
}


def draw(bank: list[Any], seed: int, topics: list[str]) -> dict[str, list[Any]]:
    """Random unique questions; interview prompts matching the playbook's topics come first."""
    rng = random.Random(seed)
    by_kind = defaultdict(list)
    for question in bank:
        by_kind[question.kind].append(question)
    aptitude = rng.sample(by_kind["APTITUDE"], APTITUDE_COUNT)
    coding = rng.sample(by_kind["CODING"], CODING_COUNT)
    interview = by_kind["INTERVIEW"]
    rng.shuffle(interview)
    interview.sort(key=lambda q: q.topic not in topics)
    return {"aptitude": aptitude, "coding": coding, "interview": interview[:INTERVIEW_COUNT]}


def grade_aptitude(
    questions: list[Any], answers: dict[str, int]
) -> tuple[int, list[dict[str, Any]]]:
    total, right = Counter(), Counter()
    for q in questions:
        total[q.topic] += 1
        right[q.topic] += answers.get(str(q.id)) == q.answer_json["correct"]
    topics = [
        {"topic": t, "correct": right[t], "total": n, "lost": n - right[t]}
        for t, n in sorted(total.items())
    ]
    return sum(right.values()), topics


async def grade_coding(
    questions: list[Any], code: dict[str, str]
) -> tuple[int, list[dict[str, Any]]]:
    results = []
    for q in questions:
        source, spec = code.get(str(q.id), ""), q.answer_json
        passed = 0
        if source.strip():
            outcome = await run_code("python", source, spec["entry"], spec["inputs"])
            passed = sum(compare(outcome, spec["expected"]))
        results.append(
            {
                "question_id": str(q.id),
                "topic": q.topic,
                "passed": passed,
                "total": len(spec["inputs"]),
                "marks": round(CODING_MARKS * passed / len(spec["inputs"])),
            }
        )
    return sum(r["marks"] for r in results), results


def grade_interview(
    questions: list[Any], answers: dict[str, str]
) -> tuple[int, list[dict[str, Any]]]:
    """Two marks per rubric idea covered. The rubric is officer-reviewed; no LLM is involved."""
    results = []
    for q in questions:
        text = answers.get(str(q.id), "").lower()
        long_enough = len(re.findall(r"\w+", text)) >= 15
        ideas = q.answer_json["ideas"]
        covered = [i[0] for i in ideas if any(re.search(rf"\b{re.escape(w)}", text) for w in i)]
        results.append(
            {
                "question_id": str(q.id),
                "topic": q.topic,
                "marks": round(INTERVIEW_MARKS * len(covered) / len(ideas)) if long_enough else 0,
                "missed": [_LABELS.get(i[0], i[0]) for i in ideas if i[0] not in covered],
            }
        )
    return sum(r["marks"] for r in results), results


def weak_topics(aptitude: list[dict[str, Any]], *rounds: list[dict[str, Any]]) -> list[str]:
    earned, possible = Counter(), Counter()
    for t in aptitude:
        earned[t["topic"]] += t["correct"]
        possible[t["topic"]] += t["total"]
    for results in rounds:
        for r in results:
            earned[r["topic"]] += r["marks"] / 10 * 3  # weigh one task like three questions
            possible[r["topic"]] += 3
    share = {t: earned[t] / possible[t] for t in possible}
    return sorted((t for t in share if share[t] < WEAK_BELOW), key=lambda t: share[t])


def paths(topics: list[str]) -> list[dict[str, Any]]:
    return [{"topic": t, "steps": _DRILLS.get(t) or learning_path(t)} for t in topics[:3]]
