"""StudyPilot core learning loop, as a small FastAPI app.

Goal -> short plan -> lesson in the student's language (English term beside each technical word) -> quiz graded on the
server -> a plan that adapts to the mistakes. Nothing is stored on the server except open quizzes' answer keys, in memory.
"""
import os
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import ai, learning, prompts
from .guard import clean_notes
from .schemas import AdaptRequest, GradeRequest, Lesson, LessonRequest, Plan, PlanRequest, Quiz, QuizRequest


def _load_env() -> None:
    env = Path(__file__).resolve().parent.parent / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()

app = FastAPI(title="StudyPilot · GHCI 2027 prototype", version=prompts.PROMPT_VERSION)
STATIC = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# quiz_id -> (created_at, questions). Answer keys never go to the browser.
_QUIZZES: dict[str, tuple[float, list]] = {}
_QUIZ_TTL = 2 * 60 * 60


def _run(fn):
    try:
        return fn()
    except ai.AIError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/status")
def status():
    return {"demo_mode": ai.demo_mode(), "prompt_version": prompts.PROMPT_VERSION}


@app.post("/api/plan", response_model=Plan)
def make_plan(req: PlanRequest):
    notes, _ = clean_notes(req.notes)
    return _run(lambda: ai.generate("plan", prompts.system(req.learner), prompts.plan(req.goal, req.learner, notes), Plan))


@app.post("/api/lesson", response_model=Lesson)
def make_lesson(req: LessonRequest):
    notes, _ = clean_notes(req.notes)
    prompt = prompts.lesson(req.topic.title, req.topic.concepts, req.goal, req.depth, notes)
    return _run(lambda: ai.generate("lesson", prompts.system(req.learner), prompt, Lesson))


@app.post("/api/quiz")
def make_quiz(req: QuizRequest):
    prompt = prompts.quiz(req.topic.title, req.topic.concepts, learning.lesson_text(req.lesson))
    quiz = _run(lambda: ai.generate("quiz", prompts.system(req.learner), prompt, Quiz))
    now = time.time()
    for k in [k for k, (t, _) in _QUIZZES.items() if now - t > _QUIZ_TTL]:
        _QUIZZES.pop(k, None)
    quiz_id = uuid.uuid4().hex
    _QUIZZES[quiz_id] = (now, quiz.questions)
    return {
        "quiz_id": quiz_id,
        "questions": [{"id": q.id, "concept": q.concept, "question": q.question, "options": q.options} for q in quiz.questions],
    }


@app.post("/api/grade")
def grade(req: GradeRequest):
    entry = _QUIZZES.pop(req.quiz_id, None)
    if not entry:
        raise HTTPException(status_code=404, detail="That quiz has expired. Start the quiz again.")
    return learning.grade(entry[1], req.answers)


@app.post("/api/adapt")
def adapt(req: AdaptRequest):
    try:
        plan, changes = learning.adapt(req.plan, req.topic_id, req.missed_concepts, req.score)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"plan": plan.model_dump(), "changes": changes}
