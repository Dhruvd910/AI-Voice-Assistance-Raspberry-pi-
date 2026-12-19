// A problem for them to try, or two look-alikes side by side: teach_card.py's
// cards, drawn as the page rather than a picture, so the box she is saying can
// light up and their answer can go in the empty box. The card itself comes
// from the server (teach_card.parse); following the talk is done here, the
// same way teach_card.lit / bubble / heard do it on the device.

import { h } from "./ui.js";

const W = 760, H = 420;
const WORDS = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9,
  ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16,
  seventeen: 17, eighteen: 18, nineteen: 19, twenty: 20, thirty: 30, forty: 40, fifty: 50,
  sixty: 60, seventy: 70, eighty: 80, ninety: 90, hundred: 100, half: "1/2", quarter: "1/4",
};
const STOP = new Set(["the", "and", "this", "that", "with", "from", "your", "what", "many",
  "much", "how", "has", "have", "each", "into", "for", "are", "was"]);

const gcd = (a, b) => (b ? gcd(b, a % b) : Math.abs(a));

// A number written the way Python's str(Fraction(...)) writes it: "15", "3/2".
function key(text) {
  const t = String(text).replace(/,/g, "").trim();
  let m = t.match(/^(\d+)\/(\d+)$/);
  let n, d;
  if (m) { n = +m[1]; d = +m[2]; } else if ((m = t.match(/^(\d+)(?:\.(\d+))?$/))) {
    d = 10 ** (m[2] || "").length; n = +(m[1] + (m[2] || ""));
  } else return null;
  if (!d) return null;
  const g = gcd(n, d) || 1;
  return d / g === 1 ? String(n / g) : `${n / g}/${d / g}`;
}

// teach_card.numbers_in: every number in `text`, as keys; "twenty five" is 25.
export function numbersIn(text) {
  const found = [];
  let pending = null;
  const words = (String(text || "").toLowerCase().replace(/,/g, "")
    .match(/\d+(?:\.\d+)?(?:\/\d+)?|[a-z]+/g) || []).concat([""]);
  for (const word of words) {
    const value = /^\d/.test(word) ? key(word) : WORDS[word] !== undefined ? key(String(WORDS[word])) : null;
    if (value !== null && pending !== null && /^[a-z]+$/.test(word) && /^\d+$/.test(pending)
        && +pending >= 20 && +pending % 10 === 0 && /^\d$/.test(value)) {
      pending = String(+pending + +value);
      continue;
    }
    if (pending !== null) found.push(pending);
    pending = value;
  }
  return found;
}

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// 8 ÷ 1/2 with a real fraction in it, x^2 with a real power.
function mathHtml(text) {
  return esc(text)
    .replace(/(\d+)\s*\/\s*(\d+)/g, '<span class="tc-frac"><span>$1</span><span>$2</span></span>')
    .replace(/\^\{?(\w+)\}?/g, "<sup>$1</sup>")
    .replace(/\*/g, "×");
}

export class TeachCard {
  constructor(card) {
    this.card = { ...card, lit: [], given: "", right: null, bubble: "" };
    this.views = [];
  }

  // teach_card.describe, for what the page tells her is on the board.
  describe() {
    const c = this.card;
    if (c.kind === "difference") return `two things side by side to compare: ${c.sides[0].text} and ${c.sides[1].text}`;
    const labels = c.tiles.filter((t) => t.label).map((t) => t.label);
    let text = `a question for them to try: ${c.sum}` + (labels.length ? ` (the numbers are ${labels.join(", ")})` : "");
    if (c.given) text += `; they answered ${c.given}, ` + (c.right ? "which is right" : "which is not right yet");
    return text;
  }

  // A line she said (who "liza") or they said: true when the card changed.
  heard(text, who) {
    const c = this.card;
    if (!text) return false;
    if (who !== "liza") {
      if (c.kind !== "problem") return false;
      const nums = numbersIn(text);
      if (!nums.length) return false;
      const given = nums.includes(c.answer_value) ? c.answer_value : nums[nums.length - 1];
      const shown = given.includes("/") ? String(+given.split("/")[0] / +given.split("/")[1]) : given;
      const right = !!c.answer_value && given === c.answer_value;
      if (shown === c.given && right === c.right) return false;
      Object.assign(c, { given: shown, right, bubble: "" });
      return this.redraw();
    }
    let changed = false;
    const hits = this.lit(text);
    if (hits && hits.join() !== c.lit.join()) { c.lit = hits; changed = true; }
    const line = text.trim();
    if (line.endsWith("?") && line.length <= 70 && line !== c.bubble) { c.bubble = line; changed = true; }
    return changed ? this.redraw() : false;
  }

