// The picture beside a game question (game_bank: q.visual). Puzzle drawings are
// made here from the numbers, never by a model, so a robot grid or a number
// machine is always exactly right. kg_games.py draws the same on the device.
//
//   const v = drawVisual(q.visual, 340, 250);  screen.appendChild(at(v.el, ...));
//   v.reveal()   -- after the answer: the robot walks, the frog hops, heights show.

import { h } from "./ui.js";

const BASE = (window.LIZA_CONFIG && window.LIZA_CONFIG.apiBase || "").replace(/\/$/, "");
const NS = "http://www.w3.org/2000/svg";
const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const sleep = (ms) => new Promise((r) => setTimeout(r, calm() ? 0 : ms));

function svg(w, hgt) {
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", `0 0 ${w} ${hgt}`);
  s.setAttribute("width", w);
  s.setAttribute("height", hgt);
  return s;
}
function put(parent, tag, attrs = {}, text = null) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== null) e.textContent = text;
  parent.appendChild(e);
  return e;
}
const chips = (labels) => h("div", { class: "vis-chips" }, ...labels.map((t) => h("span", { class: "vis-chip", text: t })));
const light = (chipRow, i) => [...chipRow.children].forEach((c, j) => c.classList.toggle("on", j === i));

const TURN = { right: ["↻", 1], left: ["↺", -1], around: ["⟲", 2] };
const ARROW = { up: "↑", down: "↓", right: "→", left: "←" };

