<p align="center"><img src="docs/banner.png" alt="StudyPilot: learn in the language you think in. Two phones show an Odia lesson and a study plan that changed after a quiz."></p>

<p align="center">
  <a href="https://github.com/Rishicreates20/StudyPilot-GHCI27/actions/workflows/tests.yml"><img src="https://github.com/Rishicreates20/StudyPilot-GHCI27/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-1d4ed8" alt="Python 3.10 or newer">
  <img src="https://img.shields.io/badge/FastAPI-plain%20JavaScript-0f9f6e" alt="FastAPI and plain JavaScript">
  <img src="https://img.shields.io/badge/AI-Google%20Gemini-2563eb" alt="Google Gemini">
  <img src="https://img.shields.io/badge/Languages-Odia%20%C2%B7%20Hindi%20%C2%B7%20English-92400e" alt="Odia, Hindi and English">
</p>

<p align="center">
  <b>GHCI 2027 Hackathon, Round 2 · Problem Statement 2: Accessible Learning</b><br>
  Human-Centered AI: Solving for Scale, Solving for All · Individual entry by Rishikesh Sarangi
</p>

<p align="center">
  <a href="#try-it-in-two-minutes">Try it</a> · <a href="#what-the-prototype-does">What it does</a> · <a href="#how-its-built">How it's built</a> · <a href="#human-centred-and-responsible-ai">Responsible AI</a> · <a href="#limits-of-this-prototype">Limits</a>
</p>

<table>
<tr>
<td width="320"><img src="docs/demo.gif" width="300" alt="Recording: a plan appears, an Odia lesson scrolls past with English terms, a quiz question is missed, and a review topic is added to the plan"></td>
<td>

### A whole study loop, in Odia

1. Photograph a page of an English textbook.
2. Get a short plan and a lesson in Odia, with each exam term in English beside it.
3. Ask a question and see the exact sentence that answers it.
4. Take a quiz. What you miss comes next in the plan.

Recorded with real Gemini replies. The waiting time is cut.

</td>
</tr>
</table>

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

<p align="center">
  <img src="docs/photo.png" width="24%" alt="A photo of a page, read into text">
  <img src="docs/lesson.png" width="24%" alt="An Odia lesson with English terms in brackets">
  <img src="docs/ask.png" width="24%" alt="An answer with its quote and page number">
  <img src="docs/quiz.png" width="24%" alt="Quiz results, with one missed question explained">
</p>

## Try it in two minutes

You need Python 3.10 or newer. **It works without an API key.**

```bash
git clone https://github.com/Rishicreates20/StudyPilot-GHCI27.git
cd StudyPilot-GHCI27
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app
```

Open http://localhost:8000, choose **Use the sample chapter**, then **Make my plan**.

| | Without a key | With your own Gemini key |
|---|---|---|
| Lessons | One Odia and one Hindi lesson that Gemini wrote earlier for the sample chapter | Any goal, any notes, three depths |
| Quiz, adapted plan, review cards, offline | Yes | Yes |
| Answers from your notes | Saved answer to "What is an obtuse angle?"; other questions show the closest sentence | Yes |
| PDFs with selectable text | Read, but the lesson stays the saved one | Yes |
| Photos and scans | No | Yes |
| AI voice | First part of the Standard lesson | Yes |

The page shows a **Demo: saved replies** label whenever no key is set, so saved content is never mistaken for live AI.

**To use live AI,** create a key in [Google AI Studio](https://aistudio.google.com/apikey), copy `.env.example` to `.env`, and put the key after `GEMINI_API_KEY=`. Keep `.env` out of Git; `.gitignore` already does.

## Tests

```bash
pytest -q
```

The tests cover the full loop, server-side grading, one-time quiz keys, mastery bands, plan adaptation, the Odia prompt rule, reading a PDF, quote checking, the notes guard, script and schema retries, speech, error handling and the saved demo replies.

## How it's built

```mermaid
flowchart LR
  B["Browser<br>plain HTML, CSS, JS"] -->|REST| A["FastAPI<br>app/main.py"]
  A --> G["Notes guard<br>guard.py"]
  G --> P["Versioned prompts<br>prompts.py"]
  P --> M(["Google Gemini"])
  M --> C["Schema and script checks<br>schemas.py"]
  C -->|"rejected: ask once more"| M
  C --> Q["Quote and page checks<br>notes.py"]
  Q --> B
  A --> L["Grading, mastery bands, new plan<br>learning.py, no AI"]
  L --> B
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
