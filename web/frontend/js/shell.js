// The new look (ui_shell.py on the device): the garden, a header with the
// time-of-day greeting and the child's stars and streak, and a tab bar --
// Home, Play, Quiz, Learn, Me -- so each button lives in one place.

import * as api from "./api.js";
import { go } from "./nav.js";
import { at, avatar, clear, h, stage } from "./ui.js";
import { isKG, state } from "./state.js";

export const TABS = [["home", "Home", "🏠", "#F59E0B"], ["play", "Play", "🎮", "#7C3AED"],
  ["quiz", "Quiz", "📝", "#0EA5E9"], ["learn", "Learn", "📚", "#059669"], ["me", "Me", "👤", "#E11D48"]];

// games.greeting
export function greeting(name, hour = new Date().getHours()) {
  const part = hour >= 5 && hour < 12 ? "Good morning" : hour >= 5 && hour < 17 ? "Good afternoon"
    : hour >= 5 && hour < 21 ? "Good evening" : "Hello";
  const first = name ? `${part}, ${name}!` : `${part}!`;
  const follow = { "Good morning": "Ready to learn something new today?",
    "Good afternoon": "How was school today?",
    "Good evening": "Shall we play a game or do today's quiz?" }[part] || "It's late! Just a quick one today, then sleep well.";
  return [first, follow];
}

// What she SAYS when they open her (games.friend_greeting, by the child's own
// clock): [[line, tone], ...]. The plain greeting above when there is no internet.
export async function hello(profile) {
  const t = new Date();
  const now = new Date(t - t.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  try {
    return (await api.send("POST", `/api/profiles/${profile.id}/greeting`, { now })).lines;
  } catch {
    const [first, follow] = greeting(profile.name);
    return [[first, "warm"], [follow, "curious"]];
  }
}

export function openTab(key) {
  if (key === "home") return go(isKG(state.profile) ? "kg" : "home");
  return go(key);
}

let cached = null;   // the last /play answer, so the header fills at once
export async function playInfo(fresh = true) {
  if (fresh || !cached || cached.pid !== state.profile.id) {
    cached = { pid: state.profile.id, data: await api.get(`/api/profiles/${state.profile.id}/play`) };
  }
  return cached.data;
}

// A hub on the frame. Returns the screen; content goes between y 74 and 404.
export function frame(tab, title = null) {
  clear();
  const profile = state.profile;
  const screen = h("div", { class: "screen bg-garden shell" });
  stage.appendChild(screen);
  const head = at(h("div", { class: "shell-head" },
    h("img", { src: avatar(profile.avatar), alt: "" }),
    h("b", { text: title || greeting(profile.name)[0] })), 14, 8, 772, 56);
  const stars = h("span", { class: "chip gold", text: "⭐ 0" });
  const streak = h("span", { class: "chip red", text: "🔥 0" });
  head.append(h("div", { class: "chips" }, stars, streak));
  screen.appendChild(head);
  playInfo(true).then((info) => {
    stars.textContent = `⭐ ${info.coins}`;
    streak.textContent = `🔥 ${info.streak}`;
  }).catch(() => {});
  const bar = at(h("div", { class: "shell-tabs" }), 14, 410, 772, 60);
  for (const [key, label, picture, colour] of TABS) {
    const tabEl = h("button", { class: key === tab ? "on" : "", onclick: () => openTab(key) },
      h("span", { text: picture }), label);
    if (key === tab) tabEl.style.background = colour;
    bar.appendChild(tabEl);
  }
  screen.appendChild(bar);
  return screen;
}

// One big card: picture in a white disc, a title and a line under it.
export function card(screen, [x, y, w, hgt], picture, title, sub, colour, onclick) {
  const el = h("button", { class: "shell-card", style: { background: colour }, onclick },
    h("span", { class: "disc", text: picture }), h("b", { text: title }), sub ? h("small", { text: sub }) : null);
  screen.appendChild(at(el, x, y, w, hgt));
  return el;
}
