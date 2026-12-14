// Little learners (the device's kg_path.py): tracing letters, and today's path.
//
// Tracing: the guides and target points are baked from the device's
// tracing.py (tools/build_trace.py -> data/trace/), and score() below is
// tracing.score line for line, so a letter passes here exactly when it would
// on the device. Nothing goes to the server but the progress row, so it
// works with no internet too.

import * as api from "../api.js";
import { go } from "../nav.js";
import { at, clear, h, stage, toast } from "../ui.js";
import { progress, state } from "../state.js";
import { speaker } from "../voice.js";
import { cheer, notebook, pill } from "./workbook.js";

const ROW3 = [[44, 204], [320, 480], [596, 756]];
const PAD = [260, 92];
const AUTO_CHECK_MS = 1300;
const cache = {};

async function set(key) {
  if (!cache[key]) {
    cache[key] = Promise.all([
      fetch(`data/trace/${key}.json`).then((r) => r.json()),
      fetch("data/trace/rules.json").then((r) => r.json()),
      new Promise((ok, fail) => { const i = new Image(); i.onload = () => ok(i); i.onerror = fail; i.src = `data/trace/${key}.png`; }),
    ]).catch((err) => { delete cache[key]; throw err; });
  }
  return cache[key];
}

// tracing.sets: English, numbers, and the student's home language.
function sets() {
  const home = (state.profile && state.profile.language) || "hi";
  return ["en", "num", home];
}

// tracing._dense
function dense(strokes, STEP) {
  const points = [];
  for (const stroke of strokes) {
    stroke.forEach(([x, y], i) => {
      if (i) {
        const [px, py] = stroke[i - 1];
        const n = Math.floor(Math.hypot(x - px, y - py) / (STEP / 2));
        for (let k = 1; k <= n; k++) points.push([px + (x - px) * k / (n + 1), py + (y - py) * k / (n + 1)]);
      }
      points.push([x, y]);
    });
  }
  return points;
}

// tracing.score
export function score(targets, strokes, R) {
  const { STEP, PEN, STRAY, PASS_COVER, PASS_STRAY } = R;
  const points = dense(strokes, STEP);
  if (!targets.length || !points.length) return { cover: 0, stray: points.length ? 1 : 0, stars: 0 };
  const cell = (x, y) => `${Math.floor(x / STEP)},${Math.floor(y / STEP)}`;
  const inked = new Set();
  const reach = Math.floor(PEN / STEP) + 1;
  for (const [x, y] of points) {
    const cx = Math.floor(x / STEP), cy = Math.floor(y / STEP);
    for (let dx = -reach; dx <= reach; dx++) {
      for (let dy = -reach; dy <= reach; dy++) {
        if (Math.hypot(dx * STEP, dy * STEP) <= PEN) inked.add(`${cx + dx},${cy + dy}`);
      }
    }
  }
  const cells = new Set(targets.map(([x, y]) => cell(x, y)));
  const cover = targets.filter(([x, y]) => inked.has(cell(x, y))).length / targets.length;
  const far = Math.floor(STRAY / STEP) + 1;
  let strayCount = 0;
  for (const [x, y] of points) {
    const cx = Math.floor(x / STEP), cy = Math.floor(y / STEP);
    let near = false;
    for (let dx = -far; dx <= far && !near; dx++) {
      for (let dy = -far; dy <= far && !near; dy++) near = cells.has(`${cx + dx},${cy + dy}`);
    }
    if (!near) strayCount++;
  }
  const stray = strayCount / points.length;
  const passed = cover >= PASS_COVER && stray <= PASS_STRAY;
  const stars = !passed ? 0 : cover >= 0.9 ? 3 : cover >= 0.8 ? 2 : 1;
  return { cover: Math.round(cover * 1000) / 1000, stray: Math.round(stray * 1000) / 1000, stars };
}

let traceBack = "kg";

