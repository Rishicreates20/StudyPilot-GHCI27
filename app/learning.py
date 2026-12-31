"""The parts that must be exact, so they run in code and not in the model: grading, mastery bands and adapting the plan."""
import re
import uuid

from .schemas import Plan, Question, Topic

# Same bands as the StudyPilot app.
def band(score: int) -> str:
    if score >= 85:
        return "Mastered"
    if score >= 70:
        return "Competent"
    if score >= 1:
        return "Developing"
    return "Not assessed"


def grade(questions: list[Question], answers: dict[str, int]) -> dict:
    results, missed = [], []
    for q in questions:
        picked = answers.get(q.id)
        correct = picked == q.answer_index
        if not correct and q.concept not in missed:
            missed.append(q.concept)
        results.append({"id": q.id, "picked": picked, "correct": correct, "answer_index": q.answer_index, "explanation": q.explanation})
    right = sum(r["correct"] for r in results)
    score = round(100 * right / len(questions)) if questions else 0
    return {"score": score, "right": right, "total": len(questions), "band": band(score), "results": results, "missed_concepts": missed}


def adapt(plan: Plan, topic_id: str, missed: list[str], score: int) -> tuple[Plan, list[str]]:
    """Mark the topic done; for each missed concept, put a short review topic right after it.

    Returns the new plan and plain-language notes on what changed.
    """
    topics = [t.model_copy(deep=True) for t in plan.topics]
    idx = next((i for i, t in enumerate(topics) if t.id == topic_id), None)
    if idx is None:
        raise ValueError("That topic isn't in the plan")
    current = topics[idx]
    current.status = "done"
    changes: list[str] = []

    existing_reviews = {t.concepts[0].lower() for t in topics if t.kind == "review"}
    inserts: list[Topic] = []
    for concept in missed:
        if concept.lower() in existing_reviews:
            continue
        inserts.append(Topic(
            id=f"r-{_slug(concept)}-{uuid.uuid4().hex[:4]}",
            title=f"Review: {concept}",
            why=f"You missed a question on {concept} in {current.title}.",
            concepts=[concept],
            kind="review",
        ))
        changes.append(f"Added a short review of {concept} next, because a quiz question on it was missed.")
    topics[idx + 1:idx + 1] = inserts

    if not missed:
        changes.append(f"{current.title} is done with {score}%, so the plan moves straight on.")
    elif score < 50:
        changes.append("The score was under 50%, so the next lesson should be taken at Simpler depth.")
    return Plan(title=plan.title, topics=topics), changes


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:20] or "concept"


def lesson_text(lesson) -> str:
    parts = [lesson.title, *lesson.objectives]
    for s in lesson.sections:
        parts += [s.heading, s.body]
    parts += [lesson.worked_example, lesson.common_mistake]
    return "\n".join(p for p in parts if p)
