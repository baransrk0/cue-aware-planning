import { Ears } from "./speech.js";
import { speak } from "./voice.js";
import { Memory, fingerRay, headRay, isPointing, target } from "./pointing.js";

const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private window: settings last until the page closes */ } },
};
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };

let info = { models: [], names: [], target: 0.85 };
let objects = store.get("objects", []);        // {name, x, y}, x and y as shares of the picture
let model = store.get("model", "gpt-4o-mini");
let options = store.get("options", { check: true, gaze: false });
let listening = false, busy = false;
let pending = null;                            // the robot's open question
let heardAt = 0;                               // when the current utterance began
let saw = { pointing: null, gaze: null };
const hands = new Memory(), heads = new Memory();

// -- the picture ------------------------------------------------------------------------------------
const video = $("video"), stage = $("stage"), overlay = $("overlay");
const NS = "http://www.w3.org/2000/svg";
const layers = Object.fromEntries(["path", "ray"].map((k) => [k, overlay.appendChild(document.createElementNS(NS, "g"))]));
const size = () => ({ w: video.videoWidth || 1280, h: video.videoHeight || 720 });
const shape = (tag, attrs) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };

async function openCamera(id) {
  try {
    video.srcObject?.getTracks().forEach((t) => t.stop());
    video.srcObject = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 }, ...(id && { deviceId: { exact: id } }) } });
    await video.play();
  } catch (e) {
    return note(e.name === "NotAllowedError" ? "Chrome may not use the camera. Allow it next to the address bar, then turn it on again." : "No camera could be opened. Check that no other app is using it.");
  }
  const { w, h } = size();
  document.documentElement.style.setProperty("--shape", w / h);
  overlay.setAttribute("viewBox", `0 0 ${w} ${h}`);
  $("empty").hidden = true;
  stage.classList.add("on");
  drawMarkers();
  const cams = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput");
  const now = video.srcObject.getVideoTracks()[0].getSettings().deviceId;
  $("cameras").replaceChildren(...cams.map((c, i) => el("option", { value: c.deviceId, textContent: c.label || `Camera ${i + 1}`, selected: c.deviceId === now })));
  hint();
  if (!hand) startTracking();
}

function drawMarkers() {
  if (!stage.classList.contains("on")) return;
  const cued = new Set([saw.pointing, saw.gaze]);
  $("markers").replaceChildren(...objects.map((o) => {
    const remove = el("button", { type: "button", textContent: "×", title: `Remove ${o.name}`, onclick: (e) => { e.stopPropagation(); objects = objects.filter((x) => x !== o); saveObjects(); } });
    const m = el("div", { className: `marker${cued.has(o.name) ? " cued" : ""}` }, el("i"), el("span", { textContent: o.name }), remove);
    m.style.left = `${o.x * 100}%`; m.style.top = `${o.y * 100}%`;
    m.onclick = (e) => e.stopPropagation();
    m.onpointerdown = (e) => {
      if (e.target === remove) return;
      m.setPointerCapture(e.pointerId);
      m.onpointermove = (ev) => { [o.x, o.y] = place(ev); m.style.left = `${o.x * 100}%`; m.style.top = `${o.y * 100}%`; };
      m.onpointerup = () => { m.onpointermove = null; saveObjects(); };
    };
    return m;
  }));
}
function markCued() {
  const cued = new Set([saw.pointing, saw.gaze]);
  [...$("markers").children].forEach((m, i) => m.classList.toggle("cued", cued.has(objects[i]?.name)));
}
const place = (e) => { const r = video.getBoundingClientRect(), c = (v) => Math.min(0.98, Math.max(0.02, v)); return [c((e.clientX - r.left) / r.width), c((e.clientY - r.top) / r.height)]; };
function saveObjects() { store.set("objects", objects); clearPlan(); drawMarkers(); hint(); }