export async function trace({ key = "en", index = 0, back = null } = {}) {
  if (back) traceBack = back;
  speaker.stop();
  const keys = sets();
  if (!keys.includes(key)) key = "en";
  let data, R, sheet;
  try {
    [data, R, sheet] = await set(key);
  } catch (_) {
    toast("The letters could not be loaded.");
    return;
  }
  const letters = data.letters;
  index = ((index % letters.length) + letters.length) % letters.length;
  const char = letters[index];
  const targets = [];
  const flat = data.targets[index];
  for (let i = 0; i < flat.length; i += 2) targets.push([flat[i], flat[i + 1]]);

  clear();   // (a screen drawn here, not through go(), must replace the last one)
  const { screen } = notebook("Trace it!", "Go over the grey letter with your finger");
  screen.appendChild(at(h("div", { class: "wb-badge", style: { background: "#E11D48" } }, h("span", { text: "✏️" })), 38, 22, 50, 50));

  // One card per set down the left.
  const labels = await Promise.all(keys.map((k) => set(k).then(([d]) => d.label).catch(() => k)));
  keys.forEach((k, i) => {
    const card = h("button", { class: `trace-set${k === key ? " on" : ""}`, text: labels[i],
      onclick: () => trace({ key: k }) });
    screen.appendChild(at(card, 40, 100 + i * 74, 170, 62));
  });

  // The square to trace in: the guide, then a canvas for the ink over it.
  const box = data.box;
  const frame = at(h("div", { class: "trace-frame" }), PAD[0] - 8, PAD[1] - 8, box + 16, box + 16);
  screen.appendChild(frame);
  const canvas = h("canvas", { class: "trace-pad", width: box, height: box });
  screen.appendChild(at(canvas, PAD[0], PAD[1], box, box));
  const ctx = canvas.getContext("2d");
  const strokes = [];
  let done = false, nudged = false, timer = null;

  function paint() {
    ctx.clearRect(0, 0, box, box);
    ctx.drawImage(sheet, (index % data.cols) * box, Math.floor(index / data.cols) * box, box, box, 0, 0, box, box);
    ctx.strokeStyle = ctx.fillStyle = "#E11D48";
    ctx.lineWidth = 22;
    ctx.lineCap = ctx.lineJoin = "round";
    for (const s of strokes) {
      ctx.beginPath();
      if (s.length === 1) { ctx.arc(s[0][0], s[0][1], 11, 0, 2 * Math.PI); ctx.fill(); continue; }
      ctx.moveTo(s[0][0], s[0][1]);
      for (const [x, y] of s.slice(1)) ctx.lineTo(x, y);
      ctx.stroke();
    }
  }
  const point = (e) => {
    const r = canvas.getBoundingClientRect();
    return [Math.min(box, Math.max(0, (e.clientX - r.left) * box / r.width)),
      Math.min(box, Math.max(0, (e.clientY - r.top) * box / r.height))];
  };
  canvas.addEventListener("pointerdown", (e) => {
    if (done) return;
    clearTimeout(timer);
    canvas.setPointerCapture(e.pointerId);
    strokes.push([point(e)]);
    paint();
  });
  canvas.addEventListener("pointermove", (e) => {
    if (done || !canvas.hasPointerCapture(e.pointerId) || !strokes.length) return;
    const s = strokes[strokes.length - 1], p = point(e), last = s[s.length - 1];
    if (Math.abs(p[0] - last[0]) + Math.abs(p[1] - last[1]) < 3) return;
    s.push(p);
    paint();
  });
  canvas.addEventListener("pointerup", () => { if (!done) timer = setTimeout(check, AUTO_CHECK_MS); });

  // Stars, and which letter of how many.
  screen.appendChild(at(h("div", { class: "trace-count", text: `${index + 1} of ${letters.length}` }), 600, 102, 120));
  const stars = at(h("div", { class: "trace-stars" }), 590, 172, 140);
  screen.appendChild(stars);
  const showStars = (n) => stars.replaceChildren(...[0, 1, 2].map((i) => h("span", { class: i < n ? "on" : "", text: i < n ? "★" : "☆" })));
  showStars(0);
  const wipe = () => { strokes.length = 0; done = false; showStars(0); paint(); };
  screen.appendChild(at(h("button", { class: "trace-clear", text: "Clear", onclick: wipe }), 600, 290, 120, 50));

  const next = () => trace({ key, index: index + 1 });
  pill(screen, ROW3[0], "Back", () => (traceBack === "path" ? go("path") : go(traceBack)), { arrow: "left" });
  pill(screen, ROW3[1], "Say it again", () => trace({ key, index }), { primary: true });
  pill(screen, ROW3[2], "Next", next, { arrow: "right" });

  function check() {
    const result = score(targets, strokes, R);
    if (result.stars) {
      done = true;
      showStars(result.stars);
      cheer(PAD[0] + box / 2, PAD[1] + box / 2, 16, 140);
      progress("trace", `${key}:${char}`, { score: result.stars, out_of: 3 });
      speaker.say(result.stars === 3 ? "Wonderful!" : "Well done!", "en", "excited");
      setTimeout(() => { if (canvas.isConnected) next(); }, 2200);
    } else if (result.stray > R.PASS_STRAY && result.cover > 0.5) {
      speaker.say("Stay on the grey letter. Let's try again!", "en", "gentle");
      wipe();
    } else if (result.cover > 0.3 && !nudged) {
      nudged = true;
      speaker.say("Almost! Go over the rest of the grey.", "en", "encouraging");
    }
  }

  paint();
  if (key === "en") { speaker.say(`Let's trace the letter ${char}!`, "en", "excited"); speaker.say("Go over the grey letter with your finger.", "en", "curious"); }
  else if (key === "num") speaker.say(`Let's trace the number ${char}!`, "en", "excited");
  else { speaker.say(char, undefined, "excited"); speaker.say("Go over it with your finger.", "en", "curious"); }
}

