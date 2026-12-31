<p align="center"><img src="static/logo.svg" width="64" height="64" alt="StudyPilot logo"></p>

# StudyPilot · GHCI 2027 Hackathon prototype

**Learn in the language you think in.** This repository is StudyPilot's core learning loop, opened up for the GHCI 2027 Hackathon judges. It is a separate, self-contained build: it has no connection to the live StudyPilot app, its database or its learners' data. The production code stays private because real learners use it.

**Problem Statement 2: Accessible Learning** · Theme: Human-Centered AI: Solving for Scale, Solving for All · Individual entry by Rishikesh Sarangi

## The learner and the barrier

First-year engineering students who studied science and maths in Odia up to class 12, and now meet textbooks, slides and exams that are all in English. Word-by-word translation breaks technical terms, so students memorise without understanding.

## What the prototype does

One flow, with generative AI (Google Gemini) at its core:

1. **Goal:** the student types what they want to learn, picks Odia, Hindi or English and their level, and can paste their own course notes.
2. **Plan:** a short plan of 3 to 5 topics, built from their notes when given.
3. **Lesson:** a lesson in their language at Simpler, Standard or Deep dive depth. Every technical term appears in Odia or Hindi with the English term right after it in brackets, for example ବିନ୍ଦୁ (Point), and the lesson ends with an Odia–English (or Hindi–English) glossary. A **Listen** button reads the lesson aloud where the device has a voice for that language.
4. **Quiz:** four questions, graded on the server. The browser never receives the answer key.
5. **Adapt:** the score gives a mastery band (Mastered, Competent, Developing). Each missed concept becomes a short review topic placed next in the plan, and a score under 50% opens the next lesson at Simpler depth.

## Run it

You need Python 3.10 or newer and your own Gemini API key from Google AI Studio.

```bash
git clone <this repository>
cd <this repository>
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # then open .env and set GEMINI_API_KEY
uvicorn app.main:app --reload
```

Open http://localhost:8000. Keep `.env` out of Git; `.gitignore` already does.

**No key?** Set `DEMO_MODE=1` in `.env` to click through the whole flow with sample content and no AI calls. The page shows a "Demo mode" label so sample content is never mistaken for AI output.

## Tests

```bash
DEMO_MODE=1 pytest -q
```

The tests cover the full loop, server-side grading, one-time quiz keys, mastery bands, plan adaptation, the Odia prompt rule, the notes guard, schema retries and error handling.

## How it's built

```
Browser (static/)  ──REST──▶  FastAPI (app/main.py)  ──▶  Gemini generateContent (JSON mode)
                                  │
                                  ├─ prompts.py   versioned prompts, language and term rules
                                  ├─ schemas.py   every AI reply checked against a schema
                                  ├─ learning.py  grading, mastery bands, plan adaptation (plain code)
                                  └─ guard.py     prompt-injection guard for pasted notes
```

- **Stack:** Python, FastAPI, Pydantic, httpx, plain HTML, CSS and JavaScript, Google Gemini.
- **Look:** StudyPilot's own design tokens: graph-paper canvas, sage panels, one cobalt action colour, Noto Sans with Odia and Devanagari.

## Human-centred and responsible AI

- **The student chooses** the language, level and depth.
- **Checked before shown:** prompts are versioned, Gemini is asked for JSON, every reply is validated against a schema and retried once if it doesn't fit. AI text is shown as text, never as HTML.
- **Exact things run in code, not in the model:** grading, mastery bands and how the plan changes.
- **Guarded inputs:** pasted notes are wrapped as data, and lines that try to give the model orders are removed.
- **Private by default:** nothing is stored on the server except an open quiz's answer key, in memory, for up to two hours.

## Limits of this prototype

- Read-aloud uses the voices installed on the device. Many phones have no Odia voice yet, and the app says so rather than reading Odia with the wrong voice.
- No accounts, saved progress, uploads or spaced-repetition flashcards: those live in the full StudyPilot app.
- AI lessons can be wrong, so the page asks students to check them against their textbook.

## Licence

Code © 2026 Rishikesh Sarangi, shared for evaluation in the GHCI 2027 Hackathon. Noto fonts load from Google Fonts under the SIL Open Font License.
