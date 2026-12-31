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
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.");
  return data;
}
async function busy(btn, label, fn) {
  const old = btn.textContent; btn.disabled = true; status(label);
  try { await fn(); status(""); } catch (e) { status(e.message, true); } finally { btn.disabled = false; btn.textContent = old; }
}

fetch("/api/status").then((r) => r.json()).then((s) => { $("#mode").hidden = !s.demo_mode; }).catch(() => {});

// ---------- goal -> plan ----------
$("#goal-form").addEventListener("submit", (e) => {
  e.preventDefault();
  state.goal = $("#goal-text").value.trim();
  state.notes = $("#notes").value;
  state.learner.language = document.querySelector("input[name=lang]:checked").value;
  state.learner.level = document.querySelector("input[name=level]:checked").value;
  document.documentElement.lang = state.learner.language;
  busy(e.submitter, "Making your plan…", async () => {
    state.plan = await api("/api/plan", { goal: state.goal, learner: state.learner, notes: state.notes });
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
      el("div", { class: "meta" }, el("strong", {}, t.title), t.why ? el("p", { class: "muted small" }, t.why) : null),
      t === next ? el("button", { class: "primary", type: "button", onclick: (ev) => openLesson(t, ev.currentTarget) }, "Start") : null);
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
  const depth = state.last && state.last.score < 50 ? "simpler" : "standard";
  document.querySelector(`input[name=depth][value=${depth}]`).checked = true;
  await busy(btn, "Writing your lesson…", () => loadLesson(depth));
}
async function loadLesson(depth) {
  stopSpeech();
  state.lesson = await api("/api/lesson", { topic: state.topic, goal: state.goal, learner: state.learner, depth, notes: state.notes });
  renderLesson();
  show("lesson");
}
for (const r of document.querySelectorAll("input[name=depth]")) r.addEventListener("change", (e) => {
  const fs = $("#depth"); fs.disabled = true; status("Rewriting the lesson…");
  loadLesson(e.target.value).then(() => status("")).catch((err) => status(err.message, true)).finally(() => (fs.disabled = false));
});

function renderLesson() {
  const L = state.lesson, body = $("#lesson-body");
  $("#lesson-title").textContent = L.title;
  body.lang = state.learner.language;
  body.replaceChildren(
    el("ul", { class: "objectives" }, ...L.objectives.map((o) => el("li", {}, o))),
    ...L.sections.map((s) => el("section", {}, el("h3", {}, s.heading), el("p", {}, s.body))),
    L.worked_example ? el("section", { class: "example" }, el("h3", {}, "Worked example"), el("p", {}, L.worked_example)) : null,
    L.common_mistake ? el("section", { class: "mistake" }, el("h3", {}, "Common mistake"), el("p", {}, L.common_mistake)) : null,
    L.glossary.length ? el("section", {}, el("h3", {}, `${LANG_NAME[state.learner.language]}–English glossary`),
      el("table", { class: "gloss" },
        el("thead", {}, el("tr", {}, el("th", {}, LANG_NAME[state.learner.language]), el("th", { lang: "en" }, "English"), el("th", {}, "Meaning"))),
        el("tbody", {}, ...L.glossary.map((g) => el("tr", {}, el("td", {}, g.term), el("td", { lang: "en" }, g.english), el("td", {}, g.meaning)))))) : null,
  );
}

// ---------- read-aloud ----------
function lessonSpeech() {
  const L = state.lesson;
  return [L.title, ...L.sections.flatMap((s) => [s.heading, s.body]), L.worked_example, L.common_mistake].filter(Boolean).join(". ");
}
function voiceFor(lang) {
  const tag = LANG_TAG[lang], voices = speechSynthesis.getVoices();
  return voices.find((v) => v.lang === tag) || voices.find((v) => v.lang.startsWith(lang));
}
function stopSpeech() { if ("speechSynthesis" in window) speechSynthesis.cancel(); $("#listen").textContent = "▶ Listen"; $("#listen").setAttribute("aria-pressed", "false"); }
$("#listen").addEventListener("click", () => {
  const note = $("#listen-note");
  if (!("speechSynthesis" in window)) { note.hidden = false; note.textContent = "This browser can't read aloud."; return; }
  if (speechSynthesis.speaking) return stopSpeech();
  const v = voiceFor(state.learner.language);
  if (!v) { note.hidden = false; note.textContent = `This device has no ${LANG_NAME[state.learner.language]} voice installed, so it can't read this lesson aloud yet.`; return; }
  note.hidden = true;
  const u = new SpeechSynthesisUtterance(lessonSpeech());
  u.voice = v; u.lang = v.lang; u.rate = 0.95; u.onend = stopSpeech;
  speechSynthesis.speak(u);
  $("#listen").textContent = "■ Stop"; $("#listen").setAttribute("aria-pressed", "true");
});
if ("speechSynthesis" in window) speechSynthesis.getVoices();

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
          el("div", {}, `${r.correct ? "✓" : "✗"} ${q.options[r.answer_index]}`), el("div", { class: "muted small" }, r.explanation));
      }),
      el("p", { class: "callout", lang: "en" }, ...ad.changes.flatMap((c, i) => (i ? [el("br"), c] : [c]))),
    );
    state.changes = ad.changes;
    show("result");
  });
});
$("#back-to-plan").addEventListener("click", () => { renderPlan(state.changes || []); show("plan"); });
