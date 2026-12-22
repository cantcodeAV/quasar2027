"""Demo question bank: aptitude, coding and interview questions for mock drives."""

import random
from typing import Any

SQL = [
    ("Which clause filters groups after aggregation?", "HAVING", "WHERE", "ORDER BY", "LIMIT"),
    ("Which join keeps unmatched rows from the left table?", "LEFT JOIN", "INNER JOIN",
     "CROSS JOIN", "SELF JOIN"),
    ("What does COUNT(column) ignore?", "NULL values", "Duplicates", "Zeroes", "Negative numbers"),
    ("Which keyword removes duplicate rows from a result?", "DISTINCT", "UNIQUE", "GROUP", "ONLY"),
    ("What is NULL = NULL in SQL?", "Unknown", "True", "False", "An error"),
    ("Which isolation problem reads uncommitted data?", "Dirty read", "Phantom read", "Lost update",
     "Deadlock"),
    ("Which index type suits range queries best?", "B-tree", "Hash", "Bitmap only", "None"),
    ("Which statement undoes an open transaction?", "ROLLBACK", "REVERT", "UNDO", "DROP"),
    ("A table in 2NF has no...", "partial dependencies", "foreign keys", "NULL values", "indexes"),
    ("Which function returns the row position without gaps or ties?", "ROW_NUMBER()", "RANK()",
     "DENSE_RANK()", "COUNT()"),
    ("Which clause runs first logically?", "FROM", "SELECT", "ORDER BY", "HAVING"),
    ("What does a primary key guarantee?", "Unique and not null", "Sorted storage",
     "Faster inserts", "Automatic numbering"),
    ("UNION differs from UNION ALL because it...", "removes duplicates", "sorts by key",
     "keeps NULLs only", "joins columns"),
    ("Which operator matches a text pattern?", "LIKE", "IN", "BETWEEN", "EXISTS"),
]  # fmt: skip
CS = [
    ("Average lookup time in a hash table is...", "O(1)", "O(n)", "O(log n)", "O(n log n)"),
    ("Which structure is last-in, first-out?", "Stack", "Queue", "Heap", "Graph"),
    ("Binary search needs the data to be...", "sorted", "unique", "numeric", "linked"),
    ("Which HTTP status means 'not found'?", "404", "401", "500", "302"),
    ("Which HTTP method should be idempotent?", "PUT", "POST", "CONNECT", "None of these"),
    ("Processes differ from threads because they have...", "separate memory", "no stack",
     "no identifiers", "shared registers"),
    ("Which protocol guarantees ordered delivery?", "TCP", "UDP", "IP", "ICMP"),
    ("Worst-case time of quicksort is...", "O(n^2)", "O(n)", "O(log n)", "O(1)"),
    ("What does a mutex provide?", "Mutual exclusion", "Encryption", "Paging", "Routing"),
    ("Which traversal of a binary search tree gives sorted order?", "In-order", "Pre-order",
     "Post-order", "Level-order"),
    ("Overriding a parent method is an example of...", "polymorphism", "encapsulation",
     "compilation", "recursion"),
    ("DNS turns a domain name into...", "an IP address", "a MAC address", "a port",
     "a certificate"),
    ("Which structure does breadth-first search use?", "Queue", "Stack", "Heap", "Trie"),
    ("What causes a stack overflow most often?", "Unbounded recursion", "Large files",
     "Slow disks", "Many threads"),
]  # fmt: skip


def _mcq(topic: str, prompt: str, answer: Any, wrong: list[Any], rng: random.Random) -> dict:
    distinct = dict.fromkeys([str(answer), *map(str, wrong)])
    if isinstance(answer, int):  # generated wrong answers can coincide, so top them up
        distinct |= dict.fromkeys(str(answer + n) for n in (7, 9, 11))
    options = list(distinct)[:4]
    if len(options) != 4:
        raise ValueError(f"Needs four different options: {prompt}")
    rng.shuffle(options)
    return {
        "kind": "APTITUDE", "topic": topic, "prompt": prompt, "options_json": options,
        "answer_json": {"correct": options.index(str(answer))},
    }  # fmt: skip


def _quant(rng: random.Random) -> list[dict]:
    out = []
    for i in range(7):
        price, off = 200 * (i + 3), 5 * (i + 2)
        cost = price * (100 - off) // 100
        out.append(
            _mcq(
                "Quant",
                f"A Rs {price} item is sold at {off}% off. What is the price in Rs?",
                cost,
                [cost + 20, cost - 30, price - off],
                rng,
            )
        )
        speed, hours = 12 * (i + 3), i + 2
        out.append(
            _mcq(
                "Quant",
                f"A train covers {speed * hours} km in {hours} hours. What is its speed in km/h?",
                speed,
                [speed + 6, speed - 4, speed * 2],
                rng,
            )
        )
        a, b = i + 3, 2 * i + 6
        together = a * b / (a + b)
        out.append(
            _mcq(
                "Quant",
                f"A finishes a job in {a} days and B in {b}. How many days do they need together?",
                f"{together:g}",
                [f"{together + 1:g}", f"{(a + b) / 2:g}", f"{together + 2:g}"],
                rng,
            )
        )
        mean, n = 20 + 3 * i, 5 + i
        out.append(
            _mcq(
                "Quant",
                f"The mean of {n} numbers is {mean}. One number, {mean + n - 1}, "
                "is removed. What is the new mean?",
                mean - 1,
                [mean, mean + 1, mean - 2],
                rng,
            )
        )
    return out  # fmt: skip


