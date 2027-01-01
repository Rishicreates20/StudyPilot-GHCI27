// StudyPilot prototype: goal -> plan -> lesson -> quiz -> adapted plan. All AI text is set with textContent, never as HTML.
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k === "class" ? (n.className = v) : k.startsWith("on") ? n.addEventListener(k.slice(2), v) : n.setAttribute(k, v);
  for (const k of kids) if (k != null) n.append(k);
  return n;
};
const state = { goal: "", notes: "", learner: { language: "or", level: "beginner", minutes_per_day: 30 }, plan: null, topic: null, lesson: null, quiz: null, last: null };
const LANG_TAG = { or: "or-IN", hi: "hi-IN", en: "en-IN" };
const LANG_NAME = { or: "Odia", hi: "Hindi", en: "English" };

function show(id) {
  for (const s of document.querySelectorAll("main > section")) s.hidden = s.id !== id;
  for (const li of document.querySelectorAll(".steps li")) li.classList.toggle("on", li.dataset.step === id);
  window.scrollTo({ top: 0, behavior: "smooth" });
}
function status(msg, err = false) { const s = $("#status"); s.textContent = msg || ""; s.classList.toggle("err", err); }

async function api(path, body) {
  if (!navigator.onLine) throw new Error("You're offline. Lessons you've already opened still work; this needs a connection.");
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  showData();
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.");
  return data;
}
async function busy(btn, label, fn) {
  const old = btn.textContent; btn.disabled = true; status(label);
  try { await fn(); status(""); } catch (e) { status(e.message, true); } finally { btn.disabled = false; btn.textContent = old; }
}

fetch("/api/status").then((r) => r.json()).then((s) => { $("#mode").hidden = $("#demo-note").hidden = !s.demo_mode; }).catch(() => {});

// ---------- saved on this device ----------
const store = {
  get: (k, d) => { try { return JSON.parse(localStorage.getItem(`sp27-${k}`)) ?? d; } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem(`sp27-${k}`, JSON.stringify(v)); } catch { status("This device's storage is full, so the last change wasn't saved.", true); } },
};
const savePlan = () => store.set("plan", { goal: state.goal, notes: state.notes, learner: state.learner, plan: state.plan, last: state.last && { score: state.last.score } });
const lessonKey = (topic, depth) => `${topic.id}:${depth}`;
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

function showData() {
  // Bytes this page really received, as the browser counted them.
  const all = [...performance.getEntriesByType("navigation"), ...performance.getEntriesByType("resource")];
  const kb = all.reduce((n, e) => n + (e.transferSize || 0), 0) / 1024;
  $("#data-used").textContent = `Data used since you opened this page: ${kb < 1024 ? `${Math.round(kb)} KB` : `${(kb / 1024).toFixed(1)} MB`}.`;
}
performance.setResourceTimingBufferSize(1000);
window.addEventListener("load", () => setTimeout(showData, 0));

const saved = store.get("plan", null);
if (saved) { $("#resume").hidden = false; $("#resume-title").textContent = saved.plan.title; }
$("#resume-btn").addEventListener("click", () => {
  Object.assign(state, saved);
  document.documentElement.lang = "en";
  renderPlan([]); show("plan");
});

// ---------- course notes ----------
$("#file").addEventListener("change", async (e) => {
  const file = e.target.files[0], note = $("#file-note"); e.target.value = "";
  if (!file) return;
  note.textContent = `Reading ${file.name}…`;
  try {
    const body = new FormData(); body.append("file", file);
    const r = await fetch("/api/notes", { method: "POST", body });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "That file couldn't be read.");
    $("#notes").value = d.notes;
    note.textContent = `Read ${d.pages} page${d.pages === 1 ? "" : "s"} of ${file.name}.`
      + (d.read_by === "ai" ? " AI read the scan, so check the text below." : "")
      + (d.truncated ? " It was long, so only the first part is used." : "");
  } catch (err) { note.textContent = err.message; }
});
$("#sample").addEventListener("click", async () => {
  $("#notes").value = await (await fetch("/static/sample-notes.txt")).text();
  $("#file-note").textContent = "Added a two-page sample chapter on basic geometry.";
});

