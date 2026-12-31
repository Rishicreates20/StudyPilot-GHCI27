"""Gemini client. Calls the REST API directly, asks for JSON, and checks every reply against a schema.

With DEMO_MODE=1 (or no key) it returns sample content instead, so the flow can be tried and tested without a key.
"""
import json
import os
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from . import demo

T = TypeVar("T", bound=BaseModel)

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class AIError(RuntimeError):
    pass


def demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "0") == "1" or not os.getenv("GEMINI_API_KEY")


def _strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rsplit("```", 1)[0]
    return t.strip()


def generate(kind: str, system: str, prompt: str, schema: type[T], timeout: float = 60.0) -> T:
    """Ask Gemini for JSON matching `schema`. Retries once with the validation error if the first reply doesn't fit."""
    if demo_mode():
        return schema.model_validate(demo.sample(kind, prompt))

    key = os.environ["GEMINI_API_KEY"]
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    last_error = ""
    for _ in range(2):
        if last_error:
            body["contents"].append({"role": "user", "parts": [{"text": f"Your last reply didn't match the schema: {last_error[:500]}. Reply again with valid JSON only."}]})
        try:
            r = httpx.post(API.format(model=model), json=body, headers={"x-goog-api-key": key}, timeout=timeout)
        except httpx.HTTPError as e:
            raise AIError(f"Couldn't reach Gemini: {e.__class__.__name__}") from e
        if r.status_code != 200:
            raise AIError(f"Gemini answered {r.status_code}: {r.text[:300]}")
        try:
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return schema.model_validate(json.loads(_strip_fences(text)))
        except (KeyError, IndexError, json.JSONDecodeError, ValidationError) as e:
            last_error = str(e)
    raise AIError("Gemini's reply didn't match the expected shape twice in a row")
