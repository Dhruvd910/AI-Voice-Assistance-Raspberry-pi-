import * as api from "../api.js";
// The Play, Quiz, Learn and Me tabs (ui_shell.py show_play / show_quiz /
// show_learn / show_me on the device).

import * as account from "../account.js";
import { go } from "../nav.js";
import { at, h, toast } from "../ui.js";
import { isKG, setMode, state } from "../state.js";
import { speaker } from "../voice.js";
import { Mascot } from "../mascot.js";
import { card, frame, playInfo } from "../shell.js";
import { openChats } from "./chats.js";
import { playGame, playTricky, remember, startQuiz } from "./games.js";

let playCategory = null;
export const lastCategory = () => playCategory;

// Liza's Picks are all one subject; each gets its own colour (ui_shell.PICK_COLOUR).
const PICK_COLOUR = { make: "#F97316", tug: "#E11D48", chats: "#0EA5E9", story: "#8B5CF6", riddle: "#10B981", guess: "#EC4899", move: "#F97316" };
const NO_LEVELS = ["chats", "make"];     // games.NO_LEVELS: a new round every time, no level map
const colourOf = (g, colours) => (g.category === "liza" && PICK_COLOUR[g.key]) || colours[g.category];
const LEVELS = 5;

// Five little steps: full for a passed level, an outline for the open one.
function ladder(stats, passStars = 2) {
  const el = h("div", { class: "ladder" });
  for (let n = 1; n <= LEVELS; n++) {
    const passed = (stats.stars || [])[n - 1] >= passStars;
    el.appendChild(h("i", { class: passed ? "done" : n === stats.level ? "open" : "" }));
  }
  return el;
}

export async function play({ category = "liza" } = {}) {
  playCategory = category;
  const screen = frame("play", "Let's play!");
  let info;
  try { info = await playInfo(); } catch (err) { return toast(err.message); }
  remember(info);
  // ui_shell.show_play: subjects down the left (only those this class has),
  // the games as clay cards on the right, each with its level ladder.
  const colours = Object.fromEntries(info.categories.map(([k, , , c]) => [k, c]));
  const mine = info.catalogue;
  const side = at(h("div", { class: "play-side" }), 14, 74, 172, 330);
  for (const [key, name, picture, colour] of info.categories) {
    const count = mine.filter((g) => g.category === key).length;
    if (!count) continue;
    const pill = h("button", { class: key === category ? "on" : "", onclick: () => play({ category: key }) },
      h("span", { class: "pic", text: picture }), h("b", { text: name }), h("i", { text: String(count) }));
    pill.style.setProperty("--c", colour);
    side.appendChild(pill);
  }
  screen.appendChild(side);
  const shown = mine.filter((g) => g.category === category).slice(0, 6);
  const gap = 12, cols = 3;
  const w = Math.floor((586 - gap * (cols - 1)) / cols);
  const rows = Math.max(1, Math.ceil(shown.length / cols));
  const hgt = Math.min(190, Math.floor((324 - gap * (rows - 1)) / rows));
  shown.forEach((g, i) => {
    const stats = info.games[g.key] || { level: 1, stars: [0, 0, 0, 0, 0], plays: 0 };
    const total = (stats.stars || []).reduce((a, b) => a + b, 0);
    const el = h("button", { class: "clay-card", onclick: () => go("levels", { key: g.key }) },
      h("span", { class: "ball", text: g.picture }),
      h("span", { class: stats.plays ? "chip" : "chip new", text: stats.plays ? `★ ${total}` : "NEW" }),
      h("b", { text: g.title }),
      h("small", { text: g.sub }),
      NO_LEVELS.includes(g.key) ? h("div", { class: "foot" }, h("em", { class: "fresh", text: "✨ New every time" }))
        : h("div", { class: "foot" }, ladder(stats, info.pass_stars), h("em", { text: `Lv ${stats.level}` })));
    el.style.setProperty("--c", colourOf(g, colours));
    screen.appendChild(at(el, 200 + (i % cols) * (w + gap), 74 + Math.floor(i / cols) * (hgt + gap), w, hgt - 6));
  });
  if (!play.greeted) { play.greeted = true; speaker.say("Pick a game!", "en", "excited"); }
  trickyOffer(screen, info);
}

