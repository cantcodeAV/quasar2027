"""Fork-and-mutate challenges: extract a function, change its requirements, grade the edit.

Scoring uses hidden-test results and whether the student explained their own line. Nothing here
tries to detect AI-written code, and nothing here can lower a score because of it.
"""

import ast
import builtins
import difflib
import random
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language, Node, Parser

CHALLENGE_MINUTES, DELTA_MINUTES, DEFENSE_SECONDS, DEFENSE_GRACE = 10, 5, 60, 5
MAX_SUBMISSIONS = 5
MIN_LINES, MAX_LINES = 10, 50
SAFE_IMPORTS = {
    "bisect", "collections", "datetime", "functools", "heapq", "itertools", "json", "math", "re",
    "statistics", "string", "typing",
}  # fmt: skip
# Which language a skill can be proved in. Anything else goes through faculty co-sign.
SKILL_LANGUAGE = {
    "SQL": "sql", "Python": "python", "Data Structures": "python",
    "REST APIs": "python", "JavaScript": "javascript",
}  # fmt: skip


@dataclass(frozen=True)
class Challenge:
    language: str
    entry: str
    task: str
    starter: str
    sample_inputs: list[Any]
    sample_expected: list[Any]
    hidden_inputs: list[Any]
    hidden_expected: list[Any]
    reference: str | None = None  # built-in challenges only

    def spec(self) -> dict[str, Any]:
        return {
            "entry": self.entry,
            "sample_inputs": self.sample_inputs,
            "sample_expected": self.sample_expected,
            "hidden_inputs": self.hidden_inputs,
            "hidden_expected": self.hidden_expected,
            "reference": self.reference,
        }


# --- extraction ------------------------------------------------------------------------------


class ExtractionError(ValueError):
    pass


@dataclass(frozen=True)
class Extracted:
    name: str
    source: str
    line: int


def _identifiers(node: Node) -> set[str]:
    found, stack = set(), [node]
    while stack:
        n = stack.pop()
        if n.type in ("identifier", "shorthand_property_identifier"):
            parent = n.parent
            if not (parent.type == "attribute" and parent.child_by_field_name("attribute") == n):
                found.add(n.text.decode())
        stack.extend(n.children)
    return found


def _top_level_names(node: Node, language: str) -> tuple[set[str], str | None]:
    """Names a module-level statement introduces, and the module if it is an import."""
    if language == "python" and node.type in ("import_statement", "import_from_statement"):
        parsed = ast.parse(node.text.decode()).body[0]
        names = {(a.asname or a.name).split(".")[0] for a in parsed.names}
        module = parsed.module if isinstance(parsed, ast.ImportFrom) else parsed.names[0].name
        multiple = isinstance(parsed, ast.Import) and len(parsed.names) > 1
        return names, "" if multiple or not module else module.split(".")[0]
    if node.type in ("import_statement",):
        return _identifiers(node), ""
    name = node.child_by_field_name("name")
    if name:
        return {name.text.decode()}, None
    return _identifiers(node), None


def extract_function(source: str, language: str) -> Extracted:
    """Pick the longest self-contained 10-50 line top-level function."""
    grammar = tree_sitter_javascript if language == "javascript" else tree_sitter_python
    root = Parser(Language(grammar.language())).parse(source.encode()).root_node
    if root.has_error:
        raise ExtractionError("The file has a syntax error, so it could not be parsed")
    kind = "function_declaration" if language == "javascript" else "function_definition"

    functions, others = [], []
    for node in root.children:
        inner = node
        if node.type == "export_statement":
            inner = node.child_by_field_name("declaration") or node
        (functions if inner.type == kind else others).append(inner)
    module_level = [(*_top_level_names(n, language), n) for n in others]

    best: Extracted | None = None
    size = 0
    for node in functions:
        lines = node.end_point[0] - node.start_point[0] + 1
        text = node.text.decode()
        name = node.child_by_field_name("name").text.decode()
        if not MIN_LINES <= lines <= MAX_LINES or text.startswith("async") or "yield" in text:
            continue
        used = _identifiers(node) - {name}
        siblings = {f.child_by_field_name("name").text.decode() for f in functions} - {name}
        if used & siblings:
            continue
        prelude, self_contained = [], True
        for names, module, statement in module_level:
            if used & names:
                if module in SAFE_IMPORTS:
                    prelude.append(statement.text.decode())
                else:
                    self_contained = False
        if self_contained and lines > size:
            header = "\n".join(prelude) + "\n\n" if prelude else ""
            best, size = Extracted(name, header + text, node.start_point[0] + 1), lines
    if best is None:
        raise ExtractionError(
            f"No self-contained function of {MIN_LINES}-{MAX_LINES} lines was found. "
            "Use the artifact walkthrough for projects with heavy dependencies"
        )
    return best