// ---------------------------------------------------------------------------
// Today's path (kg_path.PATH): five small things a day, each ticked off by
// the progress row its own screen already writes.
// ---------------------------------------------------------------------------

export const PATH = [
  ["trace", "Trace a letter", "✏️", "#E11D48"],
  ["letters", "Learn letters", "🔤", "#2563EB"],
  ["counting", "Count with me", "🔢", "#059669"],
  ["workbook", "Workbook page", "📒", "#F97316"],
  ["story", "Story time", "📖", "#B45309"],
];

export async function doneToday() {
  if (!state.profile) return new Set();
  try {
    const data = await api.get(`/api/profiles/${state.profile.id}/progress`);
    const kinds = (data.daily || {})[data.today] || {};
    return new Set(PATH.map(([k]) => k).filter((k) => kinds[k]));
  } catch (_) {
    return new Set();
  }
}

function openStep(kind) {
  if (kind === "trace") return trace({ key: "en", index: Math.floor(Date.now() / 86400000) % 26, back: "path" });
  if (kind === "letters") return go("kg-alphabet", { language: "en" });
  if (kind === "counting") return go("kg-numbers", {});
  if (kind === "workbook") return go("workbook");
  return go("kg-stories");
}

export async function path() {
  speaker.stop();
  const done = await doneToday();
  clear();
  const { screen } = notebook("Today's path", `${done.size} of ${PATH.length} done today`);
  screen.appendChild(at(h("div", { class: "wb-badge", style: { background: "#F59E0B" } }, h("span", { text: "⭐" })), 38, 22, 50, 50));
  const spots = [[110, 288], [250, 160], [400, 278], [550, 150], [690, 268]];
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 800 480");
  Object.assign(svg.style, { position: "absolute", left: 0, top: 0, width: "800px", height: "480px", pointerEvents: "none" });
  const road = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
  road.setAttribute("points", spots.map((p) => p.join(",")).join(" "));
  Object.entries({ fill: "none", stroke: "#FDE68A", "stroke-width": 26, "stroke-linecap": "round", "stroke-linejoin": "round" })
    .forEach(([k, v]) => road.setAttribute(k, v));
  svg.appendChild(road);
  screen.appendChild(svg);
  const upcoming = PATH.findIndex(([k]) => !done.has(k));
  PATH.forEach(([kind, label, picture, colour], i) => {
    const [cx, cy] = spots[i];
    const finished = done.has(kind);
    const stone = h("button", { class: `path-stone${finished ? " done" : ""}${i === upcoming ? " next" : ""}`,
      onclick: () => openStep(kind) },
    h("span", { class: "pic", text: picture }), finished ? h("span", { class: "star", text: "★" }) : null);
    stone.style.setProperty("--c", colour);   // (a custom property needs setProperty)
    screen.appendChild(at(stone, cx - 50, cy - 50, 100, 100));
    screen.appendChild(at(h("div", { class: "path-label", text: label }), cx - 70, cy + 64, 140));
  });
  pill(screen, ROW3[0], "Back", () => go("kg"), { arrow: "left" });
  if (upcoming < 0) {
    cheer(400, 230, 24, 200);
    speaker.say("You finished today's path! Five stars!", "en", "excited");
  } else {
    pill(screen, ROW3[2], "Start", () => openStep(PATH[upcoming][0]), { primary: true, arrow: "right" });
    speaker.say("Here is today's path!", "en", "excited");
    speaker.say(done.size ? `Next: ${PATH[upcoming][1].toLowerCase()}.` : "Let's start!", "en", "curious");
  }
}

// ---------------------------------------------------------------------------
// No internet (app.js, when the server cannot be reached at start): what
// still works with nothing from the server.
// ---------------------------------------------------------------------------

export function offline() {
  speaker.stop();
  clear();
  const { screen } = notebook("No internet right now", "These still work without it:");
  const choices = [
    ["✏️", "Trace letters", "#E11D48", () => trace({ back: "offline" })],
    ["📒", "Workbook", "#F97316", () => go("workbook")],
    ["🔤", "A to Z in order", "#D97706", () => go("kg-order")],
  ];
  choices.forEach(([picture, label, colour, open], i) => {
    const card = h("button", { class: "path-stone", style: { borderRadius: "22px" }, onclick: open },
      h("span", { class: "pic", text: picture }));
    card.style.setProperty("--c", colour);
    screen.appendChild(at(card, 110 + i * 220, 120, 140, 140));
    screen.appendChild(at(h("div", { class: "path-label", text: label }), 90 + i * 220, 272, 180));
  });
  pill(screen, ROW3[2], "Try again", () => location.reload(), { primary: true, arrow: "right" });
}