// ---------- goal -> plan ----------
$("#goal-form").addEventListener("submit", (e) => {
  e.preventDefault();
  state.goal = $("#goal-text").value.trim();
  state.notes = $("#notes").value;
  state.learner.language = document.querySelector("input[name=lang]:checked").value;
  state.learner.level = document.querySelector("input[name=level]:checked").value;
  busy(e.submitter, "Making your plan…", async () => {
    state.plan = await api("/api/plan", { goal: state.goal, learner: state.learner, notes: state.notes });
    state.last = null;
    store.set("lessons", {}); savePlan();
    renderPlan([]);
    show("plan");
  });
});

function renderPlan(changes) {
  $("#plan-title").textContent = state.plan.title;
  const list = $("#plan-list"); list.replaceChildren();
  const next = state.plan.topics.find((t) => t.status !== "done");
  state.plan.topics.forEach((t, i) => {
    const done = t.status === "done";
    const li = el("li", { class: [done && "done", t.kind === "review" && "review", t === next && "next"].filter(Boolean).join(" ") },
      el("span", { class: "dot", "aria-hidden": "true" }, done ? "✓" : String(i + 1)),
      el("div", { class: "meta" }, el("strong", { lang: state.learner.language }, t.title), t.why ? el("p", { class: "muted small" }, t.why) : null),
      t === next || done ? el("button", { class: t === next ? "primary" : "ghost", type: "button", onclick: (ev) => openLesson(t, ev.currentTarget) }, done ? "Reread" : "Start") : null);
    list.append(li);
  });
  if (!next) list.append(el("li", {}, el("strong", {}, "Plan finished. Well done.")));
  const box = $("#plan-changes");
  box.hidden = !changes.length;
  box.replaceChildren(...changes.flatMap((c, i) => (i ? [el("br"), c] : [c])));
}

// ---------- lesson ----------
async function openLesson(topic, btn) {
  state.topic = topic;
  const kept = Object.keys(store.get("lessons", {})).filter((k) => k.startsWith(`${topic.id}:`)).pop();
  const depth = kept ? kept.split(":").pop() : state.last && state.last.score < 50 ? "simpler" : "standard";
  await busy(btn, "Writing your lesson…", () => loadLesson(depth));
}
async function loadLesson(depth) {
  stopSpeech();
  const lessons = store.get("lessons", {}), key = lessonKey(state.topic, depth);
  if (!lessons[key]) {
    lessons[key] = await api("/api/lesson", { topic: state.topic, goal: state.goal, learner: state.learner, depth, notes: state.notes });
    store.set("lessons", lessons);
  }
  state.lesson = lessons[key]; state.depth = depth;
  document.querySelector(`input[name=depth][value=${depth}]`).checked = true;
  $("#ask").hidden = !state.notes.trim(); $("#ask-none").hidden = !$("#ask").hidden;
  $("#ask-answer").replaceChildren(); $("#ask-text").value = "";
  renderLesson();
  show("lesson");
}
for (const r of document.querySelectorAll("input[name=depth]")) r.addEventListener("change", (e) => {
  const fs = $("#depth"); fs.disabled = true; status("Rewriting the lesson…");
  loadLesson(e.target.value).then(() => status("")).catch((err) => {
    status(err.message, true);
    document.querySelector(`input[name=depth][value=${state.depth}]`).checked = true; // the old lesson is still on screen
  }).finally(() => (fs.disabled = false));
});

function renderLesson() {
  const L = state.lesson, body = $("#lesson-body");
  $("#lesson-title").textContent = L.title;
  body.lang = state.learner.language;
  body.replaceChildren(
    el("ul", { class: "objectives" }, ...L.objectives.map((o) => el("li", {}, o))),
    ...L.sections.map((s) => el("section", {}, el("h3", {}, s.heading), el("p", {}, s.body),
      s.page ? el("p", { class: "muted small", lang: "en" }, `From page ${s.page} of your notes`) : null)),
    L.worked_example ? el("section", { class: "example" }, el("h3", {}, "Worked example"), el("p", {}, L.worked_example)) : null,
    L.common_mistake ? el("section", { class: "mistake" }, el("h3", {}, "Common mistake"), el("p", {}, L.common_mistake)) : null,
    L.glossary.length ? el("section", {}, el("h3", {}, `${LANG_NAME[state.learner.language]}–English glossary`),
      el("table", { class: "gloss" },
        el("thead", {}, el("tr", {}, el("th", {}, LANG_NAME[state.learner.language]), el("th", { lang: "en" }, "English"), el("th", {}, "Meaning"))),
        el("tbody", {}, ...L.glossary.map((g) => el("tr", {}, el("td", {}, g.term), el("td", { lang: "en" }, g.english), el("td", {}, g.meaning)))))) : null,
  );
}