// "Yesterday you found this one tricky -- one more go?" (games.tricky_offer):
// once a day, Liza remembers and builds on it, like a tutor who calls back.
async function trickyOffer(screen, info) {
  let offer;
  try { ({ offer } = await api.get(`/api/profiles/${state.profile.id}/tricky`)); } catch (_) { return; }
  if (!offer || !screen.isConnected) return;
  const game = info.catalogue.find((g) => g.key === offer.game);
  const title = game ? game.title : "a game";
  const done = (played) => api.send("POST", `/api/profiles/${state.profile.id}/tricky/done`,
    { day: offer.day, game: offer.game, played }).catch(() => {});
  const veil = at(h("div", { class: "tricky-veil" }), 0, 0, 800, 480);
  const card = at(h("div", { class: "tricky-card" }), 236, 70, 540, 330);
  const liza = new Mascot(veil, { left: 30, top: 150, width: 190, height: 254 });
  speaker.onStart = () => liza.set("speaking");
  speaker.onIdle = () => liza.set("idle");
  const n = offer.round.questions.length;
  card.append(h("b", { text: `Welcome back, ${state.profile.name}! 👋` }),
    h("p", { text: `Last time in ${title}, ${n === 1 ? "this one was" : `${n} questions were`} a bit tricky:` }),
    h("div", { class: "tricky-q", text: offer.round.questions[0].prompt }),
    h("div", { class: "tricky-btns" },
      h("button", { class: "pill-btn", text: "Later", onclick: () => { done(false); veil.remove(); speaker.stop(); } }),
      h("button", { class: "pill-btn go", text: "Let's try again! ▶", onclick: () => { done(true); playTricky(offer); } })));
  veil.appendChild(card);
  screen.appendChild(veil);
  speaker.say(`Welcome back, ${state.profile.name}! Last time in ${title}, ${n === 1 ? "one question was" : "some questions were"} a bit tricky. Shall we try ${n === 1 ? "it" : "them"} again together?`, "en", "warm");
}

