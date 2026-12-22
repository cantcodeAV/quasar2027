"""Optional wording help from an LLM. It never scores, decides or changes anything.

With MOCK_LLM=true, no key, or any failure, callers get their own deterministic text back.
"""

import logging

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)
_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


async def reword(instruction: str, fallback: str) -> str:
    """Send only aggregate or anonymous text: no names, contact details or student code."""
    settings = get_settings()
    if settings.mock_llm or not settings.gemini_api_key:
        return fallback
    prompt = f"{instruction}\nKeep every number exactly as given. Two sentences.\n\n{fallback}"
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(
                _URL.format(model=settings.gemini_model),
                headers={"x-goog-api-key": settings.gemini_api_key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            response.raise_for_status()
            text = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        log.warning("LLM unavailable, using deterministic text: %s", type(exc).__name__)
        return fallback
    return text or fallback
