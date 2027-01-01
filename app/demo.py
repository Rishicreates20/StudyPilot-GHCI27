"""Content for DEMO_MODE. No AI runs: this lets anyone try the flow, and lets the tests run, without a key.

Odia and Hindi use replies that Gemini really wrote for this app from the sample chapter, kept in saved/. Two things in
them were edited: the plan is cut to its first three topics, and each quiz explanation is a sentence copied from the
lesson. The Hindi Simpler lesson came from a smaller Gemini model.
English uses short hand-written samples.
"""
import json
import re
from pathlib import Path

from .prompts import DEPTH_HINT

SAVED = Path(__file__).parent / "saved"
COMMON = set("what which when where why how who the and are was does did can for from with this that there between difference many much mean explain define tell about give".split())

NOTE = "Sample content (demo mode, no AI)."


def _ask(prompt: str) -> dict:
    """No AI: picks the sentence of the notes that shares the most words with the question."""
    question = prompt.split("<question>")[1].split("</question>")[0]
    words = {w for w in re.findall(r"\w+", question.lower()) if len(w) > 2} - COMMON
    best, page, found = 0, 1, None
    for line in prompt.split("<notes>")[-1].split("</notes>")[0].splitlines():
        if mark := re.match(r"\[p\.(\d+)\]", line):
            page = int(mark[1])
            continue
        for sentence in re.split(r"(?<=\.)\s+", line):
            score = len(words & set(re.findall(r"\w+", sentence.lower())))
            if score > best:
                best, found = score, {"text": sentence, "page": page}
    if not found:
        return {"grounded": False}
    return {"grounded": True, "answer": f"{NOTE} {found['text']}", "quotes": [found]}


class NotSaved(ValueError):
    pass


def _saved(language: str) -> dict:
    return json.loads((SAVED / f"{language}.json").read_text(encoding="utf-8"))


def _saved_reply(kind: str, prompt: str, language: str) -> dict:
    saved = _saved(language)
    if kind in ("plan", "quiz"):
        return saved[kind]
    if kind == "lesson":
        first, asked = saved["plan"]["topics"][0], prompt.split("(part of the goal", 1)[0]
        if not any(name in asked for name in [first["title"], *first["concepts"]]):
            raise NotSaved("This demo has only the first lesson saved. Add a Gemini key to open the other topics.")
        depth = next((d for d, hint in DEPTH_HINT.items() if hint in prompt), "standard")
        if depth not in saved["lessons"]:
            have = " or ".join(d.capitalize() for d in saved["lessons"])
            raise NotSaved(f"This demo has no saved lesson at this depth. Choose {have}, or add a Gemini key.")
        return saved["lessons"][depth]
    question = prompt.split("<question>")[1].split("</question>")[0].lower()
    answer = next((a for word, a in saved["ask"].items() if word in question), None)
    if answer and answer["quotes"][0]["text"] in prompt:
        return answer
    return _ask(prompt)


def voice(text: str) -> bytes:
    """The saved Gemini voice, for the one part of a saved lesson it was recorded for."""
    for language in ("or", "hi"):
        if _saved(language)["lessons"]["standard"]["sections"][0]["body"] in text:
            return (SAVED / f"{language}.mp3").read_bytes()
    raise NotSaved("The demo has a saved AI voice only for the first part of the Standard lesson.")


def sample(kind: str, prompt: str, system: str = "") -> dict:
    language = next((code for code, name in (("or", "Odia"), ("hi", "Hindi")) if f"sentence in {name}." in system), None)
    if language:
        return _saved_reply(kind, prompt, language)
    if kind == "plan":
        return {
            "title": "Basic geometry for first-year engineering",
            "topics": [
                {"id": "t1", "title": "Points, lines, segments and rays", "why": "Every drawing and proof starts here.", "concepts": ["point", "line segment", "ray"]},
                {"id": "t2", "title": "Angles and how to measure them", "why": "Angles describe how lines meet.", "concepts": ["angle", "degree"]},
                {"id": "t3", "title": "Types of angles", "why": "Naming angles makes problems quicker to read.", "concepts": ["acute angle", "obtuse angle", "right angle"]},
            ],
        }
    if kind == "lesson":
        return {
            "title": "Points, lines, segments and rays",
            "objectives": ["Say what a point is", "Tell a line, a line segment and a ray apart"],
            "sections": [
                {"heading": "ବିନ୍ଦୁ (Point)", "body": f"{NOTE} A point marks a position. It has no length, width or thickness."},
                {"heading": "ରେଖା (Line) and ରେଖାଖଣ୍ଡ (Line Segment)", "body": "A line goes on forever in both directions. A line segment has two end points."},
                {"heading": "ରଶ୍ମି (Ray)", "body": "A ray has one end point and goes on forever in the other direction."},
            ],
            "worked_example": "A torch beam starts at the torch and goes on: it is a ray. The edge of a ruler, from 0 to 15 cm, is a line segment.",
            "common_mistake": "Calling a ray a line segment: a ray has only one end point.",
            "glossary": [
                {"term": "ବିନ୍ଦୁ", "english": "Point", "meaning": "A position with no size."},
                {"term": "ରେଖା", "english": "Line", "meaning": "Goes on forever both ways."},
                {"term": "ରେଖାଖଣ୍ଡ", "english": "Line Segment", "meaning": "Part of a line with two end points."},
                {"term": "ରଶ୍ମି", "english": "Ray", "meaning": "Starts at one point and goes on one way."},
            ],
        }
    if kind == "quiz":
        return {
            "questions": [
                {"id": "q1", "concept": "point", "question": "What does a point have?", "options": ["Length", "Width", "Only a position", "Thickness"], "answer_index": 2, "explanation": "A point marks a position and has no size."},
                {"id": "q2", "concept": "line segment", "question": "How many end points does a line segment have?", "options": ["None", "One", "Two", "Three"], "answer_index": 2, "explanation": "A line segment is the part of a line between two end points."},
                {"id": "q3", "concept": "ray", "question": "A torch beam is best described as a…", "options": ["Ray", "Line segment", "Point", "Line"], "answer_index": 0, "explanation": "It starts at the torch and goes on in one direction."},
                {"id": "q4", "concept": "ray", "question": "How many end points does a ray have?", "options": ["Two", "One", "None", "Four"], "answer_index": 1, "explanation": "A ray has one end point."},
            ]
        }
    if kind == "ask":
        return _ask(prompt)
    raise ValueError(f"No sample for {kind}")