// ---------- ask your notes ----------
$("#ask").addEventListener("submit", (e) => {
  e.preventDefault();
  const box = $("#ask-answer");
  busy(e.submitter, "Looking in your notes…", async () => {
    const a = await api("/api/ask", { question: $("#ask-text").value.trim(), notes: state.notes, learner: state.learner });
    box.replaceChildren(el("p", { class: a.grounded ? "answer" : "answer none", lang: state.learner.language }, a.answer),
      ...a.quotes.map((q) => el("blockquote", {}, q.text, el("cite", {}, `Page ${q.page} of your notes`))));
  });
});

// ---------- read-aloud ----------
// Uses the phone's own voice when it has one (no data). Otherwise Gemini reads, one part at a time, as a small MP3.
let playing = null;
const audioCache = new Map();
function speechParts() {
  const L = state.lesson;
  const [first, ...rest] = L.sections.map((s) => `${s.heading}. ${s.body}`);
  return [`${L.title}. ${first}`, ...rest, L.worked_example, L.common_mistake].filter(Boolean);
}
function voiceFor(lang) {
  if (!("speechSynthesis" in window)) return null;
  const voices = speechSynthesis.getVoices();
  return voices.find((v) => v.lang.replace("_", "-") === LANG_TAG[lang]) || voices.find((v) => v.lang.split(/[-_]/)[0] === lang);
}
function stopSpeech() {
  if (playing) { playing.stopped = true; playing.audio?.pause(); playing = null; }
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  $("#listen").textContent = "▶ Listen"; $("#listen").setAttribute("aria-pressed", "false"); $("#listen-note").hidden = true;
}
function note(text) { $("#listen-note").hidden = !text; $("#listen-note").textContent = text; }
async function aiVoice(text) {
  if (!audioCache.has(text)) {
    const r = await fetch("/api/speak", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "The AI voice isn't available.");
    audioCache.set(text, URL.createObjectURL(await r.blob()));
    showData();
  }
  return audioCache.get(text);
}
$("#listen").addEventListener("click", async () => {
  if (playing) return stopSpeech();
  const run = (playing = { stopped: false }), lang = state.learner.language, v = voiceFor(lang);
  $("#listen").textContent = "■ Stop"; $("#listen").setAttribute("aria-pressed", "true");
  try {
    const parts = speechParts();
    for (const [i, text] of parts.entries()) {
      if (v) {
        await new Promise((done) => {
          const u = new SpeechSynthesisUtterance(text);
          u.voice = v; u.lang = v.lang; u.rate = 0.95; u.onend = u.onerror = done;
          speechSynthesis.speak(u);
        });
      } else {
        note(`This device has no ${LANG_NAME[lang]} voice, so an AI voice is reading.`);
        const url = await aiVoice(text);
        if (run.stopped) return;
        if (parts[i + 1]) aiVoice(parts[i + 1]).catch(() => {}); // fetch the next part now, so there's no pause between parts
        await new Promise((done, fail) => {
          run.audio = new Audio(url);
          run.audio.onended = run.audio.onpause = done; run.audio.onerror = () => fail(new Error("The audio couldn't be played."));
          run.audio.play().catch(fail);
        });
      }
      if (run.stopped) return;
    }
    stopSpeech();
  } catch (e) { if (!run.stopped) { stopSpeech(); note(e.message); } }
});
if ("speechSynthesis" in window) speechSynthesis.getVoices();

