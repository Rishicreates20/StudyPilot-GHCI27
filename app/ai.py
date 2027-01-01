"""Gemini client. Calls the REST API directly, asks for JSON, and checks every reply against a schema.

With DEMO_MODE=1 (or no key) it returns saved sample content instead, so the flow can be tried and tested without a key.
"""
import base64
import io
import json
import os
import time
import wave
from collections.abc import Callable
from typing import TypeVar

import httpx
import lameenc
from pydantic import BaseModel

from . import demo

T = TypeVar("T", bound=BaseModel)

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class AIError(RuntimeError):
    pass


def demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "0") == "1" or not os.getenv("GEMINI_API_KEY")


def text_model() -> str:
    return os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"


def _thinking(model: str) -> dict:
    """A little thinking: enough for correct lessons and answers, without a long wait. Gemini 2 models don't take a level."""
    if model.startswith("gemini-2"):
        return {}
    return {"thinkingConfig": {"thinkingLevel": os.getenv("GEMINI_THINKING") or "low"}}


def _post(model: str, body: dict, timeout: float) -> dict:
    for attempt in range(2):
        try:
            r = httpx.post(API.format(model=model), json=body, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, timeout=timeout)
        except httpx.HTTPError as e:
            raise AIError(f"Couldn't reach Gemini: {e.__class__.__name__}") from e
        if r.status_code not in (500, 503) or attempt:
            break
        time.sleep(2)  # a short overload at Gemini's end usually clears
    if r.status_code in (429, 500, 503):
        raise AIError("Gemini is busy right now. Wait a minute and try again.")
    if r.status_code != 200:
        raise AIError(f"Gemini answered {r.status_code}: {r.text[:300]}")
    return r.json()


def _text(reply: dict) -> str:
    return "".join(p.get("text", "") for p in reply["candidates"][0]["content"]["parts"])


def _strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rsplit("```", 1)[0]
    return t.strip()


def generate(kind: str, system: str, prompt: str, schema: type[T], timeout: float = 60.0,
             check: Callable[[T], None] | None = None) -> T:
    """Ask Gemini for JSON matching `schema`. `check` may raise ValueError for anything a schema can't express.
    Retries once with the validation error if the first reply doesn't fit."""
    if demo_mode():
        try:
            return schema.model_validate(demo.sample(kind, prompt, system))
        except demo.NotSaved as e:
            raise AIError(str(e)) from e

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4, **_thinking(text_model())},
    }
    last_error = last_text = ""
    for _ in range(2):
        if last_error:
            if last_text:
                body["contents"].append({"role": "model", "parts": [{"text": last_text}]})
            body["contents"].append({"role": "user", "parts": [{"text": f"Your last reply didn't match the schema: {last_error[:500]}. Reply again with valid JSON only."}]})
        reply = _post(text_model(), body, timeout)
        try:
            last_text = ""
            last_text = _text(reply)
            data = schema.model_validate(json.loads(_strip_fences(last_text)))
            if check:
                check(data)
            return data
        except (KeyError, IndexError, ValueError) as e:  # bad JSON and schema errors are ValueErrors
            last_error = str(e)
    raise AIError("Gemini's reply didn't match the expected shape twice in a row")


def read_scan(data: bytes, mime_type: str, instruction: str) -> str:
    """Text of a scanned PDF or a photo of a page."""
    if demo_mode():
        raise AIError("Reading a scan or photo needs AI, so it doesn't work in demo mode. A PDF with selectable text does.")
    reply = _post(text_model(), {
        "contents": [{"role": "user", "parts": [
            {"inlineData": {"mimeType": mime_type, "data": base64.b64encode(data).decode()}}, {"text": instruction}]}],
        "generationConfig": {"temperature": 0},
    }, timeout=120)
    try:
        text = _text(reply)
    except (KeyError, IndexError) as e:
        raise AIError("Gemini couldn't read that file") from e
    if not text.strip():
        raise AIError("Gemini found no text in that file")
    return text


def speak(text: str) -> bytes:
    """The text read aloud, as a small MP3. Gemini works out the language from the text."""
    if demo_mode():
        try:
            return demo.voice(text)
        except demo.NotSaved as e:
            raise AIError(str(e)) from e
    reply = _post(os.getenv("GEMINI_TTS_MODEL") or "gemini-3.8-flash-lite-tts", {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}},
    }, timeout=120)
    try:
        audio = base64.b64decode(reply["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    except (KeyError, IndexError) as e:
        raise AIError("Gemini sent no audio") from e
    return _mp3(audio)


def _mp3(audio: bytes) -> bytes:
    """Gemini sends uncompressed audio, about 3 MB a minute. 32 kbps speech is about 0.24 MB."""
    rate = 24000
    if audio[:4] == b"RIFF":
        with wave.open(io.BytesIO(audio)) as w:
            rate, audio = w.getframerate(), w.readframes(w.getnframes())
    enc = lameenc.Encoder()
    enc.silence()
    enc.set_bit_rate(32)
    enc.set_in_sample_rate(rate)
    enc.set_channels(1)
    enc.set_quality(5)
    return bytes(enc.encode(audio) + enc.flush())
