// Book Explorer (chapter_pack.py; ui_shell.show_chapters on the device): a
// chapter of the student's own CBSE book as a picture and a story, a mind map
// of its big ideas, and five questions -- Google's "Learn Your Way" idea.

import * as api from "../api.js";
import { go } from "../nav.js";
import { at, confetti, h, toast } from "../ui.js";
import { progress, state } from "../state.js";
import { speaker } from "../voice.js";
import { frame } from "../shell.js";
import { Mascot } from "../mascot.js";
import { drawVisual } from "../visual.js";

const SUBJECT_ICON = { Maths: "🔢", Science: "🔬", "Social Science": "🌏", English: "🔤", Physics: "⚛️",
  Chemistry: "🧪", Biology: "🧬", History: "🏛️", Geography: "🗺️", Economics: "💰", "Political Science": "🏛️",
  Accountancy: "📒", "Business Studies": "💼", "Computer Science": "💻", Psychology: "🧠", Sociology: "👥" };
const icon = (s) => SUBJECT_ICON[s] || "📘";
const say = (text, tone = "warm") => { speaker.stop(); speaker.say(text, "en", tone); };

let chapterList = null;

export async function chapters({ subject = null } = {}) {
  const screen = frame("learn", "Book Explorer");
  try {
    ({ chapters: chapterList } = await api.get(`/api/profiles/${state.profile.id}/chapters`));
  } catch (err) { return toast(err.message); }
  if (!chapterList.length) {
    screen.appendChild(at(h("div", { class: "quiz-card" }, h("div", { class: "big", text: "📚" }),
      h("b", { text: "No books here yet" }), h("small", { text: "Liza has books for Classes 6 to 12 so far." })), 150, 90, 500, 300));
    return;
  }
  const subjects = [...new Set(chapterList.map((c) => c.subject))];
  subject = subjects.includes(subject) ? subject : subjects[0];
  const side = at(h("div", { class: "play-side" }), 14, 74, 172, 330);
  for (const s of subjects) {
    const pill = side.appendChild(h("button", { class: s === subject ? "on" : "", onclick: () => chapters({ subject: s }) },
      h("span", { class: "pic", text: icon(s) }), h("b", { text: s }),
      h("i", { text: String(chapterList.filter((c) => c.subject === s).length) })));
    pill.style.setProperty("--c", "#DB2777");
  }
  screen.appendChild(side);
  const grid = at(h("div", { class: "chapter-grid" }), 198, 74, 588, 330);
  for (const c of chapterList.filter((x) => x.subject === subject)) {
    grid.appendChild(h("button", { class: "chapter-card", onclick: () => go("explore", { subject, chapter: c.chapter, title: c.title }) },
      h("span", { text: String(c.chapter) }), h("b", { text: c.title })));
  }
  screen.appendChild(grid);
  if (!chapters.greeted) {
    chapters.greeted = true;
    say("Pick a chapter from your book, and I'll turn it into a story, a picture and a quiz for you!", "excited");
  }
}

export async function explore({ subject, chapter, title = "", view = "story", pack = null }) {
  const screen = frame("learn", `${icon(subject)}  Chapter ${chapter}`);
  if (!pack) {
    // The first time anyone opens a chapter Liza reads it (about 15 s); after that it is instant.
    const wait = at(h("div", { class: "explore-wait" }, h("b", { text: "Liza is reading the chapter..." }),
      h("small", { text: title })), 260, 150, 470, 160);
    const liza = new Mascot(screen, { left: 60, top: 100, width: 180, height: 240 });
    liza.set("thinking");
    screen.appendChild(wait);
    try {
      pack = await api.get(`/api/profiles/${state.profile.id}/chapters/${encodeURIComponent(subject)}/${chapter}`);
    } catch (err) { wait.remove(); return toast(err.message || "Liza could not read it just now."); }
    if (!wait.isConnected) return;
    return explore({ subject, chapter, title, view, pack });
  }
  const open = (v) => explore({ subject, chapter, title, view: v, pack });
  const tabs = at(h("div", { class: "explore-tabs" },
    h("button", { class: "back", text: "‹ Chapters", onclick: () => go("chapters", { subject }) }),
    ...[["story", "📖 Story"], ["ideas", "🧠 Big ideas"], ["quiz", "❓ Quiz"]].map(([v, label]) =>
      h("button", { class: v === view ? "on" : "", text: label, onclick: () => open(v) }))), 14, 72, 772, 44);
  screen.appendChild(tabs);
  screen.appendChild(at(h("div", { class: "explore-title", text: pack.title }), 14, 120, 772, 28));
  ({ story, ideas, quiz })[view](screen, pack, { subject, chapter, open });
}