const DRAW = {
  // A robot in a compass, and the turns it will make.
  robot(v, w, hgt) {
    const s = svg(w, hgt - 54), cx = w / 2, cy = (hgt - 54) / 2, r = Math.min(cx, cy) - 26;
    put(s, "circle", { cx, cy, r, class: "vis-ring" });
    ["N", "E", "S", "W"].forEach((d, i) => {
      const a = (i * Math.PI) / 2;
      put(s, "text", { x: cx + Math.sin(a) * (r + 15), y: cy - Math.cos(a) * (r + 15) + 6, class: "vis-dir" }, d);
    });
    const arrow = put(s, "g", { class: "vis-turn" });
    put(arrow, "line", { x1: cx, y1: cy, x2: cx, y2: cy - r + 8, class: "vis-arrow" });
    put(arrow, "path", { d: `M${cx - 11} ${cy - r + 22} L${cx} ${cy - r + 4} L${cx + 11} ${cy - r + 22} Z`, class: "vis-head" });
    put(s, "text", { x: cx, y: cy + 15, class: "vis-emoji", "font-size": 40 }, "🤖");
    let face = v.face * 90;
    arrow.style.transformOrigin = `${cx}px ${cy}px`;
    arrow.style.transform = `rotate(${face}deg)`;
    const row = chips(v.moves.map((m) => `${TURN[m][0]} ${m}`));
    return {
      el: h("div", { class: "vis-col" }, s, row),
      async reveal() {
        for (const [i, m] of v.moves.entries()) {
          light(row, i);
          face += TURN[m][1] * 90;
          arrow.style.transform = `rotate(${face}deg)`;
          await sleep(650);
        }
      },
    };
  },

  // A number line: the frog starts at v.start and hops.
  line(v, w, hgt) {
    const s = svg(w, hgt - 54), pad = 18, y = (hgt - 54) * 0.62, unit = (w - 2 * pad) / v.max;
    const X = (n) => pad + n * unit;
    put(s, "line", { x1: pad, y1: y, x2: w - pad, y2: y, class: "vis-axis" });
    for (let n = 0; n <= v.max; n++) {
      // Every fifth number, and the start -- but not a fifth right beside the start, where they would collide.
      const big = n === v.start || (n % 5 === 0 && Math.abs(n - v.start) > 1);
      put(s, "line", { x1: X(n), y1: y - (big ? 8 : 4), x2: X(n), y2: y + (big ? 8 : 4), class: "vis-tick" });
      if (big) put(s, "text", { x: X(n), y: y + 26, class: n === v.start ? "vis-num on" : "vis-num" }, String(n));
    }
    const frog = put(s, "text", { x: X(v.start), y: y - 12, class: "vis-emoji", "font-size": 30 }, "🐸");
    const row = chips(v.hops.map((n) => (n > 0 ? `+${n}` : `−${-n}`)));
    return {
      el: h("div", { class: "vis-col" }, s, row),
      async reveal() {
        let at = v.start;
        for (const [i, n] of v.hops.entries()) {
          light(row, i);
          const to = at + n, mid = (X(at) + X(to)) / 2, top = y - 30 - Math.abs(n) * unit * 0.35;
          put(s, "path", { d: `M${X(at)} ${y - 4} Q${mid} ${top} ${X(to)} ${y - 4}`, class: n > 0 ? "vis-hop" : "vis-hop back" });
          frog.setAttribute("x", X(to));
          at = to;
          await sleep(650);
        }
        put(s, "text", { x: X(at), y: y + 46, class: "vis-num end" }, `= ${at}`);
      },
    };
  },

  // A 10 x 10 grid, (0, 0) bottom left, and the robot's moves.
  grid(v, w, hgt) {
    // The moves go down the right-hand side, so the grid can use the full height.
    const gw = w - 64, cell = Math.floor(Math.min((gw - 22) / 10, (hgt - 22) / 10));
    const left = 18, top = 2;
    const s = svg(gw, hgt);
    const X = (x) => left + x * cell + cell / 2, Y = (y) => top + (9 - y) * cell + cell / 2;
    for (let i = 0; i < 10; i++) {
      for (let j = 0; j < 10; j++) put(s, "rect", { x: left + i * cell, y: top + j * cell, width: cell, height: cell, class: (i + j) % 2 ? "vis-cell" : "vis-cell alt" });
      put(s, "text", { x: X(i), y: top + 10 * cell + 14, class: "vis-axisnum" }, String(i));
      put(s, "text", { x: left - 9, y: Y(i) + 4, class: "vis-axisnum" }, String(i));
    }
    const [sx, sy] = v.start;
    put(s, "rect", { x: left + sx * cell + 1, y: top + (9 - sy) * cell + 1, width: cell - 2, height: cell - 2, class: "vis-startcell" });
    const bot = put(s, "text", { x: X(sx), y: Y(sy) + cell * 0.32, class: "vis-emoji", "font-size": Math.round(cell * 0.9) }, "🤖");
    const row = chips(v.moves.map(([way, n]) => `${ARROW[way]} ${n}`));
    row.classList.add("down");
    return {
      el: h("div", { class: "vis-row" }, s, row),
      async reveal() {
        let x = sx, y = sy;
        for (const [i, [way, n]] of v.moves.entries()) {
          light(row, i);
          const [dx, dy] = { up: [0, 1], down: [0, -1], right: [1, 0], left: [-1, 0] }[way];
          put(s, "line", { x1: X(x), y1: Y(y), x2: X(x + dx * n), y2: Y(y + dy * n), class: "vis-path" });
          x += dx * n; y += dy * n;
          bot.setAttribute("x", X(x)); bot.setAttribute("y", Y(y) + cell * 0.32);
          await sleep(650);
        }
      },
    };
  },

  // A number machine: start -> each step -> ?
  machine(v) {
    // Each arrow stays with the box after it, so a wrapped line never ends in →.
    const step = (inner) => h("span", { class: "vis-step" }, h("span", { class: "vis-to", text: "→" }), inner);
    const parts = [h("span", { class: "vis-ball", text: String(v.start) })];
    for (const s of v.steps) parts.push(step(h("span", { class: "vis-gear", text: `⚙️ ${s}` })));
    if (v.times) parts.push(h("span", { class: "vis-times", text: `× ${v.times} times` }));
    parts.push(step(h("span", { class: "vis-ball ask", text: "?" })));
    return { el: h("div", { class: "vis-flow" }, ...parts) };
  },

  // A pattern of tiles ending in ?
  tiles(v) {
    return { el: h("div", { class: `vis-tiles${v.items.length > 5 ? " many" : ""}` },
      ...v.items.map((t) => h("span", { class: t === "?" ? "vis-tile ask" : "vis-tile", text: t }))) };
  },

  // Place-value boxes: what the clues give, and the digit to find.
  digits(v) {
    return { el: h("div", { class: "vis-col" },
      h("div", { class: "vis-digits" }, ...v.places.map((p, i) => h("div", { class: "vis-digit" },
        h("span", { class: v.known[i] === "?" ? "ask" : "", text: v.known[i] }), h("small", { text: p })))),
      h("div", { class: "vis-note", text: v.note || "" })) };
  },

  // People in a row; after the answer they stand at their true heights.
  people(v) {
    const figures = v.names.map((n) => h("div", { class: "vis-person" }, h("b", { text: "?" }), h("span", { class: "vis-body", text: "🧍" }), h("small", { text: n })));
    return {
      el: h("div", { class: "vis-people" }, ...figures),
      async reveal() {
        v.names.forEach((n, i) => {
          const rank = v.order.indexOf(n), f = figures[i];
          f.querySelector(".vis-body").style.fontSize = `${92 - rank * 16}px`;
          f.querySelector("b").textContent = rank === 0 ? "tallest" : rank === v.order.length - 1 ? "shortest" : "";
        });
      },
    };
  },

  // Binary as light bulbs: on = 1, with what each place is worth.
  bulbs(v) {
    const bits = [...v.bits], n = bits.length;
    return { el: h("div", { class: "vis-bulbs" }, ...bits.map((b, i) => h("div", { class: b === "1" ? "vis-bulb on" : "vis-bulb" },
      h("span", { text: "💡" }), h("b", { text: b }), h("small", { text: String(2 ** (n - 1 - i)) })))) };
  },

  // The AI project cycle, the stage asked about as ?
  cycle(v) {
    const [a, b, c, d] = v.stages.map((t) => h("div", { class: t === "?" ? "vis-stage ask" : "vis-stage", text: t }));
    return { el: h("div", { class: "vis-cycle" }, a, h("span", { class: "vis-to", text: "→" }), b,
      h("span", { class: "vis-to up", text: "↑" }), h("span"), h("span", { class: "vis-to", text: "↓" }),
      d, h("span", { class: "vis-to", text: "←" }), c) };
  },

  emoji(v) {
    return { el: h("div", { class: `vis-emojis n${v.items.length}` }, ...v.items.map((e, i) => h("span", { text: e, style: { animationDelay: `${i * 0.25}s` } }))) };
  },

  // A real photo, or a drawn story scene. The emoji shows until it has come
  // (a scene can take a minute to draw the first time anyone sees it).
  photo(v) {
    const holder = h("div", { class: "vis-photo" }, h("span", { class: "vis-wait", text: v.emoji || "🖼️" }));
    if (v.src) {
      let tries = 0;
      const load = () => {
        const im = new Image();
        im.alt = "";
        im.onload = () => holder.replaceChildren(im);
        im.onerror = () => { if (++tries < 15 && holder.isConnected) setTimeout(load, 6000); };
        im.src = BASE + v.src;
      };
      load();
    }
    return { el: holder };
  },
};
DRAW.scene = DRAW.photo;

// The drawing for one question, w x hgt, or null for a kind not known here.
export function drawVisual(v, w, hgt) {
  const draw = v && DRAW[v.kind];
  if (!draw) return null;
  const made = draw(v, w, hgt);
  made.el.classList.add("vis");
  made.el.style.width = `${w}px`;
  made.el.style.height = `${hgt}px`;
  return made;
}