// ---------- review cards ----------
const DAY = 864e5;
function addCards(g) {
  const cards = store.get("cards", []), have = new Set(cards.map((c) => c.front));
  const fresh = g.results.map((r, i) => [r, state.quiz.questions[i]]).filter(([r, q]) => !r.correct && !have.has(q.question));
  store.set("cards", [...cards, ...fresh.map(([r, q]) => ({ front: q.question, back: q.options[r.answer_index], why: r.explanation, lang: state.learner.language, step: 0, due: Date.now() }))]);
  cardButton();
  return fresh.length;
}
const dueCards = () => store.get("cards", []).filter((c) => c.due <= Date.now());
function cardButton() {
  const b = $("#open-cards"), all = store.get("cards", []).length, due = dueCards().length;
  b.hidden = !all; b.textContent = due ? `Review ${due}` : "Cards";
}
// Each good recall waits longer; a miss starts the card again.
const GAPS = [1, 3, 7, 16, 35];
function rate(card, good) {
  const step = good ? Math.min(card.step + 1, GAPS.length) : 0;
  const due = Date.now() + (good ? GAPS[step - 1] * DAY : 10 * 60e3);
  store.set("cards", store.get("cards", []).map((c) => (c.front === card.front ? { ...c, step, due } : c)));
  cardButton(); renderCard();
}
function renderCard() {
  const due = dueCards(), box = $("#card"), c = due[0];
  if (!c) {
    const next = Math.min(...store.get("cards", []).map((x) => x.due));
    $("#cards-left").textContent = `Nothing due now. The next card comes back ${new Date(next).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}.`;
    return box.replaceChildren();
  }
  $("#cards-left").textContent = `${due.length} due`;
  const days = GAPS[Math.min(c.step, GAPS.length - 1)];
  const back = el("div", { hidden: "" }, el("p", { class: "answer" }, c.back), el("p", { class: "muted" }, c.why),
    el("div", { class: "row", lang: "en" }, el("button", { class: "ghost", type: "button", onclick: () => rate(c, false) }, "Again · 10 min"),
      el("button", { class: "primary", type: "button", onclick: () => rate(c, true) }, `I knew it · ${days} day${days === 1 ? "" : "s"}`)));
  const reveal = el("button", { class: "primary", type: "button", lang: "en", onclick: () => { back.hidden = false; reveal.hidden = true; } }, "Show answer");
  box.replaceChildren(el("div", { class: "flash", lang: c.lang }, el("p", { class: "front" }, c.front), reveal, back));
}
let before = "goal";
$("#open-cards").addEventListener("click", () => {
  const now = [...document.querySelectorAll("main > section")].find((s) => !s.hidden).id;
  if (now !== "cards") before = now;
  stopSpeech(); renderCard(); show("cards");
});
$("#cards-back").addEventListener("click", () => show(before));
cardButton();

// ---------- quiz ----------
$("#to-quiz").addEventListener("click", (e) => busy(e.currentTarget, "Writing your quiz…", async () => {
  stopSpeech();
  state.quiz = await api("/api/quiz", { topic: state.topic, lesson: state.lesson, learner: state.learner });
  const body = $("#quiz-body"); body.lang = state.learner.language;
  body.replaceChildren(...state.quiz.questions.map((q, i) => el("fieldset", { class: "q", id: `q-${q.id}` },
    el("p", {}, `${i + 1}. ${q.question}`),
    ...q.options.map((o, j) => el("label", {}, el("input", { type: "radio", name: q.id, value: String(j), required: "" }), el("span", {}, o))))));
  show("quiz");
}));

$("#quiz-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const answers = Object.fromEntries(state.quiz.questions.map((q) => [q.id, Number(document.querySelector(`input[name="${q.id}"]:checked`).value)]));
  busy(e.submitter, "Checking your answers…", async () => {
    const g = await api("/api/grade", { quiz_id: state.quiz.quiz_id, answers });
    state.last = g;
    const ad = await api("/api/adapt", { plan: state.plan, topic_id: state.topic.id, missed_concepts: g.missed_concepts, score: g.score });
    state.plan = ad.plan;
    $("#score-num").textContent = `${g.score}%`;
    const b = $("#score-band"); b.textContent = g.band; b.className = `badge ${g.band}`;
    const body = $("#result-body"); body.lang = state.learner.language;
    body.replaceChildren(
      el("p", { lang: "en" }, `${g.right} of ${g.total} correct.`),
      ...g.results.map((r, i) => {
        const q = state.quiz.questions[i];
        return el("div", { class: `q ${r.correct ? "right" : "wrong"}` }, el("p", {}, `${i + 1}. ${q.question}`),
          r.correct ? null : el("div", {}, el("span", { lang: "en" }, "✗ You chose: "), q.options[r.picked]),
          el("div", {}, el("span", { lang: "en" }, r.correct ? "✓ " : "✓ Correct answer: "), q.options[r.answer_index]), el("div", { class: "muted small" }, r.explanation));
      }),
      el("p", { class: "callout", lang: "en" }, ...ad.changes.flatMap((c, i) => (i ? [el("br"), c] : [c]))),
    );
    state.changes = ad.changes;
    const added = addCards(g);
    if (added) body.append(el("p", { class: "callout", lang: "en" }, `${added} missed question${added === 1 ? "" : "s"} saved as ${added === 1 ? "a review card" : "review cards"}.`));
    savePlan();
    show("result");
  });
});
$("#back-to-plan").addEventListener("click", () => { renderPlan(state.changes || []); show("plan"); });