function story(screen, pack, where) {
  const made = drawVisual({ ...pack.visual, emoji: pack.ideas.map((i) => i.emoji).slice(0, 3).join("") }, 320, 236);
  screen.appendChild(at(h("div", { class: "vis-card", style: { "--c": "#0EA5E9" } }, made.el), 14, 152, 336, 252));
  screen.appendChild(at(h("div", { class: "explore-story", text: pack.story }), 362, 152, 424, 196));
  const read = at(h("button", { class: "pill-btn go", onclick: () => say(pack.story) }, "🔊  Read it to me"), 362, 356, 200, 46);
  const next = at(h("button", { class: "pill-btn", onclick: () => where.open("ideas") }, "Big ideas ›"), 576, 356, 210, 46);
  screen.append(read, next);
  say(`${pack.title}. ${pack.story}`);
}

function ideas(screen, pack, where) {
  // A mind map: the chapter in the middle, its big ideas around it. Tap one and Liza explains it.
  const box = at(h("div", { class: "mindmap" }), 14, 152, 772, 202);
  const W = 772, H = 202, cx = W / 2, cy = H / 2;
  const n = pack.ideas.length;
  const lines = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  lines.setAttribute("viewBox", `0 0 ${W} ${H}`);
  lines.setAttribute("class", "mm-lines");
  box.appendChild(lines);
  box.appendChild(at(h("div", { class: "mm-centre", text: pack.title }), cx - 110, cy - 34, 220, 68));
  pack.ideas.forEach((idea, i) => {
    const a = -Math.PI / 2 + (i * 2 * Math.PI) / n;
    const x = cx + Math.cos(a) * (W / 2 - 110), y = cy + Math.sin(a) * (H / 2 - 30);
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    Object.entries({ x1: cx, y1: cy, x2: x, y2: y }).forEach(([k, v]) => line.setAttribute(k, v));
    lines.appendChild(line);
    const node = at(h("button", { class: "mm-node", style: { "--i": i } }, h("span", { text: idea.emoji }), h("b", { text: idea.idea })),
      x - 95, y - 26, 190, 52);
    node.onclick = () => {
      box.querySelectorAll(".mm-node").forEach((b) => b.classList.remove("on"));
      node.classList.add("on");
      detail.textContent = `${idea.emoji}  ${idea.detail}`;
      say(`${idea.idea}. ${idea.detail}`);
    };
    box.appendChild(node);
  });
  screen.appendChild(box);
  const detail = at(h("div", { class: "game-why-box guide", text: "Tap an idea and I'll explain it." }), 14, 362, 560, 40);
  screen.appendChild(detail);
  screen.appendChild(at(h("button", { class: "pill-btn go", onclick: () => where.open("quiz") }, "Quiz time ›"), 586, 358, 200, 46));
  say(`Here are the big ideas of ${pack.title}. Tap one and I'll tell you about it.`);
}

function quiz(screen, pack, where, index = 0, score = 0) {
  const qs = pack.questions;
  if (index >= qs.length) {
    const stars = score >= qs.length ? 3 : score >= qs.length - 1 ? 2 : score >= 2 ? 1 : 0;
    progress("chapter", `${where.subject} ${where.chapter}`, { detail: pack.title, score, out_of: qs.length });
    screen.appendChild(at(h("div", { class: "quiz-card" }, h("div", { class: "big", text: stars === 3 ? "🏆" : "📘" }),
      h("b", { text: `${score} out of ${qs.length}` }),
      h("div", { class: "trace-stars" }, ...[0, 1, 2].map((i) => h("span", { class: i < stars ? "on" : "", text: i < stars ? "★" : "☆" }))),
      h("small", { text: stars === 3 ? "You know this chapter!" : "Read the story again, then try once more." })), 190, 152, 420, 250));
    if (stars) confetti();
    say(stars === 3 ? `Amazing! You know ${pack.title}!` : `Well done! ${score} out of ${qs.length}. Shall we read the story once more?`, "excited");
    return;
  }
  const q = qs[index];
  screen.querySelectorAll(".xq").forEach((e) => e.remove());
  const mark = (el) => { el.classList.add("xq"); screen.appendChild(el); return el; };
  mark(at(h("div", { class: "explore-q", text: `${index + 1}/${qs.length}   ${q.prompt}` }), 14, 152, 772, 64));
  let tried = false;
  q.options.forEach((option, i) => {
    const btn = mark(at(h("button", { class: "choice-btn stack", text: option, style: { borderColor: "#0EA5E9" } }),
      14 + (i % 2) * 392, 224 + Math.floor(i / 2) * 66, 380, 56));
    btn.onclick = () => {
      if (btn.disabled) return;
      if (option !== q.answer) {
        btn.disabled = true;
        btn.classList.add("wrong");
        say(tried ? `It's ${q.answer}. ${q.why}` : "Not quite. Have another look!", "gentle");
        if (tried) return setTimeout(() => quiz(screen, pack, where, index + 1, score), 3200);
        tried = true;
        return;
      }
      btn.classList.add("right");
      if (q.why) mark(at(h("div", { class: "game-why", text: q.why }), 14, 362, 772, 30));
      say(["Yes!", "Correct!", "Well done!"][index % 3] + " " + (q.why || ""), "excited");
      setTimeout(() => quiz(screen, pack, where, index + 1, score + (tried ? 0 : 1)), 2400);
    };
  });
  speaker.stop();
  speaker.say(q.prompt, "en", "curious");
}