  lit(line) {
    const c = this.card;
    const said = new Set(numbersIn(line));
    const words = new Set((line.toLowerCase().match(/[a-zऀ-ॿ]{3,}/g) || []).filter((w) => !STOP.has(w)));
    if (c.kind === "difference") {
      const hits = c.sides.map((s, i) => {
        const mine = numbersIn(s.text);
        return mine.length && mine.every((n) => said.has(n)) ? i : -1;
      }).filter((i) => i >= 0);
      return hits.length === 1 ? hits : null;
    }
    const hits = [];
    c.tiles.forEach((t, i) => {
      if (t.type !== "num") return;
      const labelWords = (t.label.toLowerCase().match(/[a-zऀ-ॿ]{4,}/g) || []).filter((w) => !STOP.has(w));
      if (said.has(t.key) || words.has(t.text.toLowerCase()) || labelWords.some((w) => words.has(w))) hits.push(i);
    });
    return hits.length ? hits : null;
  }

  // The card drawn at its own 760x420 and scaled into a box w x h.
  mount(w, hgt) {
    const holder = h("div", { class: "tc-holder" });
    holder.style.width = `${w}px`;
    holder.style.height = `${hgt}px`;
    const view = { holder, w, h: hgt };
    this.views.push(view);
    this.paint(view);
    return holder;
  }

  redraw() {
    this.views = this.views.filter((v) => v.holder.isConnected);
    this.views.forEach((v) => this.paint(v));
    return true;
  }

  paint(view) {
    const c = this.card;
    const scale = Math.min(view.w / W, view.h / H);
    const card = h("div", { class: "tc-card" });
    card.style.transform = `translate(${(view.w - W * scale) / 2}px, ${(view.h - H * scale) / 2}px) scale(${scale})`;
    card.appendChild(h("div", { class: "tc-title", text: c.title }));
    let centres = [];
    if (c.kind === "difference") {
      const row = h("div", { class: "tc-sides" });
      c.sides.forEach((s, i) => {
        const side = h("div", { class: `tc-side${c.lit.includes(i) ? " lit" : ""}` },
          h("div", { class: "tc-math", html: mathHtml(s.text) }),
          s.note ? h("div", { class: "tc-note", text: s.note }) : null);
        row.appendChild(side);
      });
      card.appendChild(row);
      centres = [W * 0.27, W * 0.73];
    } else {
      const row = h("div", { class: `tc-tiles n${Math.min(c.tiles.length, 9)}` });
      c.tiles.forEach((t, i) => {
        if (t.type === "op") {
          row.appendChild(h("div", { class: "tc-op", text: t.text.replace("-", "−") }));
          return;
        }
        let cls = "tc-tile", text = t.text;
        if (t.type === "blank") {
          cls += c.given ? (c.right ? " good" : " bad") : " blank";
          text = c.given || "?";
        } else if (c.lit.includes(i)) cls += " lit";
        row.appendChild(h("div", { class: "tc-cell" },
          h("div", { class: cls, text }),
          t.label ? h("div", { class: "tc-label", text: t.label }) : null));
      });
      card.appendChild(row);
    }
    // Liza under what she is talking about, with her question beside her.
    const liza = h("div", { class: "tc-liza" },
      h("img", { src: "assets/mascot/point.png", alt: "", draggable: "false" }),
      c.bubble ? h("div", { class: "tc-bubble", text: c.bubble }) : null);
    card.appendChild(liza);
    view.holder.replaceChildren(card);
    // Where the lit boxes are, measured once laid out (the DOM placed them).
    requestAnimationFrame(() => {
      let xs = [];
      if (c.kind === "difference") xs = c.lit.map((i) => centres[i]);
      else {
        const cells = card.querySelectorAll(".tc-tiles > *");
        xs = c.lit.map((i) => cells[i]).filter(Boolean).map((el) => el.offsetLeft + el.offsetWidth / 2);
      }
      const cx = xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : W * 0.2;
      liza.style.left = `${Math.max(10, Math.min(cx - 40, W * 0.55))}px`;
    });
  }
}
