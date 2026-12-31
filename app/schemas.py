"""Shapes of everything the AI returns and the API sends. Every AI output is checked against these before it is shown."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Language = Literal["en", "hi", "or"]
Level = Literal["beginner", "intermediate", "advanced"]
Depth = Literal["simpler", "standard", "deep"]

LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "or": "Odia"}


class Topic(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=120)
    why: str = Field(default="", max_length=300)
    concepts: list[str] = Field(min_length=1, max_length=6)
    kind: Literal["lesson", "review"] = "lesson"
    status: Literal["todo", "done"] = "todo"


class Plan(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    topics: list[Topic] = Field(min_length=1, max_length=12)


class GlossaryEntry(BaseModel):
    term: str = Field(min_length=1, max_length=80, description="The term in the lesson language")
    english: str = Field(min_length=1, max_length=80, description="The English technical term")
    meaning: str = Field(min_length=1, max_length=240, description="A one-sentence meaning in the lesson language")


class Section(BaseModel):
    heading: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=2000)


class Lesson(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    objectives: list[str] = Field(min_length=1, max_length=5)
    sections: list[Section] = Field(min_length=1, max_length=6)
    worked_example: str = Field(default="", max_length=1500)
    common_mistake: str = Field(default="", max_length=600)
    glossary: list[GlossaryEntry] = Field(default_factory=list, max_length=12)


class Question(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    concept: str = Field(min_length=1, max_length=80)
    question: str = Field(min_length=1, max_length=500)
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1, max_length=600)


class Quiz(BaseModel):
    questions: list[Question] = Field(min_length=3, max_length=6)

    @field_validator("questions")
    @classmethod
    def unique_ids(cls, qs: list[Question]) -> list[Question]:
        if len({q.id for q in qs}) != len(qs):
            raise ValueError("question ids must be unique")
        return qs


# ---------- requests ----------

class Learner(BaseModel):
    language: Language = "or"
    level: Level = "beginner"
    minutes_per_day: int = Field(default=30, ge=10, le=240)


class PlanRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=300)
    learner: Learner = Learner()
    notes: str = Field(default="", max_length=12000, description="Optional course material the student pasted")


class LessonRequest(BaseModel):
    topic: Topic
    goal: str = Field(min_length=3, max_length=300)
    learner: Learner = Learner()
    depth: Depth = "standard"
    notes: str = Field(default="", max_length=12000)


class QuizRequest(BaseModel):
    topic: Topic
    lesson: Lesson
    learner: Learner = Learner()


class GradeRequest(BaseModel):
    quiz_id: str
    answers: dict[str, int]


class AdaptRequest(BaseModel):
    plan: Plan
    topic_id: str
    missed_concepts: list[str] = Field(default_factory=list)
    score: int = Field(ge=0, le=100)