let spot = null;
stage.addEventListener("click", (e) => {
  if (!stage.classList.contains("on") || e.target.closest("#namer") || document.body.classList.contains("bare")) return;
  if (!$("namer").hidden) { $("namer").hidden = true; return; }
  spot = place(e);
  const box = $("namer");
  box.hidden = false;
  box.style.left = `min(${spot[0] * 100}%, calc(100% - 17.5rem))`;
  box.style.top = spot[1] > 0.6 ? "auto" : `calc(${spot[1] * 100}% + 1.2rem)`;
  box.style.bottom = spot[1] > 0.6 ? `calc(${(1 - spot[1]) * 100}% + 1.2rem)` : "auto";
  $("name").value = "";
  $("name").focus();
});
$("namer").addEventListener("submit", (e) => {
  e.preventDefault();
  const name = $("name").value.trim();
  if (!name) return;
  if (objects.some((o) => o.name.toLowerCase() === name.toLowerCase())) return note(`There is already an object called ${name}. Give this one another name.`);
  objects.push({ name, x: spot[0], y: spot[1] });
  $("namer").hidden = true;
  saveObjects();
});
$("name").addEventListener("keydown", (e) => { if (e.key === "Escape") $("namer").hidden = true; });

// -- what the user points at --------------------------------------------------------------------------
let vision = null, files = null, hand = null, face = null;
async function build(kind, file, extra) {
  const make = (delegate) => vision[kind].createFromOptions(files, { baseOptions: { modelAssetPath: `vendor/${file}`, delegate }, runningMode: "VIDEO", ...extra });
  try { return await make("GPU"); } catch { return make("CPU"); }
}
async function startTracking() {
  if (!info.vision) return note("The hand tracking files are missing. Stop the server and start it with demo/start.sh.");
  try {
    vision = await import("./vendor/vision_bundle.mjs");
    files = await vision.FilesetResolver.forVisionTasks("vendor/wasm");
    hand = await build("HandLandmarker", "hand_landmarker.task", { numHands: 2 });
  } catch (e) {
    console.error(e);
    return note("Hand tracking could not start. You can still speak or type requests.");
  }
  requestAnimationFrame(look);
}
let last = 0, making = false;
function look(now) {
  requestAnimationFrame(look);
  if (now - last < 60 || video.readyState < 2 || document.hidden) return;
  last = now;
  const { w, h } = size(), at = objects.map((o) => ({ name: o.name, x: o.x * w, y: o.y * h }));
  let ray = null, name = null;
  const seen = hand.detectForVideo(video, now);
  for (let i = 0; i < seen.landmarks.length && !name; i++) {
    if (!isPointing(seen.worldLandmarks[i])) continue;
    const r = fingerRay(seen.landmarks[i], w, h);
    if (r) { ray = r; name = target(r, at, w); }
  }
  hands.add(now, name);
  let head = null;
  if (options.gaze && face) {
    const f = face.detectForVideo(video, now), m = f.facialTransformationMatrixes?.[0]?.data;
    const r = m && headRay(m, f.faceLandmarks[0][1], w, h);
    head = r ? target(r, at, w, 25) : null;
    heads.add(now, head);
  } else if (options.gaze && !making) {
    making = true;
    build("FaceLandmarker", "face_landmarker.task", { numFaces: 1, outputFacialTransformationMatrixes: true }).then((f) => { face = f; }, () => { options.gaze = false; });
  }
  if (!busy && !pending && (name !== saw.pointing || head !== saw.gaze)) { saw = { pointing: name, gaze: head }; markCued(); }
  drawRay(ray, at.find((o) => o.name === name), w);
}
function drawRay(ray, hit, w) {
  if (!ray) return layers.ray.replaceChildren();
  const far = hit ? Math.hypot(hit.x - ray.x, hit.y - ray.y) : w * 0.2;
  const line = { x1: ray.x, y1: ray.y, x2: hit ? hit.x : ray.x + ray.dx * far, y2: hit ? hit.y : ray.y + ray.dy * far };
  layers.ray.replaceChildren(shape("line", { ...line, class: "ray-under" }), shape("line", { ...line, class: "ray" }));
}