def upload_challenge(
    found: Extracted, language: str, samples: list[list[Any]], baseline: list[Any], seed: int
) -> Challenge:
    """Mutate the student's own function. `baseline` is what it returns today on `samples`."""
    rng = random.Random(seed)
    on_null, on_skip = rng.randint(1000, 9999), rng.randint(-9999, -1000)
    marker = f"SKIP-{rng.randint(100, 999)}"
    null = "null" if language == "javascript" else "None"
    tail = samples[0][1:]
    return Challenge(
        language=language,
        entry=found.name,
        starter=found.source,
        task=(
            f"This is `{found.name}` from your own code. Change it so that:\n"
            f"1. If the first argument is {null}, it returns {on_null}.\n"
            f'2. If the first argument is the text "{marker}", it returns {on_skip}.\n'
            "3. Every other input behaves exactly as before."
        ),
        sample_inputs=[samples[0]],
        sample_expected=[baseline[0]],
        hidden_inputs=[samples[0], samples[1], [None, *tail], [marker, *tail]],
        hidden_expected=[baseline[0], baseline[1], on_null, on_skip],
    )


# --- built-in challenges ---------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, amount INTEGER, status TEXT);
"""


def _sql_dataset(rng: random.Random, city: str, minimum: int, amount: int, variant: str) -> str:
    rows = [_SCHEMA]
    if variant != "empty":
        cities = [city, city, city, "Nagpur", "Nashik"]
        order = 0
        for cid in range(1, 9):
            # Two customers share a name, so grouping by name alone gives a wrong answer.
            name = "Asha" if cid in (1, 2) else f"Customer {cid}"
            rows.append(
                f"INSERT INTO customers VALUES ({cid}, '{name}', '{cities[cid % len(cities)]}');"
            )
            for _ in range(rng.randint(0, minimum + 3)):
                order += 1
                value = rng.randint(amount // 4, amount)
                if variant == "nulls" and rng.random() < 0.4:
                    value = "NULL"
                status = rng.choice(["PAID", "PAID", "PAID", "REFUNDED"])
                rows.append(f"INSERT INTO orders VALUES ({order}, {cid}, {value}, '{status}');")
        # Lands exactly on both limits, so an off-by-one comparison fails.
        rows.append(f"INSERT INTO customers VALUES (50, 'Boundary', '{city}');")
        share = amount // minimum
        values = [share] * (minimum - 1) + [amount - share * (minimum - 1)]
        for i, value in enumerate(values):
            rows.append(f"INSERT INTO orders VALUES ({900 + i}, 50, {value}, 'PAID');")
    return "\n".join(rows)


def _sql_challenge(rng: random.Random) -> Challenge:
    city = rng.choice(["Mumbai", "Pune", "Thane"])
    minimum, amount = rng.choice([2, 3]), rng.choice([600, 900, 1200])
    starter = (
        "SELECT c.name, SUM(o.amount) AS total\n"
        "FROM customers c\n"
        "JOIN orders o ON o.customer_id = c.id\n"
        "GROUP BY c.name\n"
        "ORDER BY total DESC;"
    )
    reference = (
        "SELECT c.name, SUM(o.amount) AS total\n"
        "FROM customers c\n"
        "JOIN orders o ON o.customer_id = c.id\n"
        f"WHERE c.city = '{city}' AND o.status = 'PAID'\n"
        "GROUP BY c.id, c.name\n"
        f"HAVING COUNT(o.amount) >= {minimum} AND SUM(o.amount) >= {amount}\n"
        "ORDER BY total DESC, c.id;"
    )
    data = [
        _sql_dataset(rng, city, minimum, amount, v) for v in ("plain", "nulls", "plain", "empty")
    ]
    sample = _sql_dataset(rng, city, minimum, amount, "plain")

    def answer(script: str) -> list[list[Any]]:
        with sqlite3.connect(":memory:") as db:
            db.executescript(script)
            return [list(r) for r in db.execute(reference)]

    return Challenge(
        language="sql",
        entry="query",
        starter=starter,
        reference=reference,
        task=(
            "Tables: customers(id, name, city) and orders(id, customer_id, amount, status).\n"
            "The starter query totals every order. Change it to return name and total for "
            "customers where all of these hold:\n"
            f"1. The customer is in {city}.\n"
            "2. Only orders with status PAID count.\n"
            f"3. They have at least {minimum} such orders. Orders with no amount do not count.\n"
            f"4. Their total is at least {amount}.\n"
            "Two customers can share a name; keep them separate. "
            "Sort by total, highest first, then by customer id."
        ),
        sample_inputs=[sample],
        sample_expected=[answer(sample)],
        hidden_inputs=data,
        hidden_expected=[answer(d) for d in data],
    )


_DEDUPE = '''def unique_events(events):
    """Return events in order, without repeats."""
    seen = set()
    result = []
    for event in events:
        key = event
        if key in seen:
            continue
        seen.add(key)
        result.append(event)
    return result'''

_WINDOW = '''def best_window(values, size):
    """Largest sum of `size` neighbouring values."""
    total = sum(values[:size])
    best = total
    for i in range(size, len(values)):
        total += values[i]
        total -= values[i - size]
        if total > best:
            best = total
    return best'''

_PAGE = '''def paginate(items, page, size):
    """Return one page of items, as a list endpoint would."""
    start = (page - 1) * size
    end = start + size
    data = items[start:end]
    return {
        "data": data,
        "page": page,
        "size": size,
        "total": len(items),
    }'''


def _function_challenge(skill: str, rng: random.Random) -> Challenge:
    if skill == "Data Structures":
        fallback = rng.randint(-99, -10)
        starter, entry = _WINDOW, "best_window"
        reference = _WINDOW.replace(
            "    total = sum",
            "    values = [v for v in values if v is not None]\n"
            f"    if size <= 0 or size > len(values):\n        return {fallback}\n    total = sum",
        )
        rules = [
            "Missing values (None) are dropped before anything else.",
            f"If size is zero or negative, or larger than the list, return {fallback}.",
            "It must still make a single pass over the list.",
        ]
        numbers = [rng.randint(-9, 9) for _ in range(8)]
        samples = [[numbers, 3]]
        hidden = [[numbers, 2], [[4, None, 5, None, -2], 2], [[1, 2], 3], [[-5, -1, -7], 1]]
    elif skill == "REST APIs":
        cap = rng.choice([3, 4, 5])
        starter, entry = _PAGE, "paginate"
        reference = _PAGE.replace(
            "    start =",
            f"    page = max(page, 1)\n    size = min(max(size, 1), {cap})\n    start =",
        ).replace(
            '"total": len(items),',
            '"total": len(items),\n        "next": page + 1 if end < len(items) else None,',
        )
        rules = [
            "A page below 1 is treated as page 1.",
            f"size is limited to between 1 and {cap}.",
            'Add a "next" field: the next page number, or None on the last page.',
        ]
        items = list(range(rng.randint(8, 12)))
        samples = [[items, 1, 2]]
        hidden = [[items, 2, 2], [items, 0, 99], [items[:cap], 1, cap], [[], -4, 0]]
    else:
        limit = rng.choice([3, 4])
        starter, entry = _DEDUPE, "unique_events"
        reference = _DEDUPE.replace(
            "        key = event\n",
            "        if event is None:\n            continue\n        key = event.lower()\n",
        ).replace(
            "        result.append(event)\n",
            f"        result.append(event)\n"
            f"        if len(result) == {limit}:\n            break\n",
        )
        rules = [
            "None entries are skipped.",
            "Repeats are matched ignoring upper and lower case; keep the first spelling seen.",
            f"Stop after {limit} unique events.",
        ]
        samples = [[["login", "login", "view"]]]
        hidden = [
            [["Login", "login", "VIEW", "view"]],
            [[None, "a", None, "A"]],
            [["a", "b", "c", "d", "e", "f"]],
            [[]],
        ]
    scope: dict[str, Any] = {}
    exec(reference, scope)  # built-in code from this file, never student input
    listed = "\n".join(f"{i}. {rule}" for i, rule in enumerate(rules, 1))
    return Challenge(
        language="python",
        entry=entry,
        starter=starter,
        reference=reference,
        task=f"Change `{entry}` so that:\n{listed}",
        sample_inputs=samples,
        sample_expected=[scope[entry](*a) for a in samples],
        hidden_inputs=hidden,
        hidden_expected=[scope[entry](*a) for a in hidden],
    )


def builtin_challenge(skill: str, seed: int) -> Challenge:
    rng = random.Random(seed)
    if skill == "SQL":
        return _sql_challenge(rng)
    if SKILL_LANGUAGE.get(skill) != "python":
        raise ValueError(f"There is no built-in {skill} challenge")
    return _function_challenge(skill, rng)


# --- defence and scoring ---------------------------------------------------------------------

_WORD = re.compile(r"[A-Za-z_]\w*")
_NOISE = set(dir(builtins)) | set("if for in not and or is return else def as on by".split())


def defense_question(original: str, code: str, seed: int) -> dict[str, Any]:
    """Ask about one line the student added or changed."""
    lines = code.splitlines()
    changed = []
    matcher = difflib.SequenceMatcher(None, original.splitlines(), lines, autojunk=False)
    for tag, _, _, start, end in matcher.get_opcodes():
        if tag != "equal":
            changed += range(start, end)
    useful = [i for i in changed if len(_WORD.findall(lines[i])) >= 2]
    fallback = [i for i, line in enumerate(lines) if _WORD.search(line)] or [0]
    index = random.Random(seed).choice(useful or changed or fallback)
    text = lines[index].strip() if lines else ""
    return {
        "line": index + 1,
        "text": text,
        "question": f"Line {index + 1} is `{text}`. What does it do, and what would go wrong "
        "without it?",
    }


def defense_is_complete(question: dict[str, Any], answer: str) -> bool:
    """Complete means a real sentence that refers to the line. Style is never judged."""
    words = [w.lower() for w in _WORD.findall(answer)]
    if len(words) < 12 or len(set(words)) < 8:
        return False
    names = {w.lower() for w in _WORD.findall(question["text"])}
    names = {n for n in names if n not in _NOISE and len(n) > 1} or names
    return bool(names & set(words)) or not names


def score(tests_passed: int, tests_total: int, defense_complete: bool) -> int:
    """80% hidden tests, 20% micro-defence. There are no other inputs."""
    return round(80 * tests_passed / tests_total) + (20 if defense_complete else 0)


def paste_burst(typed: int, pasted: int) -> bool:
    """Worth a human look; never affects the score or result."""
    return pasted >= 200 and pasted >= 4 * max(typed, 1)


def commit_coherence(commits: list[dict[str, Any]]) -> dict[str, Any]:
    """Describe commit history. A bulk dump means 'needs a challenge', never a rejection."""
    if not commits:
        return {"commits": 0, "active_days": 0, "requires_challenge": True}
    times = [datetime.fromisoformat(c["timestamp"]) for c in commits]
    days = len({t.date() for t in times})
    return {
        "commits": len(commits),
        "active_days": days,
        "requires_challenge": len(commits) == 1 or days == 1,
    }
