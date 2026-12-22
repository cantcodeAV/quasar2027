"""Runs untrusted student code.

The program only ever receives inputs. Expected answers stay in this process and are compared
here, so code that inspects its surroundings has nothing to find.
"""

import asyncio
import json
import os
import sys
import uuid
from typing import Any

from app.core.config import get_settings

TIMEOUT_SECONDS = 5
STARTUP_GRACE = 10
MAX_OUTPUT = 200_000

_PYTHON = r"""
import contextlib, copy, io, json, sys
job = json.load(sys.stdin)
out = []
def attempt(fn):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            out.append({"value": json.loads(json.dumps(fn()))})
    except BaseException as e:
        out.append({"error": f"{type(e).__name__}: {e}"[:300]})
if job["language"] == "sql":
    import sqlite3
    for data in job["inputs"]:
        db = sqlite3.connect(":memory:")
        db.executescript(data)
        attempt(lambda: [list(r) for r in db.execute(job["code"]).fetchmany(1000)])
else:
    scope = {"__name__": "submission"}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(job["code"], "submission.py", "exec"), scope)
        fn = scope[job["entry"]]
    except BaseException as e:
        out = [{"error": f"{type(e).__name__}: {e}"[:300]} for _ in job["inputs"]]
    else:
        for args in job["inputs"]:
            attempt(lambda: fn(*copy.deepcopy(args)))
sys.__stdout__.write(json.dumps(out))
"""
_NODE = r"""
const job = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let fn, bad;
console.log = console.error = console.info = console.warn = () => {};
try { fn = new Function(job.code + '\n;return ' + job.entry + ';')(); } catch (e) { bad = e; }
const out = job.inputs.map((args) => {
  try {
    if (bad) throw bad;
    const value = fn(...structuredClone(args));
    return { value: value === undefined ? null : JSON.parse(JSON.stringify(value)) };
  } catch (e) { return { error: String(e).slice(0, 300) }; }
});
process.stdout.write(JSON.stringify(out));
"""


class SandboxUnavailable(RuntimeError):
    """The sandbox cannot run this code safely. Never fall back to running it unprotected."""


def _docker_command(language: str, name: str) -> list[str]:
    settings = get_settings()
    if language == "javascript":
        image, program = settings.sandbox_node_image, ["node", "-e", _NODE]
    else:
        image, program = settings.sandbox_python_image, ["python", "-I", "-c", _PYTHON]
    return [
        "docker", "run", "--rm", "-i", "--name", name, "--pull", "missing",
        "--network", "none", "--read-only", "--user", "65534:65534",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", "128m", "--memory-swap", "128m", "--cpus", "1", "--pids-limit", "64",
        "--ulimit", "nofile=64:64", "--log-driver", "none",
        # env -i: official images set variables of their own, and code should see none.
        image, "env", "-i", "PATH=/usr/local/bin:/usr/bin:/bin",
        "timeout", "-s", "KILL", str(TIMEOUT_SECONDS), *program,
    ]  # fmt: skip


async def _communicate(process, payload: bytes, timeout: float) -> bytes:  # noqa: ASYNC109
    """Feed stdin and read stdout, keeping at most MAX_OUTPUT bytes in memory."""

    async def feed() -> None:
        try:
            process.stdin.write(payload)
            await process.stdin.drain()
            process.stdin.close()
        except (BrokenPipeError, ConnectionResetError):
            pass

    async def read() -> bytes:
        data = b""
        while chunk := await process.stdout.read(65536):
            data += chunk
            if len(data) > MAX_OUTPUT:
                raise ValueError("too much output")
        await process.wait()
        return data

    async with asyncio.timeout(timeout):
        _, data = await asyncio.gather(feed(), read())
    return data


async def run_code(
    language: str, code: str, entry: str, inputs: list[Any], *, trusted: bool = False
) -> list[dict[str, Any]]:
    """Return one {"value": ...} or {"error": ...} per input.

    `trusted` marks built-in reference code, the only thing `local_isolated` mode will run.
    """
    if get_settings().sandbox_mode != "docker" and not trusted:
        raise SandboxUnavailable(
            "Running your own code needs the Docker sandbox. Set SANDBOX_MODE=docker."
        )
    job = json.dumps({"language": language, "code": code, "entry": entry, "inputs": inputs})
    if get_settings().sandbox_mode == "docker":
        name = f"veriplace-sandbox-{uuid.uuid4().hex}"
        command, env, limit = _docker_command(language, name), None, TIMEOUT_SECONDS + STARTUP_GRACE
    else:
        name, limit = None, TIMEOUT_SECONDS
        command = (
            ["node", "-e", _NODE]
            if language == "javascript"
            else [sys.executable, "-I", "-c", _PYTHON]
        )
        # No inherited environment, so no secrets. Windows needs SystemRoot to start Python.
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "PATH") if k in os.environ}
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env=env,
        )
    except FileNotFoundError as exc:
        raise SandboxUnavailable("The code sandbox is not installed on the server.") from exc

    failure = "Stopped: time or memory limit reached"
    try:
        raw = await _communicate(process, job.encode(), limit)
    except (TimeoutError, ValueError):
        raw = b""
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
            if name:  # killing the client does not stop the container
                killer = await asyncio.create_subprocess_exec(
                    "docker", "kill", name,
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                )  # fmt: skip
                await killer.wait()
    if process.returncode == 125:  # docker itself failed: daemon down or image missing
        raise SandboxUnavailable("The code sandbox could not start. Is Docker running?")
    try:
        results = json.loads(raw)
        if isinstance(results, list) and len(results) == len(inputs):
            return [r if isinstance(r, dict) else {"error": "Invalid result"} for r in results]
    except ValueError:
        pass
    return [{"error": failure} for _ in inputs]


def compare(results: list[dict[str, Any]], expected: list[Any]) -> list[bool]:
    return [
        "value" in result and result["value"] == want
        for result, want in zip(results, expected, strict=True)
    ]