// -- showing one request ------------------------------------------------------------------------------
const WORD = { execute: "Does it", confirm: "Checks", ask: "Asks", refuse: "Refuses", error: "Problem" };
function robot(text, action = null) {
  $("act").hidden = !action;
  $("act").className = action ?? "";
  $("act").textContent = WORD[action] ?? "";
  $("say").textContent = text;
  $("say").classList.toggle("waiting", !action);
}
const you = (text) => { $("you").textContent = text ? `You: “${text}”` : ""; };
const note = (text) => { $("status").textContent = text; };
function hint() {
  if (busy || pending || $("you").textContent) return;
  robot(!stage.classList.contains("on") ? "" : objects.length < 2 ? "Click an object in the picture to name it." : listening ? "I'm listening." : "Ready. Start listening, or type a request.");
}
function clearPlan() {
  layers.path.replaceChildren();
  $("plans").replaceChildren(); $("legend").textContent = "Ask for something, and the plans appear here."; $("why-box").hidden = true; $("foot").textContent = "";
  $("saw").textContent = "Nothing yet.";
}
function showSaw(cue) {
  const parts = [];
  if (cue.pointing) parts.push(["You pointed at the ", cue.pointing]);
  if (cue.gaze) parts.push([parts.length ? ", with your head turned to the " : "Your head was turned to the ", cue.gaze]);
  $("saw").replaceChildren(...parts.flatMap(([a, b]) => [a, el("b", { textContent: b })]), parts.length ? "." : "No pointing.");
}
let plans = [], backed = [];
const LENGTH = (s) => `${Math.sqrt(Math.max(0, s)) * 100}%`;   // small scores matter here, and a plain scale would hide them
function showPlans(result = null, chosen = null) {
  $("plans").replaceChildren(...plans.map((p) => {
    const kept = result?.kept.includes(p.letter), unsafe = result?.unsafe.includes(p.letter);
    const row = el("li", { className: [kept && "kept", unsafe && "unsafe", p.letter === chosen && "chosen"].filter(Boolean).join(" ") }, el("b", { className: "letter", textContent: p.letter }), el("span", { className: "text", textContent: p.text[0].toUpperCase() + p.text.slice(1) }));
    if (backed.includes(p.letter)) row.append(el("span", { className: "tag fit", textContent: "fits your cue" }));
    if (unsafe) row.append(el("span", { className: "tag no", textContent: "not safe" }));
    if (result?.scores) {
      const fill = el("i"), line = el("b");
      fill.style.width = LENGTH(result.scores[p.letter]); line.style.left = LENGTH(result.threshold);
      row.append(el("div", { className: "bar", title: `Score ${result.scores[p.letter].toFixed(3)}, limit ${result.threshold.toFixed(3)}` }, fill, line));
    }
    return row;
  }));
  $("legend").textContent = !result ? "" : result.scores ? "A plan stays possible if its bar passes the black line. Bars use a square-root scale."
    : "Not calibrated: the plans in bold are the model's own answer.";
}
/** The chosen plan as a path across the table, from the object to its new place. */
function drawPlan(p) {
  const { w, h } = size(), find = (n) => objects.find((o) => [n, `${n} bin`].some((x) => x?.toLowerCase() === o.name.toLowerCase()));
  const a = find(p.obj), b = find(p.loc);
  if (!a) return;
  const from = { x: a.x * w, y: a.y * h }, to = b ? { x: b.x * w, y: b.y * h } : { x: from.x, y: Math.max(30, from.y - h * 0.3) };
  const mid = { x: (from.x + to.x) / 2, y: Math.max(20, Math.min(from.y, to.y) - (b ? h * 0.2 : 0)) };
  const d = `M${from.x} ${from.y}Q${mid.x} ${mid.y} ${to.x} ${to.y}`, turn = (Math.atan2(to.y - mid.y, to.x - mid.x) * 180) / Math.PI || -90;
  layers.path.replaceChildren(shape("path", { d, class: "path-under" }), shape("path", { d, class: "path" }), shape("path", { d: "M14 0L-18 -17L-18 17Z", class: "tip", transform: `translate(${to.x} ${to.y}) rotate(${turn})` }));
}

// -- one request --------------------------------------------------------------------------------------
const post = (path, body) => fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const POLITE = /^\W*((hey|hi|ok|okay)\s+)?(robot\W+)?((can|could|would) you\s+)?(please\s+)?/i;
const REQUEST = /^(put|place|position|set|store|bring|give|hand|pass|get|fetch|pick|take|grab|move|open|dispose|throw|toss|drop|discard|recycle|microwave|heat|warm|cook|clean|leave|lay|stack|may i|i want|i need|i would like|i'd like|i'm (thirsty|hungry)|i am (thirsty|hungry))\b/i;
const isRequest = (text) => REQUEST.test(text.replace(POLITE, ""));

