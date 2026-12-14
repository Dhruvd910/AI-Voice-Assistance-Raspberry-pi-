// The daily time limit a parent sets (dashboard._time_*): a minute counts when
// the page is open and someone tapped in the last two; at the limit Liza says
// goodnight and a card covers the page until tomorrow, or until a grown-up
// holds the button for ten more minutes.

import * as api from "./api.js";
import { state } from "./state.js";
import { speaker } from "./voice.js";

const IDLE_MS = 120000;
let last = 0;
let card = null;

export function start(stage) {
  stage.addEventListener("pointerdown", () => { last = Date.now(); if (card === null && over) check(); }, { capture: true });
  setInterval(tick, 60000);
  setTimeout(check, 5000);     // a page opened after the time ran out
}

let over = false;

async function tick() {
  const p = state.profile;
  if (!p || document.hidden || Date.now() - last > IDLE_MS) return check();
  try { show(await api.send("POST", `/api/profiles/${p.id}/time`, { action: "minute" })); } catch (_) { /* offline: no count */ }
}

async function check() {
  const p = state.profile;
  if (!p) return;
  try { show(await api.get(`/api/profiles/${p.id}/time`)); } catch (_) { /* offline */ }
}

function show(t) {
  over = t.left !== null && t.left <= 0;
  if (!over || card) return;
  speaker.stop();
  speaker.say(t.lines[Math.floor(Math.random() * t.lines.length)], undefined, "gentle");
  card = document.createElement("div");
  card.className = "time-up";
  card.innerHTML = `<div><span class="time-face">😴</span><b>Liza is sleepy!</b>
    <p>That's our playing time for today. See you tomorrow!</p>
    <button type="button">Grown-ups: hold here for 10 more minutes</button></div>`;
  document.body.appendChild(card);
  const btn = card.querySelector("button");
  let job = null;
  btn.addEventListener("pointerdown", () => { job = setTimeout(give, 2000); });
  for (const ev of ["pointerup", "pointerleave", "pointercancel"]) btn.addEventListener(ev, () => clearTimeout(job));
}

async function give() {
  const p = state.profile;
  try { await api.send("POST", `/api/profiles/${p.id}/time`, { action: "extra" }); } catch (_) { return; }
  over = false;
  if (card) card.remove();
  card = null;
  speaker.say("Yay, ten more minutes!", undefined, "excited");
}