// ui_shell.show_levels: five stepping stones along a path. Passed levels
// show their stars, the open one breathes, the rest are locked until the
// one before has two stars.
export async function levels({ key } = {}) {
  if (NO_LEVELS.includes(key)) return playGame(key);
  const screen = frame("play", "Pick a level");
  let info;
  try { info = await playInfo(); } catch (err) { return toast(err.message); }
  const game = info.catalogue.find((g) => g.key === key);
  if (!game) return play({ category: playCategory || "liza" });
  const colours = Object.fromEntries(info.categories.map(([k, , , c]) => [k, c]));
  const colour = colourOf(game, colours);
  const stats = info.games[key] || { level: 1, stars: [0, 0, 0, 0, 0] };
  const total = stats.stars.reduce((a, b) => a + b, 0);
  const lines = info.level_lines[game.timed ? "timed" : "plain"];
  const board = at(h("div", { class: "level-board" }), 14, 74, 772, 330);
  board.style.setProperty("--c", colour);
  board.append(
    at(h("button", { class: "clay-back", text: "‹ Games", onclick: () => play({ category: playCategory || "liza" }) }), 12, 12, 100, 40),
    at(h("span", { class: "ball", text: game.picture }), 132, 8, 48, 48),
    at(h("b", { class: "level-title", text: game.title }), 192, 6, 420, 30),
    at(h("small", { class: "level-sub", text: game.sub }), 192, 36, 420, 20),
    at(h("span", { class: "chip gold", text: `★ ${total} / ${3 * LEVELS}` }), 632, 14, 126, 36));
  const spots = [...Array(LEVELS)].map((_, n) => [96 + n * 145, n % 2 === 0 ? 205 : 135]);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "level-path");
  svg.setAttribute("viewBox", "0 0 772 330");
  const d = spots.map(([x, y], i) => (i ? `S ${x - 72} ${y} ${x} ${y}` : `M ${x} ${y}`)).join(" ");
  svg.innerHTML = `<path d="${d}" class="road"/><path d="${d}" class="dash"/>`;
  board.appendChild(at(svg, 0, 0, 772, 330));
  spots.forEach(([x, y], i) => {
    const n = i + 1, locked = n > stats.level, current = n === stats.level, got = stats.stars[i];
    const r = current ? 44 : 38;
    const stone = h("button", { class: `stone${locked ? " locked" : ""}${current ? " current" : ""}`,
      "aria-label": `Level ${n}${locked ? ", locked" : ""}`,
      onclick: () => locked ? speaker.say(`Get two stars on level ${n - 1} to open this one!`, "en", "gentle") : playGame(key, n) },
    h("span", { text: locked ? "🔒" : String(n) }));
    board.appendChild(at(stone, x - r, y - r, 2 * r, 2 * r));
    if (!locked) board.appendChild(at(h("div", { class: "stone-stars" }, ...[0, 1, 2].map((s) => h("span", { class: s < got ? "on" : "", text: s < got ? "★" : "☆" }))), x - 45, y - r - 26, 90, 22));
    if (current) board.appendChild(at(h("button", { class: "stone-play", text: "▶ PLAY", onclick: () => playGame(key, n) }), x - 34, y + r + 2, 68, 22));
    const below = y + r + (current ? 28 : 12);
    board.appendChild(at(h("div", { class: `stone-name${locked ? " locked" : ""}` }, h("b", { text: info.level_names[i] }), h("small", { text: lines[i] })), x - 70, below, 140, 50));
  });
  screen.appendChild(board);
  speaker.say(stats.level > 1 || stats.stars[0] ? `Level ${stats.level} is next! Tap it to play.` : "Start with level one!", "en", "excited");
}

export async function quiz() {
  const screen = frame("quiz", "Daily quiz");
  let info;
  try { info = await playInfo(); } catch (err) { return toast(err.message); }
  // Liza beside the card, asking: the quiz is hers, not a form.
  const liza = new Mascot(screen, { left: 40, top: 96, width: 210, height: 280 });
  speaker.onStart = () => liza.set("speaking");
  speaker.onIdle = () => liza.set("idle");
  const box = at(h("div", { class: "quiz-card" }), 290, 90, 470, 300);
  screen.appendChild(box);
  box.appendChild(h("div", { class: "quiz-steps" }, ...["🔢", "🔤", "🔬", "🌏", "🧠"].map((e, i) => h("span", { text: e, style: { animationDelay: `${i * 0.2}s` } }))));
  if (info.quiz) {
    const { score, out_of: of } = info.quiz;
    const s = of ? score / of : 0, stars = s >= 0.9 ? 3 : s >= 0.7 ? 2 : s >= 0.5 ? 1 : 0;
    box.append(h("b", { text: `Today: ${score} out of ${of}` }),
      h("div", { class: "trace-stars" }, ...[0, 1, 2].map((i) => h("span", { class: i < stars ? "on" : "", text: i < stars ? "★" : "☆" }))),
      h("small", { text: "A new quiz comes tomorrow! Play a game meanwhile?" }));
    return;
  }
  box.append(h("b", { text: "Today's quiz" }), h("small", { text: "5 questions from different subjects" }),
    h("small", { class: "gold", text: "Double stars today!" }),
    h("button", { class: "pill-btn", text: "Start", style: { background: "#0EA5E9", color: "#fff", fontSize: "20px", position: "static", width: "200px", height: "56px" },
      onclick: startQuiz }));
  speaker.say("Ready for today's quiz?", "en", "excited");
}