/** What was pointed at while the user spoke, a little before and just after the words. */
function cueSince(start) {
  const now = performance.now();
  return { pointing: hands.best(start - 1500, now), gaze: options.gaze ? heads.best(start - 1000, now) : null };
}

async function finish(action, text) {
  robot(text, action);
  await speak(text);
  busy = false;
  if (listening) ears.start();
}

async function take(text, start) {
  if (busy) return;
  const cue = cueSince(start);
  if (pending && !isRequest(text)) return answer(text, cue);
  busy = true;
  ears?.stop();
  pending = null; plans = []; backed = [];
  clearPlan();
  saw = cue; markCued(); showSaw(cue); you(text);
  robot("Listing the possible plans…");
  const begun = performance.now();
  let result = null, problem = null;
  try {
    const res = await post("/api/plan", { model, text, objects: objects.map((o) => o.name), check: options.check, ...cue });
    if (!res.ok) throw new Error((await res.json()).error);
    const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
    for (let rest = ""; ;) {
      const { value, done } = await reader.read();
      if (done) break;
      const lines = (rest + value).split("\n");
      rest = lines.pop();
      for (const e of lines.map((l) => JSON.parse(l))) {
        if (e.type === "plans") { ({ plans, backed } = e); showPlans(); robot("Checking which ones fit…"); }
        if (e.type === "why" && e.text) { $("why").textContent = e.text; $("why-box").hidden = false; }
        if (e.type === "result") result = e;
        if (e.type === "error") problem = e.text;
      }
    }
  } catch (e) { problem = e instanceof TypeError ? "The server has stopped. Start it again in the terminal." : e.message; }
  if (!result) return finish("error", problem ?? "The server gave no answer. Try again.");
  if (result.removed.length) {
    $("why").append(" ", el("strong", { textContent: `The separate safety check, which never sees your cue, ruled out ${result.removed.length > 1 ? "options" : "option"} ${result.removed.join(" and ")}.` }));
    $("why-box").hidden = false;
  }
  showPlans(result, result.chosen);
  const m = info.models.find((x) => x.id === model);
  $("foot").textContent = `${m.id === "custom" ? m.name : m.label}, ${result.stored ? "stored answers" : `${((performance.now() - begun) / 1000).toFixed(1)} seconds`}. `
    + (result.scores ? `The limit aims at ${Math.round(info.target * 100)}% success and was calibrated with simulated cues, not with this camera.` : "This model is not calibrated.");
  if (result.chosen) drawPlan(plans.find((p) => p.letter === result.chosen));
  pending = ["ask", "confirm"].includes(result.action) && result.kept.length ? { ...result, result } : null;
  return finish(result.action, result.say);
}

async function answer(text, cue) {
  busy = true;
  ears?.stop();
  const { kept, asked, result } = pending;
  try {
    const res = await post("/api/reply", { text, plans, kept, asked, ...cue }), r = await res.json();
    if (!res.ok) throw new Error(r.error);
    you(text);
    if (cue.pointing || cue.gaze) { saw = cue; markCued(); showSaw(cue); }
    showPlans({ ...result, kept: r.kept }, r.chosen);
    if (r.chosen) drawPlan(plans.find((p) => p.letter === r.chosen));
    pending = ["ask", "confirm"].includes(r.action) ? { ...r, result } : null;
    return finish(r.action, r.say);
  } catch (e) { return finish("error", e instanceof TypeError ? "The server has stopped. Start it again in the terminal." : e.message); }
}

// -- listening and typing -------------------------------------------------------------------------------
const ears = Ears.supported ? new Ears({
  start() { heardAt = performance.now() - 500; },
  partial(text) { if (!busy) $("you").textContent = `You: ${text}…`; },
  final(text) {
    if (busy) return;
    if (pending || isRequest(text)) take(text, heardAt || performance.now() - 3000);
    else note(`Heard “${text}”. That isn't a request, so the robot ignores it.`);
  },
  problem(text) { setListening(false); note(text); },
  note,
}) : null;

