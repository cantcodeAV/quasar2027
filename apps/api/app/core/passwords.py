"""Password hashing with scrypt, and a small brake on password guessing."""

import asyncio
import base64
import hashlib
import hmac
import secrets
import time

# 16 MB per hash. OWASP's scrypt settings for this memory size.
_N, _R, _P = 2**14, 8, 5
_WINDOW_SECONDS, _MAX_FAILURES, _MAX_KEYS = 15 * 60, 5, 10_000
_failures: dict[str, list[float]] = {}  # per server process; a restart clears it
_gate = asyncio.Semaphore(4)  # a burst of sign-ins must not use up the server's memory


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=2**26, dklen=32)


def _hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, _N, _R, _P)
    salt64, digest64 = (base64.b64encode(part).decode() for part in (salt, digest))
    return f"scrypt${_N}${_R}${_P}${salt64}${digest64}"


_DUMMY = _hash(secrets.token_hex(16))


def _matches(password: str, stored: str | None) -> bool:
    # Without a stored hash the same work is done, so timing does not reveal who has an account.
    _, n, r, p, salt, digest = (stored or _DUMMY).split("$")
    found = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p))
    return hmac.compare_digest(found, base64.b64decode(digest)) and stored is not None


async def hash_password(password: str) -> str:
    async with _gate:
        return await asyncio.to_thread(_hash, password)


async def password_matches(password: str, stored: str | None) -> bool:
    async with _gate:
        return await asyncio.to_thread(_matches, password, stored)


def _recent(key: str) -> list[float]:
    since = time.monotonic() - _WINDOW_SECONDS
    return [t for t in _failures.get(key, []) if t > since]


def too_many_failures(email: str) -> bool:
    return len(_recent(email.lower())) >= _MAX_FAILURES


def record_failure(email: str) -> None:
    key = email.lower()
    if key not in _failures and len(_failures) >= _MAX_KEYS:
        _failures.pop(next(iter(_failures)))
    _failures[key] = [*_recent(key), time.monotonic()]


def clear_failures(email: str) -> None:
    _failures.pop(email.lower(), None)
