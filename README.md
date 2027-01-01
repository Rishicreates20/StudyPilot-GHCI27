<p align="center"><img src="static/logo.svg" width="64" height="64" alt="StudyPilot logo"></p>

# StudyPilot · GHCI 2027 Hackathon prototype

**Learn in the language you think in.** This repository is StudyPilot's core learning loop, opened up for the GHCI 2027 Hackathon judges. It is a separate, self-contained build with no connection to the live StudyPilot app, its database or its learners' data. StudyPilot itself is an existing app by the same author, in early access since December 2026; this prototype rebuilds its core idea in a small codebase that is easy to read and run.

**Problem Statement 2: Accessible Learning** · Theme: Human-Centered AI: Solving for Scale, Solving for All · Individual entry by Rishikesh Sarangi

## The learner and the barrier

First-year engineering students who studied science and maths in Odia up to class 12, and now meet textbooks, slides and exams that are all in English. Word-by-word translation breaks technical terms, so students memorise without understanding.

## What the prototype does

One flow, with generative AI (Google Gemini) at its core:

1. **Goal:** the student types what they want to learn, picks Odia, Hindi or English and their level, and can add their own course notes: a PDF, a photo of a page or pasted text. Gemini reads scans and photos.
2. **Plan:** a short plan of 3 to 5 topics, built from their notes when given.
3. **Lesson:** a lesson in their language at Simpler, Standard or Deep dive depth. Every technical term appears in Odia or Hindi with the English term right after it in brackets, for example ବିନ୍ଦୁ (Point), and the lesson ends with an Odia–English (or Hindi–English) glossary. Sections taught from the student's notes name the page. **Listen** reads the lesson aloud with the phone's own voice, or with a Gemini voice when the phone has none for that language.
4. **Ask:** questions are answered only from the student's notes, with the exact sentences and page. The server checks that each quote is really in the notes; if none is, no answer is shown.
5. **Quiz:** four questions, graded on the server. The browser never receives the answer key.
6. **Adapt:** the score gives a mastery band (Mastered, Competent, Developing). Each missed concept becomes a short review topic placed next in the plan, and a score under 50% opens the next lesson at Simpler depth.
7. **Remember:** missed questions become review cards that come back after 1, 3, 7, 16 and 35 days, or after 10 minutes if missed again.

**On a small data pack:** the plan, opened lessons and review cards are kept on the phone and work offline. Replies are compressed, speech is sent as 32 kbps MP3, and the footer shows the data the page has really used.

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

**No key?** Set `DEMO_MODE=1` in `.env` to click through the flow with sample content and no AI calls (reading scans and the AI voice need a key). The page shows a "Demo: no AI" label so sample content is never mistaken for AI output.

## Tests

```bash
DEMO_MODE=1 pytest -q
```

The tests cover the full loop, server-side grading, one-time quiz keys, mastery bands, plan adaptation, the Odia prompt rule, reading a PDF, quote checking, the notes guard, script and schema retries, speech and error handling.

## How it's built

```
Browser (static/)  ──REST──▶  FastAPI (app/main.py)  ──▶  Gemini generateContent (JSON mode)
                                  │
                                  ├─ prompts.py   versioned prompts, language and term rules
                                  ├─ schemas.py   every AI reply checked against a schema
                                  ├─ learning.py  grading, mastery bands, plan adaptation (plain code)
                                  ├─ notes.py     reads uploads, checks quotes and page numbers
                                  └─ guard.py     prompt-injection guard for course notes
```

- **Stack:** Python, FastAPI, Pydantic, httpx, plain HTML, CSS and JavaScript, Google Gemini.
- **Look:** StudyPilot's own design tokens: graph-paper canvas, sage panels, one cobalt action colour, Noto Sans with Odia and Devanagari.

## Human-centred and responsible AI

- **The student chooses** the language, level and depth.
- **Checked before shown:** prompts are versioned, Gemini is asked for JSON, every reply is validated against a schema and retried once if it doesn't fit. A reply in the wrong script (English for an Odia student, or a stray Hindi word in an Odia lesson) is retried too. AI text is shown as text, never as HTML.
- **Exact things run in code, not in the model:** grading, mastery bands and how the plan changes.
- **Guarded inputs:** pasted notes are wrapped as data, and lines that try to give the model orders are removed.
- **Private by default:** course notes are sent to Gemini to write lessons and answers. Nothing is stored on the server except an open quiz's answer key, in memory, for up to two hours.

## Limits of this prototype

- The buttons and labels are in English; lessons, answers, quizzes and cards are in the student's language.
- No accounts: progress stays in one browser. Listening needs a connection when the phone has no voice of its own.
- Uploads can be up to 200 MB. Scanned pages are read by Gemini in pieces of up to 14 MB, so a long scan takes a few requests. Up to about 600,000 characters of notes are kept, and when they are longer than one request can hold, each plan, lesson or answer uses the pages that best match it.
- AI lessons can be wrong, so the page asks students to check them against their textbook.

## Licence

Code © 2026 Rishikesh Sarangi, shared for evaluation in the GHCI 2027 Hackathon. Noto fonts load from Google Fonts under the SIL Open Font License.