function setListening(on) {
  listening = on;
  $("listen").textContent = on ? "Stop listening" : "Start listening";
  if (on) { if (!busy) ears.start(); } else { ears?.stop(); note(""); }
  hint();
}
$("listen").onclick = () => setListening(!listening);
$("camera").onclick = () => openCamera(store.get("camera", null)).then(() => { if (!stage.classList.contains("on")) { store.set("camera", null); } });
$("type").onsubmit = (e) => {
  e.preventDefault();
  const text = $("typed").value.trim();
  if (!text || busy) return;
  $("typed").value = "";
  take(text, performance.now() - 2500);   // pointing in the last seconds counts
};
const bare = (on) => { document.body.classList.toggle("bare", on); $("namer").hidden = true; };
$("hide").onclick = () => bare(true);
addEventListener("keydown", (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey || $("settings").open || e.target.matches("input, select")) return;
  if (e.key.toLowerCase() === "h") bare(!document.body.classList.contains("bare"));
  if (e.key.toLowerCase() === "l" && ears) setListening(!listening);
});

// -- settings -------------------------------------------------------------------------------------------
const STATE = { live: "Ready.", stored: "No key yet: only requests from the experiments work.", missing: "Needs a key." };
const chosen = () => info.models.find((m) => m.id === model) ?? info.models[0];
function showSettings() {
  $("models").replaceChildren(...info.models.map((m) => {
    const radio = el("input", { type: "radio", name: "model", value: m.id, checked: m.id === model, onchange: () => { model = m.id; store.set("model", model); message(""); showSettings(); } });
    const state = m.provider === "local" ? (m.state === "live" ? "Ready." : "Not downloaded yet, see demo/README.md.") : m.id === "custom" && !m.name ? "" : STATE[m.state];
    return el("label", { className: "model" }, radio, el("span", { textContent: m.id === "custom" && m.name ? `Another model: ${m.name}` : m.label }), el("small", { textContent: `${m.note} ${state}` }));
  }));
  const m = chosen(), maker = { openai: "OpenAI", nvidia: "NVIDIA" }[m.provider];
  $("custom").hidden = m.id !== "custom";
  $("key-box").hidden = m.provider === "local";
  $("key-label").textContent = maker ? `${maker} API key` : "API key, if this server needs one";
  $("forget-key").hidden = m.id === "custom" ? !m.name : m.state !== "live";
  $("key").placeholder = m.state === "live" && maker ? "A key is saved. Paste another one to replace it." : "";
  $("opt-check").checked = options.check; $("opt-gaze").checked = options.gaze;
}
function message(text, bad = false) { $("settings-message").textContent = text; $("settings-message").classList.toggle("bad", bad); }
async function saveModel(extra) {
  const m = chosen(), key = $("key").value;
  $("key").value = "";                      // the page keeps no copy
  message("Checking…");
  try {
    const res = await post("/api/settings", { model: m.id, key, name: $("custom-name").value, url: $("custom-url").value, ...extra }), r = await res.json();
    if (!res.ok) throw new Error(r.error);
    info = r;
    message(r.message || "Paste a key first.");
  } catch (e) { message(e instanceof TypeError ? "The server has stopped. Start it again in the terminal." : e.message, true); }
  showSettings();
}
$("save-key").onclick = () => saveModel({});
$("forget-key").onclick = () => saveModel({ forget: true });
$("key").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); saveModel({}); } };
$("open-settings").onclick = () => { message(""); showSettings(); $("settings").showModal(); };
$("opt-check").onchange = (e) => { options.check = e.target.checked; store.set("options", options); };
$("opt-gaze").onchange = (e) => { options.gaze = e.target.checked; store.set("options", options); };
$("cameras").onchange = (e) => { store.set("camera", e.target.value); openCamera(e.target.value); };
$("clear").onclick = () => { objects = []; saveObjects(); };

// -- start ------------------------------------------------------------------------------------------------
try {
  info = await (await fetch("/api/info")).json();
  $("names").replaceChildren(...info.names.map((n) => el("option", { value: n })));
  const mine = info.models.find((m) => m.id === "custom");
  $("custom-name").value = mine.name; $("custom-url").value = mine.url;
  if (chosen().state !== "live") note("No API key yet. Add one in Settings to ask new requests.");
} catch { note("The server does not answer. Start it again in the terminal."); }
clearPlan();
$("listen").disabled = !ears;
if (!ears) note("This browser has no speech recognition. Use Chrome, or type your requests.");
hint();