def _logical(rng: random.Random) -> list[dict]:
    out = []
    for i in range(7):
        start, step = i + 2, i + 3
        series = [start + step * k for k in range(4)]
        out.append(
            _mcq(
                "Logical",
                f"What comes next: {', '.join(map(str, series))}?",
                start + 4 * step,
                [start + 4 * step + 1, start + 5 * step, series[-1] + 1],
                rng,
            )
        )
        series = [(i + 1) * 2**k for k in range(4)]
        out.append(
            _mcq(
                "Logical",
                f"What comes next: {', '.join(map(str, series))}?",
                series[-1] * 2,
                [series[-1] + 2, series[-1] * 3, series[-1] + series[1]],
                rng,
            )
        )
        word = ["CODE", "DATA", "LOOP", "NODE", "TREE", "HEAP", "BYTE"][i]
        shift = i % 3 + 1
        code = "".join(chr((ord(c) - 65 + shift) % 26 + 65) for c in word)
        wrong = ["".join(chr((ord(c) - 65 + s) % 26 + 65) for c in word) for s in (4, 5, 25)]
        out.append(
            _mcq(
                "Logical",
                f"If each letter moves {shift} forward, {word} becomes...",
                code,
                wrong,
                rng,
            )
        )
        left, right = i + 5, i + 9
        total = left + right - 1
        out.append(
            _mcq(
                "Logical",
                f"Meera is {left}th from the left and {right}th from the right "
                "in a row. How many people are in it?",
                total,
                [total + 1, total + 2, total - 1],
                rng,
            )
        )
    return out  # fmt: skip


CODING = [
    ("Quant", "Write `running_total(values)`. Return a list where each item is the sum so far.",
     "running_total", "def running_total(values):\n    return []\n",
     [[[1, 2, 3]], [[]], [[-1, 1, -1]], [[5]], [[0, 0, 7]]],
     [[1, 3, 6], [], [-1, 0, -1], [5], [0, 0, 7]]),
    ("CS Basics", "Write `is_balanced(text)`. Return True if (), [] and {} are correctly nested. "
     "Ignore other characters.",
     "is_balanced", "def is_balanced(text):\n    return False\n",
     [["(a[b]{c})"], ["(]"], [""], ["(("], ["}{"]], [True, False, True, False, False]),
    ("CS Basics", "Write `first_unique(text)`. Return the first character that appears once, "
     "or None.",
     "first_unique", "def first_unique(text):\n    return None\n",
     [["swiss"], ["aabb"], [""], ["z"], ["abca"]], ["w", None, None, "z", "b"]),
    ("Logical", "Write `merge_ranges(ranges)`. Merge overlapping or touching [start, end] ranges "
     "and return them sorted.",
     "merge_ranges", "def merge_ranges(ranges):\n    return ranges\n",
     [[[[1, 3], [2, 5]]], [[]], [[[5, 6], [1, 2]]], [[[1, 9], [2, 3]]], [[[1, 2], [2, 4]]]],
     [[[1, 5]], [], [[1, 2], [5, 6]], [[1, 9]], [[1, 4]]]),
]  # fmt: skip

# Each idea is a list of accepted word stems; the first names the idea in feedback.
INTERVIEW = [
    ("SQL", "A report query has become slow. How do you find the cause and fix it?",
     [["explain", "plan"], ["index"], ["join"], ["measure", "time", "benchmark"], ["row", "scan"]]),
    ("SQL", "When would you use a transaction? Give an example.",
     [["atomic", "all or nothing"], ["rollback", "undo"], ["commit"], ["consisten"],
      ["payment", "transfer", "order", "booking"]]),
    ("REST APIs", "How would you design an endpoint that lists thousands of records?",
     [["pag", "cursor", "limit"], ["filter", "search"], ["status", "error"], ["index", "cache"],
      ["valid"]]),
    ("REST APIs", "How do you keep an API secure?",
     [["auth", "token"], ["permission", "role", "access"], ["valid"], ["https", "encrypt", "tls"],
      ["rate", "limit", "log"]]),
    ("Docker", "What does a container give you that a virtual machine does not?",
     [["kernel", "host"], ["image"], ["light", "small", "fast"], ["isolat"], ["port", "deploy"]]),
    ("Algorithms", "How do you decide between a list, a set and a dictionary?",
     [["lookup", "search"], ["order"], ["unique", "duplicate"], ["key", "map"],
      ["complexity", "o(1)", "constant", "time"]]),
    ("CS Basics", "Describe a bug you found hard to fix and how you solved it.",
     [["reproduc", "repeat"], ["log", "debug", "trace"], ["cause", "reason"], ["test"],
      ["prevent", "learn"]]),
    ("CS Basics", "Tell me about a time your team disagreed. What did you do?",
     [["listen", "understand"], ["option", "compar", "trade"], ["decid", "agree"], ["data", "fact"],
      ["result", "outcome", "learn"]]),
]  # fmt: skip


def questions() -> list[dict]:
    rng = random.Random(2027)
    out = _quant(rng) + _logical(rng)
    out += [_mcq("SQL", q, a, list(w), rng) for q, a, *w in SQL]
    out += [_mcq("CS Basics", q, a, list(w), rng) for q, a, *w in CS]
    out += [
        {
            "kind": "CODING", "topic": topic, "prompt": prompt, "options_json": [],
            "answer_json": {
                "entry": entry, "starter": starter, "inputs": inputs, "expected": expected,
            },
        }
        for topic, prompt, entry, starter, inputs, expected in CODING
    ]  # fmt: skip
    out += [
        {
            "kind": "INTERVIEW", "topic": topic, "prompt": prompt, "options_json": [],
            "answer_json": {"ideas": ideas},
        }
        for topic, prompt, ideas in INTERVIEW
    ]  # fmt: skip
    return out