export function learn() {
  const screen = frame("learn", "Learn");
  const cards = isKG(state.profile) ? [
    ["✏️", "Trace letters", "With your finger", "#E11D48", () => go("trace", { back: "learn" })],
    ["⭐", "Today's path", "5 small steps", "#F59E0B", () => go("path")],
    ["📒", "Workbook", "Match, add, colour", "#F97316", () => go("workbook")],
    ["🏆", "Test yourself", "What have I learned?", "#0EA5E9", () => go("kg-test")],
  ] : [
    ["💬", "Ask Liza", "Tutor: ask anything", "#7C3AED", () => { setMode("TUTOR"); go("home"); }],
    ["🤝", "Talk it through", "Co-tell together", "#14B8A6", () => { setMode("CO-TELL"); go("home"); }],
    ["🎓", "You teach me", "Re-tell what you learned", "#F59E0B", () => { setMode("RE-TELL"); go("home"); }],
    ["✍️", "Whiteboard", "Write and solve", "#2563EB", () => go("home", { board: true })],
  ];
  // Book Explorer: a chapter of their own book as a story, a mind map and a quiz (Classes 6-12).
  if (Number(state.profile.class) >= 6) cards.push(["📚", "Book Explorer", "Your chapters as stories", "#DB2777", () => go("chapters")]);
  const step = cards.length > 4 ? 154 : 192, w = step - 12;
  cards.forEach(([p, t, s, c, f], i) => card(screen, [22 + i * step, 114, w, 260], p, t, s, c, f));
}

export async function me() {
  const screen = frame("me", "Me");
  const profile = state.profile;
  const side = at(h("div", { class: "me-card" }), 22, 80, 278, 320);
  screen.appendChild(side);
  side.append(h("img", { src: `assets/ui/profile/profile_${String(profile.avatar || 1).padStart(2, "0")}.png`, alt: "" }),
    h("b", { text: profile.name }), h("small", { text: isKG(profile) ? "Kindergarten" : `Class ${profile.class}` }));
  const stats = h("div", { class: "me-stats" });
  side.appendChild(stats);
  playInfo(false).then((info) => {
    const played = Object.values(info.games).reduce((n, g) => n + g.plays, 0);
    stats.replaceChildren(...[`⭐ ${info.coins} stars`, `🎮 ${played} games`, `🔥 ${info.streak}-day streak`].map((t) => h("span", { text: t })));
  }).catch(() => {});
  const buttons = [
    ["📊", "My progress", "#4F46E5", () => go("dashboard", { back: "me" })],
    ["💬", "My chats", "#0EA5E9", () => openChats(screen, profile)],
    // Liza's Room is for the KG children; the older ones keep their sticker book here.
    isKG(profile) ? ["🏠", "Liza's Room", "#EC4899", () => go("room")] : ["🌟", "My stickers", "#EC4899", () => go("stickers")],
    ["✏️", "Edit me", "#14B8A6", () => go("setup", { profile })],
    ["👥", "Switch student", "#F59E0B", () => go("picker")],
    ["🚪", "Sign out", "#64748B", async () => { await account.leave(); window.dispatchEvent(new Event("liza:signed-out")); }],
  ];
  buttons.forEach(([p, t, c, f], i) => card(screen, [316 + (i % 3) * 156, 80 + Math.floor(i / 3) * 164, 146, 152], p, t, null, c, f));
}

// The sticker book (ui_shell.show_stickers): one won after every game.
export async function stickers() {
  const screen = frame("me", "My stickers");
  let book;
  try { book = await api.get(`/api/profiles/${state.profile.id}/stickers`); } catch (err) { return toast(err.message); }
  const every = ["common", "rare", "legendary"].flatMap((r) => book.all[r].map((s) => [s, r]));
  const got = every.filter(([s]) => book.have[s]).length;
  screen.appendChild(at(h("div", { class: "game-prompt", text: `${got} of ${every.length} collected -- win more by playing games!`, style: { fontSize: "15px" } }), 0, 80, 800));
  const grid = at(h("div", { class: "sticker-book" }), 14, 116, 772);
  for (const [s, rarity] of every) {
    const n = book.have[s];
    grid.appendChild(h("div", { class: `${rarity}${n ? "" : " missing"}` }, n ? s : "?", n > 1 ? h("i", { text: `x${n}` }) : null));
  }
  screen.appendChild(grid);
}
