"""StudyPilot core learning loop, as a small FastAPI app.

Goal -> short plan -> lesson in the student's language (English term beside each technical word) -> quiz graded on the
server -> a plan that adapts to the mistakes. Nothing is stored on the server except open quizzes' answer keys, in memory.
"""
import os
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import ai, learning, notes as course_notes, prompts
from .guard import clean_notes
from .schemas import (
    AdaptRequest,
    Answer,
    AskRequest,
    GradeRequest,
    Lesson,
    LessonRequest,
    Plan,
    PlanRequest,
    Quiz,
    QuizRequest,
    SpeakRequest,
    check_script,
)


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
app.add_middleware(GZipMiddleware, minimum_size=500)  # Odia text shrinks a lot, and students pay for data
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


@app.get("/sw.js")
def service_worker():
    # Served from the root so it may cache the page itself, which is what makes saved lessons open offline.
    return FileResponse(STATIC / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/api/status")
def status():
    return {"demo_mode": ai.demo_mode(), "prompt_version": prompts.PROMPT_VERSION}


@app.post("/api/notes")
def upload_notes(file: UploadFile):
    data = file.file.read(course_notes.MAX_BYTES + 1)
    try:
        text, how = _run(lambda: course_notes.read_file(data, file.content_type or ""))
    except course_notes.BadFile as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    text, _ = clean_notes(text)
    if not text:
        raise HTTPException(status_code=400, detail="No text was found in that file.")
    cut = text[: course_notes.MAX_CHARS]
    return {"notes": cut, "pages": len(course_notes.pages(cut)), "read_by": how, "truncated": len(cut) < len(text)}


@app.post("/api/plan", response_model=Plan)
def make_plan(req: PlanRequest):
    notes = course_notes.focus(clean_notes(req.notes)[0], req.goal)
    return _run(lambda: ai.generate("plan", prompts.system(req.learner), prompts.plan(req.goal, req.learner, notes), Plan,
                                    check=lambda p: check_script(req.learner.language, *(t.title + " " + t.why for t in p.topics))))


@app.post("/api/lesson", response_model=Lesson)
def make_lesson(req: LessonRequest):
    notes = course_notes.focus(clean_notes(req.notes)[0], " ".join([req.topic.title, *req.topic.concepts]))
    prompt = prompts.lesson(req.topic.title, req.topic.concepts, req.goal, req.depth, notes)
    lesson = _run(lambda: ai.generate(
        "lesson", prompts.system(req.learner), prompt, Lesson,
        check=lambda l: check_script(req.learner.language, *(s.heading + " " + s.body for s in l.sections), l.worked_example,
                                     l.common_mistake, *l.objectives, *(g.term + " " + g.meaning for g in l.glossary)),
    ))
    known = course_notes.pages(notes) if notes else {}
    for s in lesson.sections:
        if s.page not in known:
            s.page = None  # never show a page number the notes don't have
    return lesson


NOT_IN_NOTES = {
    "en": "Your notes don't answer this.",
    "hi": "आपके नोट्स में इसका उत्तर नहीं है।",
    "or": "ଆପଣଙ୍କ ନୋଟ୍‌ରେ ଏହାର ଉତ୍ତର ନାହିଁ।",
}


@app.post("/api/ask", response_model=Answer)
def ask(req: AskRequest):
    """Answers only from the student's notes. A quote that isn't really in them is dropped; with none left, no answer."""
    notes = course_notes.focus(clean_notes(req.notes)[0], req.question)
    language = req.learner.language
    ans = _run(lambda: ai.generate(
        "ask", prompts.system(req.learner), prompts.ask(clean_notes(req.question)[0], notes), Answer,
        check=lambda a: check_script(language, a.answer) if a.grounded else None,
    ))
    quotes = []
    for q in ans.quotes:
        page = course_notes.find_quote(notes, q.text)
        if page is not None:
            quotes.append(q.model_copy(update={"page": page}))
    if not (ans.grounded and ans.answer and quotes):
        return Answer(grounded=False, answer=NOT_IN_NOTES[language])
    return Answer(grounded=True, answer=ans.answer, quotes=quotes)


@app.post("/api/speak")
def speak(req: SpeakRequest):
    return Response(_run(lambda: ai.speak(req.text)), media_type="audio/mpeg")


@app.post("/api/quiz")
def make_quiz(req: QuizRequest):
    prompt = prompts.quiz(req.topic.title, req.topic.concepts, learning.lesson_text(req.lesson))
    quiz = _run(lambda: ai.generate("quiz", prompts.system(req.learner), prompt, Quiz,
                                    check=lambda q: check_script(req.learner.language, *(" ".join([x.question, *x.options, x.explanation]) for x in q.questions))))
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
