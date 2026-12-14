// Games (the device's kg_games.py), KG to Class 12.
// The rounds come from the device's own games.py (/api/profiles/{id}/games/*),
// so a child gets the same questions, levels, stars and coins as on the device.

import * as api from "../api.js";
import { go } from "../nav.js";
import { at, avatar, clear, h, stage, toast } from "../ui.js";
import { frame } from "../shell.js";
import { isKG, progress, state } from "../state.js";
import { speaker } from "../voice.js";
import { cheer, notebook, oops, pill } from "./workbook.js";
import { drawVisual } from "../visual.js";
import { Mascot } from "../mascot.js";
import { hear } from "./kg.js";
import { scene as duelScene, LANES } from "../duel.js";
import { Camera } from "../camera.js";

const ROW3 = [[44, 204], [320, 480], [596, 756]];
const GAMES = [   // games.GAMES
  ["pop", "Number Pop", "Pop the right answer", "🎈", "#E11D48"],
  ["words", "Word Builder", "Make the word", "🔤", "#2563EB"],
  ["pairs", "Memory Match", "Find the pairs", "🃏", "#7C3AED"],
  ["sort", "Sort It", "Into the right basket", "🧺", "#059669"],
];
// Like the device's kg_say: a new line cuts off whatever she was still saying,
// so a quick tap never leaves her reading the last question. saySoon sets a
// line aside (the round's opening, a twist banner) to go in front of the next
// one instead of being cut by it; sayAlso queues after what she is saying.
let pending = [];
const flush = () => { const lines = pending; pending = []; lines.forEach(([t, tone]) => speaker.say(t, undefined, tone)); };
const say = (text, tone = "excited") => { speaker.stop(); flush(); speaker.say(text, undefined, tone); };
const sayAlso = (text, tone = "excited") => speaker.say(text, undefined, tone);
const saySoon = (text, tone = "excited") => {
  if (!text) return;
  pending.push([text, tone]);
  setTimeout(() => { if (pending.length) { speaker.stop(); flush(); } }, 80);
};
let session = 0;     // a newer screen stops an older game's timers

// games.stars / games.LEVELS / games.PASS_STARS
const stars = (score, of) => { const s = of ? score / of : 0; return s >= 0.9 ? 3 : s >= 0.7 ? 2 : s >= 0.5 ? 1 : 0; };
const LEVELS = 5, PASS_STARS = 2;
const NO_LEVELS = ["quiz", "chats", "make"];     // games.NO_LEVELS: one-off rounds, no level map
const FIXABLE = ["choice", "truefalse", "pop", "bee", "rescue", "tug", "board", "words", "order"];
// An emoji, not a word or a number ("₹9" is a number).
const isPicture = (text) => [...text].length <= 2 && !/[\p{L}\p{N}]/u.test(text);

// The old Games button: the Play tab now.
export const hub = () => go("play");

// One level of a game (hubs.levels picks which; none: the highest open one).
export async function playGame(key, level = 0) {
  speaker.stop();
  if (key === "chats") return chats();
  if (key === "make") return makeScreen();
  let round;
  try {
    round = await api.get(`/api/profiles/${state.profile.id}/games/${key}${level ? `?level=${level}` : ""}`);
  } catch (err) {
    toast(err.message);
    return;
  }
  start(key, round, round.level);
}

// From Our Chats (kg_games._chats_game): she writes questions about what
// this child has talked to her about.
async function chats() {
  const game = { key: "chats", round: { title: "From Our Chats", picture: "💬", colour: "#EC4899" }, level: 1, id: ++session };
  const { screen } = page(game, "Questions about what we talked about");
  const note = at(h("div", { class: "game-prompt", text: "Liza is writing questions about our chats..." }), 50, 190, 700);
  screen.appendChild(note);
  say("Ooh, let me think about what we talked about!");
  let round;
  try {
    round = await api.send("POST", `/api/profiles/${state.profile.id}/games/chats`, {});
  } catch (err) {
    note.textContent = err.message;
    return;
  }
  if (game.id !== session) return;
  if (round.empty) {
    note.textContent = "Talk to me about a few things first, then I'll make a game out of them!";
    say(note.textContent, "warm");
    return;
  }
  start("chats", round, 1);
}

export async function startQuiz() {
  speaker.stop();
  let round;
  try {
    round = await api.get(`/api/profiles/${state.profile.id}/quiz`);
  } catch (err) {
    toast(err.message);
    return;
  }
  start("quiz", round, 1);
}

const LISTS = ["questions", "statements", "rounds", "words", "items"];

// Yesterday's tricky ones (hubs.trickyOffer): a practice round of them.
export function playTricky(offer) {
  clear();
  start(offer.game, { ...offer.round, host: { intro: ["Let's try these again. You can do it!"] } }, 1);
}

function start(key, round, level) {
  const list = LISTS.map((f) => round[f]).find(Array.isArray);
  const outOf = list && !["guess", "story"].includes(round.engine) ? list.reduce((n, i) => n + (i.points || 1), 0) : null;
  const game = { key, round, level, open: round.open || level, index: 0, score: 0, missed: false, id: ++session, outOf, streak: 0, bestStreak: 0, missedItems: [],
    ends: round.clock ? Date.now() + round.clock * 1000 : null };
  const intro = round.clock ? host(game, "clock") : host(game, "intro");
  if (intro) saySoon(intro);
  ({ pop, words, pairs, sort, choice, truefalse, order, bee, guess, story, tug, rescue, board, simon, guessnum, say: sayIt,
    jigsaw, music, move, lesson })[round.engine](game);
}

// ----- shared by every game (kg_games._game_point / _game_oops / _twist_banner) -----
function host(game, kind) {
  const lines = (game.round.host || {})[kind] || [];
  return lines.length ? lines[Math.floor(Math.random() * lines.length)] : "";
}

// gotThere: they tapped the right one in the end after a wrong try -- no
// point, but it IS right now, so she must not say "oops" to it.
function point(game, item, right, gotThere = false) {
  if (!right) {
    // Kept for "Fix my mistakes" (games.fix_round), once each.
    if (item && typeof item === "object" && Object.keys(item).length && !game.missedItems.includes(item)) game.missedItems.push(item);
    if (!gotThere) return missed(game);
    game.streak = 0;
    react(game, "happy");
    return say(["Yes, that's the one!", "There it is!", "You got it!"][Math.floor(Math.random() * 3)], "warm");
  }
  react(game, "happy");
  let points = (item && item.points) || 1;
  if (item && item.clues) points = Math.max(1, points - ((game.cluesShown || 1) - 1));
  game.score += points;
  game.streak += 1;
  game.bestStreak = Math.max(game.bestStreak, game.streak);
  const badge = document.querySelector(".streak-badge");
  if (badge) badge.remove();
  if (game.streak >= 2) stage.appendChild(at(h("div", { class: "streak-badge", text: `🔥 ${game.streak} in a row` }), 660, 82, 110, 30));
  const line = [3, 5, 8].includes(game.streak) ? host(game, "streak") : Math.random() < 0.6 ? host(game, "praise") : "";
  if (line) say(line);
}

function missed(game) {
  game.streak = 0;
  react(game, "oops");
  if (Math.random() < 0.5) say(host(game, "oops"), "gentle");
}

// Liza's face for the moment (Miko-style): a word in a bubble and a hop or a
// wiggle -- happy when right, encouraging when not, thinking while she thinks.
const MOODS = {
  happy: [["Yay!", "🎉"], ["Brilliant!", "🌟"], ["You got it!", "👏"], ["Super!", "😄"]],
  oops: [["Try again!", "💪"], ["Almost!", "🙂"], ["You can do it!", "💪"], ["Keep going!", "🌈"]],
  think: [["Hmm, let me think...", "🤔"]],
  nudge: [["I'm here to help!", "🤗"], ["Take your time", "⏳"]],
};
function react(game, mood, words = null) {
  const screen = game.screen;
  if (!screen || !screen.isConnected) return;
  screen.querySelector(".liza-bubble")?.remove();
  const [text, icon] = words ? [words, MOODS[mood][0][1]] : MOODS[mood][Math.floor(Math.random() * MOODS[mood].length)];
  const bubble = at(h("div", { class: `liza-bubble ${mood}` }, h("span", { text: icon }), h("b", { text })), 62, 334, 210, 40);
  screen.appendChild(bubble);
  setTimeout(() => bubble.remove(), mood === "think" ? 6000 : 2400);
  const c = game.liza && game.liza.canvas;
  if (c) { c.classList.remove("hop", "wiggle"); void c.offsetWidth; c.classList.add(mood === "happy" ? "hop" : mood === "oops" ? "wiggle" : "none"); }
  if (game.liza && mood === "think") game.liza.set("thinking");
}

// When a child sits on a question (no tap for a while), Liza speaks first:
// a kind word, then -- still stuck -- a guiding question. Not on a clock.
function armNudge(game, q, screen) {
  clearTimeout(game.nudge);
  if (game.ends || game.round.engine === "truefalse") return;
  const id = game.id, index = game.index;
  const still = () => live(game) && game.id === id && game.index === index && screen.isConnected;
  game.nudge = setTimeout(() => {
    if (!still() || speaker.busy) return;
    react(game, "nudge");
    say(isKG(state.profile) ? "Look at the pictures. Which one do you think it is?" : "Take your time. Read it once more -- you can do this!", "gentle");
    game.nudge = setTimeout(() => { if (still() && !game.guided) guide(game, screen, q); }, 16000);
  }, 15000);
}

// One guiding question, spoken (Khanmigo / LearnLM): after two wrong taps, or a long wait.
async function guide(game, screen, q) {
  game.guided = true;
  clearTimeout(game.nudge);
  react(game, "think");
  const note = at(h("div", { class: "game-why-box guide", text: "Liza is thinking of a question for you..." }), 90, 356, 690, 34);
  screen.querySelector(".game-why-box")?.remove();
  screen.appendChild(note);
  const id = game.id;
  let text;
  try {
    ({ text } = await api.send("POST", `/api/profiles/${state.profile.id}/games/hint`,
      { prompt: q.prompt, options: q.options, picture: q.picture || null, guide: true, tried: game.tries || [] }));
  } catch (_) {
    text = "Let's look again together. What is the question really asking?";
  }
  if (game.id !== id || !note.isConnected) return;
  note.textContent = `💭 ${text}`;
  say(text, "gentle");
}

function banner(screen, game, item) {
  if (!item || !item.bonus) return;
  const lucky = item.bonus === "lucky";
  screen.appendChild(at(h("div", { class: "twist-banner", style: { background: lucky ? "#F59E0B" : "#7C3AED" },
    text: lucky ? "⭐ LUCKY QUESTION • double points" : "👑 BOSS QUESTION • double points" }), 240, 50, 320, 24));
  saySoon(host(game, item.bonus));
}

function clockBar(screen, game) {
  if (!game.ends) return;
  const fill = h("div");
  screen.appendChild(at(h("div", { class: "tf-clock" }, fill), 80, 386, 640, 6));
  const id = game.id, total = game.round.clock * 1000, index = game.index;
  const tick = () => {
    if (!live(game) || game.id !== id || game.index !== index || !fill.isConnected) return;
    const left = game.ends - Date.now();
    if (left <= 0) { saySoon("Time's up!"); return finish(game, game.score, game.outOf || 1); }
    fill.style.width = `${(100 * left) / total}%`;
    setTimeout(tick, 250);
  };
  tick();
}
const play = playGame;

let catalogue = {};     // key -> [title, picture, colour], from the Play tab's data
export function remember(info) {
  const colours = Object.fromEntries(info.categories.map(([k, , , c]) => [k, c]));
  for (const g of info.catalogue) catalogue[g.key] = [g.title, g.picture, colours[g.category]];
}

function titleOf(key, round = {}) {
  if (key === "quiz") return ["Daily quiz", "📝", "#0EA5E9"];
  if (round.title) return [round.title, round.picture, round.colour];
  const classic = GAMES.find(([k]) => k === key);
  return classic ? [classic[1], classic[3], classic[4]] : catalogue[key] || [key, "🎮", "#7C3AED"];
}

function page(game, subtitle, progressDots = null) {
  const [title, picture, colour] = titleOf(game.key, game.round);
  clear();
  const { screen } = notebook(NO_LEVELS.includes(game.key) ? title : game.round.practice ? `${title}  ·  Practice` : `${title}  ·  Level ${game.level}`, subtitle);
  screen.classList.add("game-screen");
  screen.style.setProperty("--c", colour);
  screen.appendChild(at(h("div", { class: "wb-badge", style: { background: colour } }, h("span", { text: picture })), 38, 22, 50, 50));
  // Liza stands beside the board and talks as she reads: a teacher, not a worksheet.
  const liza = new Mascot(screen, { left: 2, top: 352, width: 88, height: 118 });
  speaker.onStart = () => liza.set("speaking");
  speaker.onIdle = () => liza.set("idle");
  game.liza = liza;
  game.screen = screen;
  clearTimeout(game.nudge);
  if (progressDots) {
    const [done, total] = progressDots;
    const dots = h("div", { class: "wb-dots" });
    let x = 750 - (total - 1) * 22;
    for (let i = 0; i < total; i++, x += 22) {
      const d = h("div", { class: i < done ? "wb-dot done" : i === done ? "wb-dot now" : "wb-dot", text: i < done ? "✓" : "" });
      if (i === done) d.style.background = colour;
      dots.appendChild(at(d, x - 9, 38, 18, 18));
    }
    screen.appendChild(dots);
  }
  const back = game.key === "quiz" ? ["Quiz", "quiz"] : NO_LEVELS.includes(game.key) ? ["Games", "play"] : ["Levels", "levels"];
  pill(screen, [96, 236], back[0], () => { session++; go(back[1], { key: game.key }); }, { arrow: "left" });
  return { screen, colour };
}

const live = (game) => game.id === session;

// Where n answers go inside a box: a grid of two, or one per row for long ones.
function slots(n, [x, y, w, hgt], rows) {
  if (rows) {
    const rh = Math.min(60, (hgt - (n - 1) * 8) / n);
    return Array.from({ length: n }, (_, i) => [x, y + i * (rh + 8), w, rh]);
  }
  const cols = n === 3 ? 3 : Math.min(n, 2), lines = Math.ceil(n / cols);
  const cw = (w - (cols - 1) * 10) / cols, ch = Math.min(84, (hgt - (lines - 1) * 10) / lines);
  return Array.from({ length: n }, (_, i) => [x + (i % cols) * (cw + 10), y + Math.floor(i / cols) * (ch + 10), cw, ch]);
}

// An answer button, with its picture when the round has one (game_bank.illustrate).
function answerButton(option, pics, extra = "") {
  const pic = pics && pics[option];
  if (!pic) return h("button", { class: `choice-btn${isPicture(option) ? " pic" : ""}${extra}`, text: option });
  return h("button", { class: `choice-btn with-pic${extra}` }, h("span", { class: "opt-pic", text: pic }), h("span", { class: "opt-word", text: option }));
}

// The question's picture in a card on the left, if it has one; null if not.
function visualCard(screen, v) {
  const made = v ? drawVisual(v, 330, 258) : null;
  if (made) screen.appendChild(at(h("div", { class: "vis-card" }, made.el), 24, 78, 348, 276));
  return made;
}
const SIDE = [388, 78, 388, 276];      // the right-hand column beside a picture

// Answers too long to sit three or two across beside a picture go one per row (kg_games._too_long).
const tooLong = (options) => Math.max(...options.map((o) => o.length)) > (options.length >= 3 ? 10 : 16);
const promptSize = (text) => (text.length < 45 ? "21px" : text.length < 90 ? "18px" : "15px");

// games.fix_round: a practice round of only the ones they got wrong.
function fixRound(round, missedItems) {
  const field = LISTS.find((f) => Array.isArray(round[f]));
  if (!field || !FIXABLE.includes(round.engine) || !missedItems.length) return null;
  const out = { ...round, engine: ["tug", "board"].includes(round.engine) ? "choice" : round.engine, practice: true };
  delete out.clock; delete out.keys;
  out[field] = missedItems.map(({ bonus, points, ...rest }) => rest);
  if (out.engine === "truefalse") out.seconds = Math.max(out.seconds || 0, 12 * missedItems.length);
  return out;
}

function finish(game, score, outOf) {
  game.id = null;
  const quiz = game.key === "quiz";
  const practice = Boolean(game.round.practice);
  const levelled = !NO_LEVELS.includes(game.key) && !practice;
  const earned = stars(score, outOf);
  // A new level opens when this was the top open one and it got two stars.
  const top = levelled && game.level === game.open;
  const opened = top && game.level < LEVELS && earned >= PASS_STARS;
  if (quiz) progress("quiz", game.round.day, { detail: "daily quiz", score, out_of: outOf });
  else if (!practice) progress("game", game.key, { detail: `level ${game.level}`, score, out_of: outOf });
  // The ones they missed, for "yesterday you found this tricky" tomorrow.
  if (!quiz && !practice && (game.missedItems || []).length) {
    api.send("POST", `/api/profiles/${state.profile.id}/tricky`, { game: game.key, items: game.missedItems.slice(0, 10) }).catch(() => {});
  }
  const { screen, colour } = page(game, "");
  const t = game.tug;
  const card = h("div", { class: "game-result", style: { borderColor: colour } },
    h("b", { text: game.resultText ? game.resultText : t ? `${t.you > t.liza ? "You won!" : t.liza > t.you ? "Liza won!" : "A draw!"}   ${t.you} – ${t.liza}` : `${score} out of ${outOf} points` }),
    h("div", { class: "trace-stars" }, ...[0, 1, 2].map((i) => h("span", { class: i < earned ? "on" : "", text: i < earned ? "★" : "☆" }))),
    h("div", { class: opened || earned >= PASS_STARS ? "news" : "news soft", text: quiz ? "See you tomorrow for a new quiz!"
      : practice ? `Practice done: ${score} of ${outOf} fixed!`
      : opened ? `Level ${game.level + 1} unlocked! 🎉`
      : levelled && game.level === LEVELS && earned >= PASS_STARS ? "Champion level done! 🏆"
      : top && game.level < LEVELS ? `Get ${PASS_STARS} stars to open level ${game.level + 1}` : "Nice playing!" }),
    practice ? null : h("small", { text: `★ +${earned * (quiz ? 2 : 1)} stars${quiz ? "  (double!)" : ""}` }));
  if (game.bestStreak >= 3) card.appendChild(h("div", { class: "best-streak", text: `🔥 Best streak: ${game.bestStreak} in a row` }));
  // The surprise: a sticker for the book (Me > My stickers). Practice wins none.
  if (!practice) {
    const prize = h("div", { class: "sticker-prize", text: "🎁" });
    card.appendChild(prize);
    api.send("POST", `/api/profiles/${state.profile.id}/sticker`, { stars: earned }).then((st) => {
      prize.replaceChildren(h("span", { text: st.sticker }), h("small", { text: st.rarity === "common" ? "New sticker!" : `${st.rarity.toUpperCase()} sticker!` }));
      prize.classList.add(st.rarity);
      sayAlso(st.rarity === "common" ? "Here's a sticker for you!" : "And a rare sticker!");
    }).catch(() => prize.remove());
  }
  screen.appendChild(at(card, 170, 84, 460, 296));
  // Back, then "Fix my mistakes" when there were any, then the next level or another go.
  const misses = game.missedItems || [];
  const fix = quiz ? null : fixRound(game.round, misses);
  const again = game.key === "make" ? () => makeScreen() : game.key === "chats" ? () => chats() : () => play(game.key, game.level);
  if (fix) pill(screen, ROW3[1], `Fix ${misses.length} mistake${misses.length > 1 ? "s" : ""}`, () => start(game.key, fixRound(game.round, misses), game.level));
  if (opened) {
    if (!fix) pill(screen, ROW3[1], "Play again", again);
    pill(screen, ROW3[2], `Level ${game.level + 1}`, () => play(game.key, game.level + 1), { primary: true, arrow: "right" });
  } else if (!quiz) pill(screen, ROW3[2], NO_LEVELS.includes(game.key) ? "New game" : "Play again", again, { primary: true, arrow: "right" });
  if (earned) cheer(400, 200, 24, 200);
  say(practice ? `Yay, you fixed ${score} of them!` : earned === 3 ? "Wow, three stars!" : earned ? "Well played!" : "Good try! Let's play again.", earned ? "excited" : "gentle");
  if (opened) sayAlso(`Level ${game.level + 1} is open!`);
  if (fix && !practice) sayAlso("Want to fix the ones you missed?", "warm");
}

// ----- Number Pop -----
function pop(game) {
  const questions = game.round.questions;
  const q = questions[game.index];
  game.missed = false;
  const { screen, colour } = page(game, "Pop the bubble with the answer", [game.index, questions.length]);
  screen.appendChild(at(h("div", { class: "game-question", text: q.question }), 0, 92, 800));
  const speed = 0.6 + 0.25 * game.level;
  const bubbles = q.choices.map((choice, i) => {
    const b = { el: h("button", { class: "bubble", text: choice, style: { borderColor: colour } }),
      x: 90 + i * 124, y: 196 + Math.random() * 140, phase: Math.random() * 6.28 };
    b.el.addEventListener("click", () => tap(b, choice));
    screen.appendChild(at(b.el, b.x - 46, b.y - 46, 92, 92));
    return b;
  });
  const id = game.id;
  const tick = () => {
    if (!live(game) || game.id !== id || !bubbles.length || !screen.isConnected) return;
    for (const b of bubbles) {
      b.y -= speed;
      if (b.y < 190) b.y = 336;
      b.phase += 0.08;
      at(b.el, b.x + 6 * Math.sin(b.phase) - 46, b.y - 46);
    }
    setTimeout(tick, 40);
  };
  tick();
  if (game.index === 0) saySoon("Pop the bubble with the right answer!");
  function tap(b, choice) {
    if (!live(game) || game.index >= questions.length) return;
    if (choice !== q.answer) {
      game.missed = true;
      oops(b.x, b.y);
      b.el.style.borderColor = "#CBD5E1";
      return;
    }
    point(game, q, !game.missed, true);
    bubbles.length = 0;
    b.el.remove();
    cheer(b.x, b.y, 12, 80);
    game.index++;
    setTimeout(() => { if (live(game)) game.index >= questions.length ? finish(game, game.score, game.outOf || questions.length) : pop(game); }, 500);
  }
}

// ----- Word Builder -----
function words(game) {
  const list = game.round.words;
  const word = list[game.index];
  game.typed = game.typed || "";
  game.used = game.used || [];
  const { screen } = page(game, "Tap the letters in order", [game.index, list.length]);
  screen.appendChild(at(h("div", { class: isPicture(word.clue) ? "game-picture" : "game-clue", text: word.clue }), 80, 92, 640));
  const n = word.word.length, size = Math.min(64, Math.floor(640 / n));
  [...word.word].forEach((letter, i) => {
    const filled = i < game.typed.length;
    screen.appendChild(at(h("div", { class: `word-slot${filled ? " on" : ""}`, text: filled ? letter : "" }),
      400 - (n * size) / 2 + i * size + 4, 178, size - 8, size - 8));
  });
  const tiles = word.letters, width = Math.min(72, Math.floor(700 / tiles.length));
  tiles.forEach((letter, i) => {
    if (game.used.includes(i)) return;
    const tile = h("button", { class: "word-tile", text: letter, onclick: () => tap(i, tile) });
    screen.appendChild(at(tile, 400 - (tiles.length * width) / 2 + i * width + 4, 290, width - 8, width - 8));
  });
  if (!game.typed) say(isPicture(word.clue) ? "What is this?" : word.clue, "curious");
  function tap(i, tile) {
    if (!live(game) || game.index >= list.length) return;
    if (word.letters[i] !== word.word[game.typed.length]) {
      game.missed = true;
      const r = tile.getBoundingClientRect(), s = stage.getBoundingClientRect(), k = 800 / s.width;
      oops((r.left + r.width / 2 - s.left) * k, (r.top + r.height / 2 - s.top) * k);
      return;
    }
    game.typed += word.letters[i];
    game.used.push(i);
    if (game.typed !== word.word) return words(game);
    point(game, word, !game.missed, true);
    game.index++;
    game.typed = ""; game.used = []; game.missed = false;
    cheer(400, 210, 16, 140);
    say(word.word.toLowerCase());
    setTimeout(() => { if (live(game)) game.index >= list.length ? finish(game, game.score, game.outOf || list.length) : words(game); }, 1100);
  }
}

// ----- Memory Match -----
function pairs(game) {
  const cards = game.round.cards;
  game.up = []; game.matched = new Set(); game.misses = 0;
  saySoon("Find the pairs that go together!");
  draw();
  function draw() {
    const { screen } = page(game, "Turn over two cards. Do they go together?");
    const cols = cards.length <= 8 ? 4 : cards.length <= 12 ? 6 : 8;
    const rows = Math.ceil(cards.length / cols);
    const w = Math.min(130, Math.floor(700 / cols)), hgt = Math.min(96, Math.floor(270 / rows));
    cards.forEach((card, i) => {
      const matched = game.matched.has(card.pair), shown = matched || game.up.includes(i);
      const el = h("button", { class: `memory-card${shown ? " up" : ""}${matched ? " matched" : ""}`,
        text: shown ? card.face : "?", onclick: () => tap(i) });
      if (shown && isPicture(card.face)) el.classList.add("pic");
      screen.appendChild(at(el, 400 - (cols * w) / 2 + (i % cols) * w + 4, 94 + Math.floor(i / cols) * hgt, w - 8, hgt - 8));
    });
  }
  function tap(i) {
    if (!live(game) || game.up.includes(i) || game.matched.has(cards[i].pair) || game.up.length >= 2) return;
    game.up.push(i);
    draw();
    if (game.up.length < 2) return;
    const [a, b] = game.up.map((j) => cards[j]);
    if (a.pair === b.pair) {
      game.matched.add(a.pair);
      game.up = [];
      draw();
      cheer(400, 230, 12, 120);
      const total = game.round.pairs;
      if (game.matched.size === total) {
        const score = Math.max(0, total - Math.floor(Math.max(0, game.misses - total) / 2));
        setTimeout(() => { if (live(game)) finish(game, score, total); }, 900);
      }
      return;
    }
    game.misses++;
    setTimeout(() => { if (live(game)) { game.up = []; draw(); } }, 900);
  }
}

// ----- Sort It -----
function sort(game) {
  const { items, baskets, fall_ms: fallMs } = game.round;
  if (game.index >= items.length) return finish(game, game.score, game.outOf || items.length);
  const item = items[game.index];
  const { screen, colour } = page(game, "Which basket does it go in? Tap it!", [game.index, items.length]);
  let answered = false;
  baskets.forEach((name, side) => {
    const basket = h("button", { class: "sort-basket", text: `🧺  ${name}`, style: { background: side === 0 ? colour : "#F59E0B" },
      onclick: () => answer(side) });
    screen.appendChild(at(basket, side === 0 ? 60 : 440, 290, 300, 82));
  });
  const picture = isPicture(item.thing);
  const thing = h("div", { class: picture ? "sort-thing pic" : "sort-thing", text: item.thing });
  screen.appendChild(at(thing, 250, 70, 300));
  const anim = thing.animate([{ transform: "translateY(0)" }, { transform: "translateY(160px)" }],
    { duration: fallMs, easing: "linear", fill: "forwards" });
  anim.onfinish = () => answer(null);       // it reached the floor: a miss
  if (game.index === 0) say(`${baskets[0]} or ${baskets[1]}?`, "curious");
  else if (!picture) say(item.thing, "curious");
  function answer(side) {
    if (answered || !live(game)) return;
    answered = true;
    anim.pause();
    point(game, {}, side === item.side);
    if (side === item.side) {
      cheer(side === 0 ? 210 : 590, 300, 12, 90);
    } else {
      oops(item.side === 0 ? 210 : 590, 330);
      screen.appendChild(at(h("div", { class: "sort-note", text: `That one is ${baskets[item.side]}` }), 0, 240, 800));
    }
    game.index++;
    setTimeout(() => { if (live(game)) sort(game); }, side === item.side ? 900 : 1500);
  }
}

// ----- choice: a question and 2-4 answers to tap (kg_games._choice_*) -----
function choice(game) {
  const questions = game.round.questions;
  if (game.index >= questions.length) return finish(game, game.score, game.outOf || questions.length);
  const q = questions[game.index];
  const fresh = game.drawn !== game.index;          // not a redraw for the next clue
  if (fresh) { game.drawn = game.index; game.missed = false; game.cluesShown = 1; game.tries = []; game.guided = false; }
  const { screen, colour } = page(game, q.subject || "Tap the right answer", [game.index, questions.length]);
  const picture = q.clues ? null : q.picture;
  const vis = q.clues || picture ? null : visualCard(screen, q.visual);
  if (vis) {
    screen.appendChild(at(h("div", { class: "game-prompt side", text: q.prompt, style: { fontSize: promptSize(q.prompt) } }), SIDE[0], SIDE[1], SIDE[2], 92));
  } else if (q.clues) {
    // A riddle: the clues so far, hardest first (kg_games._choice_next).
    screen.appendChild(at(h("div", { class: "game-prompt", text: q.prompt, style: { fontSize: "20px" } }), 50, 84, 700));
    q.clues.slice(0, game.cluesShown).forEach((clue, i) => screen.appendChild(at(h("div", {
      class: `riddle-clue${i === game.cluesShown - 1 ? " now" : ""}`, text: `${i + 1}. ${clue}` }), 30, 110 + i * 30, 740, 30)));
  } else {
    screen.appendChild(at(h("div", { class: "game-prompt", text: q.prompt, style: { fontSize: picture ? "20px" : q.prompt.length < 40 ? "24px" : "19px" } }), 50, picture ? 84 : 96, 700));
  }
  if (picture) {
    const words = /[\p{L}\p{N}₹+]/u.test(picture);
    screen.appendChild(at(h("div", { class: words ? "game-picture-text" : "game-picture-row", text: picture }), 50, 116, 700));
  }
  const cols = q.options.length === 3 ? 3 : 2, w = cols === 3 ? 220 : 330;
  const top = q.clues ? 200 : picture ? 178 : 168;
  let answered = false, whyShown = false;
  // Where option i goes: a grid, or one per row for whole sentences (Spot the Fib).
  const rowH = q.options.length <= 3 ? 64 : 52;
  const sideRows = q.stack || tooLong(q.options);
  const sideSlots = vis ? slots(q.options.length, [SIDE[0], SIDE[1] + 100, SIDE[2], SIDE[3] - 100], sideRows) : null;
  const place = (i) => {
    if (sideSlots) return sideSlots[i];
    if (q.stack) return [60, 146 + i * (rowH + 6), 680, rowH];
    const col = i % cols, row = Math.floor(i / cols);
    const y = q.options.length <= cols ? top + 32 : top + row * (picture || q.clues ? 92 : 98);
    return [400 - (cols * (w + 12)) / 2 + col * (w + 12), y, w, 84];
  };
  q.options.forEach((option, i) => {
    const [bx, by, bw, bh] = place(i);
    const btn = answerButton(option, q.option_pictures, (q.stack || (sideSlots && sideRows) ? " stack" : "") + (sideSlots ? " side" : ""));
    btn.style.borderColor = colour;
    btn.addEventListener("click", () => {
      if (answered || !live(game)) return;
      if (option !== q.answer) {
        game.missed = true;
        if (!game.tries.includes(option)) game.tries.push(option);
        oops(bx + bw / 2, by + bh / 2);
        if (game.tries.length === 2 && !game.guided && !q.clues && q.options.length > 2) {
          react(game, "oops");
          guide(game, screen, q);
          return;
        }
        missed(game);
        if (!isKG(state.profile) && !whyShown) {
          // Liza can say why: the thing a worksheet cannot do (kg_games._choice_why).
          whyShown = true;
          pill(screen, ROW3[2], "Why?", () => why(game, screen, q, option), { primary: true });
        }
        return;
      }
      answered = true;
      point(game, q, !game.missed, true);
      btn.classList.add("right");
      cheer(bx + bw / 2, by + bh / 2, 12, 90);
      if (q.why) screen.appendChild(at(h("div", { class: "game-why", text: q.why }), 90, 358, 700));
      game.index++;
      // A puzzle with a drawing acts its answer out: the robot walks, the frog hops.
      const steps = vis && vis.reveal ? (q.visual.moves || q.visual.hops || [0]).length : 0;
      if (steps) vis.reveal();
      setTimeout(() => { if (live(game)) choice(game); }, steps ? 900 + steps * 650 : q.why ? 1100 : 700);
    });
    screen.appendChild(at(btn, bx, by, bw, bh));
  });
  if (q.clues) {
    if (game.cluesShown < q.clues.length) {
      pill(screen, ROW3[1], "Next clue", () => { if (!answered && live(game)) { game.cluesShown += 1; choice(game); } }, { primary: true });
    }
    say(q.clues[game.cluesShown - 1], "curious");
  } else {
    if (!isKG(state.profile)) pill(screen, ROW3[1], "Hint", () => hint(game, screen, q));
    if (fresh) banner(screen, game, q);
    // She reads every question out: the game is a conversation with her.
    if (fresh) say(q.prompt.replace("___", "blank").replace("  ?  ", " or "), "curious");
    armNudge(game, q, screen);
  }
  clockBar(screen, game);
}

async function hint(game, screen, q) {
  const note = at(h("div", { class: "game-why-box", text: "Liza is thinking of a hint..." }), 30, 356, 740, 36);
  screen.appendChild(note);
  const id = game.id;
  let text;
  try {
    ({ text } = await api.send("POST", `/api/profiles/${state.profile.id}/games/hint`,
      { prompt: q.prompt, options: q.options, picture: q.picture || null }));
  } catch (_) {
    text = "Read the question once more, slowly. Which choices can you rule out?";
  }
  if (game.id !== id || !note.isConnected) return;
  note.textContent = text;
  say(text, "gentle");
}

async function why(game, screen, q, chosen) {
  const note = at(h("div", { class: "game-why-box", text: "Liza is thinking..." }), 30, 356, 740, 36);
  screen.appendChild(note);
  const id = game.id;
  let text;
  try {
    ({ text } = await api.send("POST", `/api/profiles/${state.profile.id}/games/explain`,
      { prompt: q.prompt, answer: q.answer, chosen, picture: q.picture || null }));
  } catch (_) {
    text = `The right answer is ${q.answer}.`;
  }
  if (game.id !== id || !note.isConnected) return;
  note.textContent = text;
  say(text, "gentle");
}

// ----- truefalse: statements against the clock (kg_games._tf_*) -----
function truefalse(game) {
  const items = game.round.statements;
  game.ends = game.ends || Date.now() + game.round.seconds * 1000;
  if (game.index >= items.length || Date.now() >= game.ends) return finish(game, game.score, game.outOf || items.length);
  const item = items[game.index];
  const { screen, colour } = page(game, "True or false? Beat the clock!", [game.index, items.length]);
  screen.appendChild(at(h("div", { class: "tf-card", text: item.text, style: { borderColor: colour } }), 80, 96, 640, 132));
  let answered = false;
  [["✔ TRUE", "#16A34A", true], ["✖ FALSE", "#DC2626", false]].forEach(([label, fill, value], side) => {
    const x = side === 0 ? 120 : 420;
    screen.appendChild(at(h("button", { class: "tf-btn", text: label, style: { background: fill }, onclick: () => {
      if (answered || !live(game)) return;
      answered = true;
      point(game, item, value === item.true);
      if (value === item.true) cheer(x + 130, 290, 10, 80); else oops(x + 130, 290);
      game.index++;
      setTimeout(() => { if (live(game)) truefalse(game); }, 450);
    } }), x, 250, 260, 80));
  });
  const fill = h("div");
  screen.appendChild(at(h("div", { class: "tf-clock" }, fill), 80, 346, 640, 14));
  const total = game.round.seconds * 1000, id = game.id;
  const tick = () => {
    if (!live(game) || game.id !== id || answered) return;
    const left = game.ends - Date.now();
    if (left <= 0) { answered = true; return finish(game, game.score, game.outOf || items.length); }
    fill.style.width = `${(100 * left) / total}%`;
    setTimeout(tick, 250);
  };
  tick();
  if (game.index === 0) saySoon("True or false? Quick!");
}

// ----- order: tap them in the right order (kg_games._order_*) -----
function order(game) {
  const rounds = game.round.rounds;
  if (game.index >= rounds.length) return finish(game, game.score, game.outOf || rounds.length);
  const rnd = rounds[game.index];
  game.placed = game.placed || [];
  const { screen, colour } = page(game, rnd.prompt, [game.index, rounds.length]);
  screen.appendChild(at(h("div", { class: "game-prompt", text: rnd.prompt }), 0, 92, 800));
  const n = rnd.answer.length, w = Math.min(170, Math.floor(720 / n));
  rnd.answer.forEach((item, i) => {
    const filled = i < game.placed.length;
    screen.appendChild(at(h("div", { class: `order-slot${filled ? " on" : ""}${filled && isPicture(item) ? " pic" : ""}` },
      h("i", { text: String(i + 1) }), filled ? item : ""), 400 - (n * w) / 2 + i * w + 5, 136, w - 10, 74));
  });
  rnd.items.forEach((item, i) => {
    if (game.placed.includes(item)) return;
    const x = 400 - (n * w) / 2 + i * w;
    screen.appendChild(at(h("button", { class: `order-item${isPicture(item) ? " pic" : ""}`, text: item, style: { background: colour }, onclick: () => {
      if (!live(game)) return;
      if (item !== rnd.answer[game.placed.length]) { game.missed = true; oops(x + w / 2, 290); return; }
      game.placed.push(item);
      if (game.placed.length < n) return order(game);
      point(game, rnd, !game.missed, true);
      order(game);                       // shows the finished row
      cheer(400, 175, 16, 160);
      game.index++; game.placed = []; game.missed = false;
      setTimeout(() => { if (live(game)) order(game); }, 1000);
    } }), x + 5, 250, w - 10, 80));
  });
  if (!game.placed.length) say(rnd.prompt, "curious");
}

// ----- Spelling Bee: she says the word, they spell it (kg_games._bee_*) -----
function bee(game) {
  const words = game.round.words;
  if (game.index >= words.length) return finish(game, game.score, game.outOf || words.length);
  const word = words[game.index];
  game.typed = game.typed || "";
  const fresh = !game.typed && game.drawn !== game.index;
  if (fresh) { game.drawn = game.index; game.missed = false; }
  const { screen } = page(game, "Listen, then spell the word", [game.index, words.length]);
  if (fresh) banner(screen, game, word);
  const n = word.word.length, size = Math.min(52, Math.floor(640 / n));
  [...word.word].forEach((_, i) => screen.appendChild(at(h("div", { class: `word-slot${i < game.typed.length ? " on" : ""}`,
    text: game.typed[i] || "" }), 400 - (n * size) / 2 + i * size + 3, 90, size - 6, size - 6)));
  ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"].forEach((row, r) => [...row].forEach((letter, i) => {
    screen.appendChild(at(h("button", { class: "word-tile bee-key", text: letter, onclick: () => key(letter) }),
      400 - (row.length * 70) / 2 + i * 70, 170 + r * 64, 64, 56));
  }));
  pill(screen, ROW3[1], "Say it again", () => say(word.say, "curious"), { primary: true });
  pill(screen, ROW3[2], "Rub out", () => { game.typed = game.typed.slice(0, -1); bee(game); });
  if (fresh) { say("Spell...", "curious"); sayAlso(word.say, "curious"); }
  function key(letter) {
    if (!live(game) || game.index >= words.length) return;
    game.typed += letter;
    if (game.typed.length < n) return bee(game);
    const right = game.typed === word.word;
    point(game, word, right && !game.missed);
    if (right) cheer(400, 118, 16, 140);
    else {
      bee(game);
      stage.appendChild(at(h("div", { class: "game-why", text: `Not quite! It's ${word.word}. Let's try the next one.` }), 0, 150, 800));
      say(`It's spelled ${[...word.word].join(" ")}.`, "gentle");
    }
    game.index++; game.typed = "";
    setTimeout(() => { if (live(game)) bee(game); }, right ? 1000 : 2600);
  }
}

// ----- Say It: a picture and a word; the child says it, Liza listens (kg_games._say_*) -----
function sayIt(game, status = null) {
  const words = game.round.words;
  if (game.index >= words.length) return finish(game, game.score, game.outOf || 3 * words.length);
  const word = words[game.index];
  const fresh = game.drawn !== game.index;
  if (fresh) Object.assign(game, { drawn: game.index, go: 0, best: 0, last: null, listening: false });
  const { screen } = page(game, "Listen, then say it!", [game.index, words.length]);
  const card = h("div", { class: "vis-card say-card" }, h("span", { class: "say-pic", text: word.picture || "🗣️" }));
  if (word.review) card.appendChild(h("span", { class: "say-review", text: "🔁 Practice word" }));
  screen.appendChild(at(card, 60, 78, 312, 252));
  const size = word.word.length <= 9 ? 52 : word.word.length <= 13 ? 40 : 32;
  screen.appendChild(at(h("div", { class: "say-word", text: word.word, style: { fontSize: `${size}px` } }), 388, 100, 384, 80));
  const row = h("div", { class: "say-stars" });
  for (let i = 0; i < 3; i++) row.appendChild(h("span", { class: game.last !== null && i < game.last ? "on" : "", text: game.last !== null && i < game.last ? "★" : "☆" }));
  screen.appendChild(at(row, 388, 190, 384, 60));
  screen.appendChild(at(h("div", { class: `say-status${game.listening ? " on" : ""}`,
    text: status || (game.listening ? "🎤 I'm listening..." : "Tap “Say it” and say the word") }), 388, 266, 384, 30));
  pill(screen, ROW3[1], "Hear it", () => say(word.word, "curious"));
  pill(screen, ROW3[2], "Say it", () => sayListen(game), { primary: true });
  if (fresh) {
    say(word.review ? "Let's practise this one again!" : "Say...", "curious");
    sayAlso(`${word.word}.`, "curious");
    sayListen(game);
  }
}

async function sayListen(game) {
  if (game.listening || game.index >= game.round.words.length) return;
  const index = game.index, word = game.round.words[index];
  const here = () => live(game) && game.index === index;
  game.listening = true;
  await speaker.finished();
  if (!here()) { game.listening = false; return; }
  sayIt(game);
  react(game, "nudge", "I'm listening...");
  const heard = (await hear({ startS: 6, phraseS: 5, endS: 1.0 })).trim();
  game.listening = false;
  if (!here()) return;
  let out;
  try {
    out = await api.send("POST", `/api/profiles/${state.profile.id}/games/say`,
      { word: word.word, heard, go: game.go, best: game.best, picture: word.picture || "" });
  } catch (_) { return sayIt(game, "Liza couldn't check that. Try again!"); }
  if (!here()) return;
  Object.assign(game, { go: out.go, best: out.best, last: out.stars });
  sayIt(game, heard ? `I heard: “${heard.slice(0, 30)}”` : "I couldn't hear you");
  if (out.stars === 3) { react(game, "happy"); cheer(580, 140, 16, 140); }
  else if (heard) react(game, out.done ? "oops" : "nudge");
  out.lines.forEach(([text, tone], i) => (i ? sayAlso : say)(text, tone));
  if (!heard) return;                 // they tap Say it again
  if (!out.done) return sayListen(game);
  game.score += out.best;
  game.index++;
  await speaker.finished();
  setTimeout(() => { if (live(game)) sayIt(game); }, 700);
}

// ----- KG play time: shared bits (kg_games._game_next) -----
function nextStep(game, draw, delay = 900) {
  game.index++;
  speaker.finished().then(() => setTimeout(() => { if (live(game)) draw(game); }, delay));
}

// ----- Picture Puzzle: tap two pieces to swap them (kg_games._jig_*) -----
const JIG = [220, 88, 480, 300];
function jigsaw(game) {
  const puzzles = game.round.puzzles;
  if (game.index >= puzzles.length) return finish(game, game.score, game.outOf || puzzles.length);
  const pz = puzzles[game.index], g = pz.grid, [x0, y0, w, hgt] = JIG;
  if (game.jigFor !== game.index) {
    const order = [...Array(g * g).keys()];
    while (order.every((v, i) => v === i)) order.sort(() => Math.random() - 0.5);
    Object.assign(game, { jigFor: game.index, jigOrder: order, jigPick: null, jigDone: false });
    say("Swap the pieces to fix the picture! Tap one piece, then another.");
  }
  const { screen } = page(game, "Tap two pieces to swap them", [game.index, puzzles.length]);
  const src = `assets/jigsaw/${pz.picture}.jpg`;
  screen.appendChild(at(h("div", { class: "jig-frame" }), x0 - 8, y0 - 8, w + 16, hgt + 16));
  game.jigOrder.forEach((piece, slot) => {
    const r = Math.floor(slot / g), c = slot % g, pr = Math.floor(piece / g), pc = piece % g;
    screen.appendChild(at(h("button", { class: `jig-piece${game.jigPick === slot ? " on" : ""}`, onclick: () => tap(slot),
      style: { backgroundImage: `url(${src})`, backgroundSize: `${w}px ${hgt}px`,
        backgroundPosition: `-${(pc * w) / g}px -${(pr * hgt) / g}px` } }), x0 + (c * w) / g, y0 + (r * hgt) / g, w / g, hgt / g));
  });
  pill(screen, ROW3[2], "Peek", () => {
    const peek = at(h("img", { class: "jig-peek", src, alt: "" }), x0, y0, w, hgt);
    screen.appendChild(peek);
    setTimeout(() => peek.remove(), 1800);
  }, { primary: true });
  function tap(slot) {
    if (!live(game) || game.jigDone) return;
    if (game.jigPick === null) game.jigPick = slot;
    else if (game.jigPick === slot) game.jigPick = null;
    else {
      const o = game.jigOrder;
      [o[game.jigPick], o[slot]] = [o[slot], o[game.jigPick]];
      game.jigPick = null;
    }
    jigsaw(game);
    if (game.jigOrder.every((v, i) => v === i)) {
      game.jigDone = true;
      game.score += 1;
      react(game, "happy");
      cheer(460, 238, 24, 200);
      say(["You fixed it! What a lovely picture!", "Yay, all done! Brilliant!", "Perfect! You're a puzzle star!"][Math.floor(Math.random() * 3)]);
      nextStep(game, jigsaw, 1400);
    }
  }
}

// ----- Music Time: tap the glowing key (kg_games._music_*) -----
const KEY_HZ = { C: 261.63, D: 293.66, E: 329.63, F: 349.23, G: 392, A: 440, B: 493.88, C2: 523.25 };
const KEY_COLOURS = ["#EF4444", "#F97316", "#EAB308", "#22C55E", "#06B6D4", "#3B82F6", "#8B5CF6", "#EC4899"];
let audioCtx = null;
function playNote(note, instrument) {
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    const t = audioCtx.currentTime, f = KEY_HZ[note], out = audioCtx.createGain();
    out.connect(audioCtx.destination);
    const parts = instrument === "piano" ? [[1, 0.6, 3], [2, 0.3, 3], [3, 0.12, 3]] : [[1, 0.6, 5], [3.9, 0.25, 25]];
    for (const [mult, vol, decay] of parts) {
      const osc = audioCtx.createOscillator(), g = audioCtx.createGain();
      osc.frequency.value = f * mult;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(vol, t + 0.005);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 4 / decay);
      osc.connect(g).connect(out);
      osc.start(t);
      osc.stop(t + 4 / decay + 0.05);
    }
  } catch (_) { /* no sound on this browser */ }
}

function music(game, lit = null) {
  const songs = game.round.songs;
  if (game.index >= songs.length) return finish(game, game.score, game.outOf || songs.length);
  const song = songs[game.index], piano = game.round.instrument === "piano";
  if (game.musicFor !== game.index) {
    Object.assign(game, { musicFor: game.index, musicAt: 0, musicDone: false });
    say(`Let's play ${song.name}! Tap the key that glows.`);
  }
  const keys = ["C", "D", "E", "F", "G", "A", "B", "C2"];
  const want = song.notes[game.musicAt];
  const { screen } = page(game, `♪ ${song.name}  ·  ${game.musicAt} of ${song.notes.length} notes`, [game.index, songs.length]);
  keys.forEach((key, i) => {
    const top = piano ? 100 : 96 + i * 12, bottom = piano ? 372 : 360 - i * 8;
    const btn = h("button", { class: `music-key${piano ? " piano" : ""}${key === want ? " glow" : ""}${lit === key ? " lit" : ""}`,
      style: piano ? {} : { background: KEY_COLOURS[i] }, onclick: () => tap(key) }, h("b", { text: key.replace("2", "") }));
    screen.appendChild(at(btn, 120 + i * 80, top, 72, bottom - top));
    if (key === want) screen.appendChild(at(h("div", { class: "music-arrow", text: "▼" }), 120 + i * 80, top - 20, 72, 18));
  });
  pill(screen, ROW3[1], "Hear it", demo);
  function tap(key) {
    if (!live(game)) return;
    playNote(key, game.round.instrument);
    if (game.musicDemo || game.musicDone) return;
    if (key === song.notes[game.musicAt]) game.musicAt++;
    music(game, key);
    setTimeout(() => { if (live(game) && game.musicFor === game.index && !game.musicDone) music(game); }, 180);
    if (game.musicAt >= song.notes.length) {
      game.musicDone = true;
      game.score += 1;
      react(game, "happy");
      cheer(400, 200, 24, 200);
      say(["Beautiful music!", "You played the whole song!", "What a lovely song!"][Math.floor(Math.random() * 3)]);
      nextStep(game, music, 1200);
    }
  }
  function demo() {
    if (game.musicDemo) return;
    game.musicDemo = true;
    const idx = game.index;
    song.notes.forEach((n, i) => setTimeout(() => {
      if (!live(game) || game.index !== idx) return;
      playNote(n, game.round.instrument);
      music(game, n);
      if (i === song.notes.length - 1) setTimeout(() => { game.musicDemo = false; if (live(game)) music(game); }, 480);
    }, i * 480));
  }
}

// ----- Move with Liza: she says a move, the camera checks it (kg_games._move_*) -----
let moveCam = null;
async function move(game, status = "") {
  const moves = game.round.moves;
  if (game.index >= moves.length) {
    if (moveCam) { moveCam.stop(); moveCam = null; }
    return finish(game, game.score, game.outOf || moves.length);
  }
  const m = moves[game.index];
  const fresh = game.moveFor !== game.index;
  if (fresh) Object.assign(game, { moveFor: game.index, moveTries: 0, moveBusy: false });
  const { screen } = page(game, "Copy Liza's move!", [game.index, moves.length]);
  screen.appendChild(at(h("div", { class: "move-card" }, h("span", { class: "move-pic", text: m.picture }),
    h("b", { text: m.say }), h("small", { text: status })), 80, 96, 360, 276));
  const mirror = at(h("div", { class: "move-mirror" }), 464, 110, 310, 240);
  screen.appendChild(mirror);
  pill(screen, ROW3[2], "I did it!", () => result(true, true), { primary: true });
  if (game.moveCamTried === undefined) {
    game.moveCamTried = true;
    try { moveCam = new Camera(); await moveCam.start(mirror); } catch (_) { moveCam = null; }
    // Left the game (Levels, a tab, the end): the camera goes off.
    const cam = moveCam, watch = setInterval(() => {
      if (live(game) && game.round.engine === "move") return;
      clearInterval(watch);
      if (cam) cam.stop();
      if (moveCam === cam) moveCam = null;
    }, 1000);
  } else if (moveCam && moveCam.video) {
    mirror.replaceChildren(moveCam.video);
    moveCam.video.play().catch(() => {});
  }
  if (!moveCam) mirror.replaceChildren(h("div", { class: "move-nocam", text: "Do the move, then tap “I did it!”" }));
  if (fresh) {
    say(m.say);
    if (moveCam) speaker.finished().then(() => count(3));
  }
  function count(n) {
    if (!live(game) || game.moveFor !== game.index || game.moveBusy) return;
    if (n) { move(game, `${n}...`); return setTimeout(() => count(n - 1), 800); }
    game.moveBusy = true;
    move(game, "Hold it! 📸");
    check();
  }
  async function check() {
    let ok = null;
    try {
      const blob = await moveCam.frame();
      const image = await new Promise((r) => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
      ok = (await api.send("POST", `/api/profiles/${state.profile.id}/games/move`, { image, check: m.check })).ok;
    } catch (_) { ok = null; }
    if (live(game) && game.moveFor === game.index) result(ok);
  }
  function result(ok, honest = false) {
    if (!live(game) || game.index >= moves.length) return;
    game.moveBusy = false;
    if (ok) {
      game.score += 1;
      react(game, "happy");
      cheer(260, 190, 18, 140);
      say([honest ? "Great job!" : "I saw that! Great moves!", "Super! You did it!", "Wow, perfect!"][Math.floor(Math.random() * 3)]);
      nextStep(game, move, 900);
    } else if (ok === null) {
      move(game, "I can't see you. Did you do it? Tap “I did it!”");
      say("I can't see you right now. Did you do it? Tap I did it!", "gentle");
    } else if (!game.moveTries) {
      game.moveTries = 1;
      move(game, "Let's try once more!");
      say("Hmm, I didn't see it. Let's try once more!", "gentle");
      speaker.finished().then(() => count(3));
    } else {
      react(game, "oops");
      say("Good try! Next move!", "gentle");
      nextStep(game, move, 900);
    }
  }
}

// ----- English Lessons: warm-up, learn four words, practise, use them (kg_games._lesson_*) -----
const LESSON_STEP = { warmup: "1  Let's talk", learn: "2  New words", tap: "3  Practise", use: "4  Use it" };
function lesson(game, status = null) {
  const r = game.round, steps = r.steps;
  if (game.index >= steps.length) return finish(game, game.score, game.outOf || steps.length);
  const st = steps[game.index];
  const fresh = game.lessonFor !== game.index;
  if (fresh) Object.assign(game, { lessonFor: game.index, lessonGo: 0, lessonBest: 0, lessonMissed: false, lessonListening: false });
  const { screen } = page(game, `${r.topic}  ·  ${r.stage}  ·  ${LESSON_STEP[st.kind]}`);
  if (st.kind === "warmup") {
    screen.appendChild(at(h("div", { class: "lesson-talk" }, h("span", { text: "💬" }), h("b", { text: r.warmup }),
      h("small", { text: status || "" })), 100, 100, 600, 260));
    pill(screen, ROW3[2], "Next", () => nextStep(game, lesson, 100), { primary: true });
    if (fresh) {
      say(`Today we will learn about ${r.topic.toLowerCase()}!`);
      sayAlso(r.warmup, "curious");
      speaker.finished().then(async () => {
        if (!live(game) || game.index !== steps.indexOf(st)) return;
        react(game, "nudge", "I'm listening...");
        const heard = (await hear({ startS: 7, phraseS: 8, endS: 1.4 })).trim();
        if (!live(game) || game.lessonFor !== steps.indexOf(st)) return;
        say(heard ? ["Lovely!", "Oh, how nice!", "I like that too!"][Math.floor(Math.random() * 3)] : "That's okay! Let's learn some new words.", "warm");
        nextStep(game, lesson, 300);
      });
    }
    return;
  }
  if (st.kind === "tap") {
    screen.appendChild(at(h("div", { class: "game-prompt", text: st.prompt }), 0, 104, 800, 40));
    st.options.forEach((o, i) => {
      const cx = 400 + (i - (st.options.length - 1) / 2) * 190;
      screen.appendChild(at(h("button", { class: "lesson-pick", text: o, onclick: () => {
        if (!live(game)) return;
        if (o === st.answer) {
          if (!game.lessonMissed) game.score += 1;
          react(game, "happy"); cheer(cx, 240, 16, 140);
          say(["Yes!", "That's right!", "Well done!"][Math.floor(Math.random() * 3)]);
          nextStep(game, lesson, 500);
        } else { game.lessonMissed = true; react(game, "oops"); say("Try again!", "gentle"); }
      } }), cx - 80, 160, 160, 160));
    });
    if (fresh) say(st.prompt, "curious");
    return;
  }
  const target = st.kind === "learn" ? st.word : st.model;
  screen.appendChild(at(h("div", { class: "vis-card say-card" }, h("span", { class: "say-pic", text: st.picture })), 60, 84, 312, 246));
  if (st.kind === "learn") screen.appendChild(at(h("div", { class: "say-word", text: st.word, style: { fontSize: "52px" } }), 388, 100, 384, 80));
  else {
    screen.appendChild(at(h("div", { class: "say-word", text: st.ask, style: { fontSize: "26px" } }), 388, 92, 384, 70));
    screen.appendChild(at(h("div", { class: "say-status", text: `Say: “${st.model}”` }), 388, 170, 384, 30));
  }
  screen.appendChild(at(h("div", { class: `say-status${status ? " on" : ""}`, text: status || "🎤 Say it when the microphone is on" }), 388, 270, 384, 30));
  pill(screen, ROW3[1], "Hear it", () => say(target, "curious"));
  pill(screen, ROW3[2], "Say it", listenNow, { primary: true });
  if (fresh) {
    say(st.kind === "learn" ? `${st.word[0].toUpperCase() + st.word.slice(1)}! Can you say ${st.word}?` : st.ask, "curious");
    listenNow();
  }
  async function listenNow() {
    if (game.lessonListening) return;
    game.lessonListening = true;
    const idx = game.index;
    await speaker.finished();
    if (!live(game) || game.index !== idx) { game.lessonListening = false; return; }
    react(game, "nudge", "I'm listening...");
    const heard = (await hear({ startS: 6, phraseS: 6, endS: 1.2 })).trim();
    game.lessonListening = false;
    if (!live(game) || game.index !== idx) return;
    let out;
    try {
      out = await api.send("POST", `/api/profiles/${state.profile.id}/games/say`,
        { word: st.word, heard, go: game.lessonGo, best: game.lessonBest, picture: st.picture, record: st.kind === "learn" });
    } catch (_) { return lesson(game, "Liza couldn't check that. Try again!"); }
    if (!live(game) || game.index !== idx) return;
    Object.assign(game, { lessonGo: out.go, lessonBest: out.best });
    lesson(game, heard ? `I heard: “${heard.slice(0, 40)}”` : "I couldn't hear you");
    if (!heard) return say("I couldn't hear you. Tap Say it and try!", "gentle");
    if (out.stars >= 2) { react(game, "happy"); cheer(580, 140, 14, 120); say(["Perfect!", "Great speaking!", "Yes! Well said!"][Math.floor(Math.random() * 3)]); }
    else if (!out.done) { react(game, "nudge"); say("Almost! Listen:", "gentle"); sayAlso(target, "gentle"); sayAlso("Your turn!", "warm"); return listenNow(); }
    else { react(game, "oops"); say(`Good try! It's: ${target}.`, "gentle"); }
    if (out.best >= 2) game.score += 1;
    nextStep(game, lesson, 700);
  }
}

// ----- Guess My Secret: yes/no questions, then a guess (kg_games._guess_*) -----
function guess(game) {
  const puzzles = game.round.puzzles;
  game.outOf = 3 * puzzles.length;
  game.asked = game.asked || [];
  if (game.index === 0 && !game.asked.length && !game.wrong) saySoon("I'm thinking of something. Ask me questions, then guess!");
  if (game.index >= puzzles.length) return finish(game, game.score, game.outOf);
  const pz = puzzles[game.index], secret = pz.cards[pz.secret];
  const { screen } = page(game, "Ask yes/no questions, then tap your guess", [game.index, puzzles.length]);
  pz.questions.forEach((q, i) => {
    const asked = game.asked.includes(q.trait), yes = Boolean(secret.traits[q.trait]);
    const el = h("button", { class: `guess-q${asked ? (yes ? " yes" : " no") : ""}`, onclick: () => {
      if (asked || !live(game)) return;
      game.asked.push(q.trait);
      say(yes ? ["Yes!", "Yes, it does!", "Yep!"][i % 3] : ["No.", "Nope!", "No, it doesn't."][i % 3]);
      guess(game);
    } }, h("b", { text: q.text }), asked ? h("i", { text: yes ? "YES" : "NO" }) : null);
    screen.appendChild(at(el, 30, 86 + i * 50, 300, 44));
  });
  const cols = pz.cards.length <= 6 ? 3 : 4, w = Math.floor((430 - 8 * (cols - 1)) / cols);
  pz.cards.forEach((card, i) => {
    const out = game.asked.some((t) => Boolean(card.traits[t]) !== Boolean(secret.traits[t]));
    const el = h("button", { class: `guess-card${out ? " out" : ""}`, onclick: () => pick(i) },
      h("span", { text: card.picture }), h("small", { text: card.name[0].toUpperCase() + card.name.slice(1) }));
    screen.appendChild(at(el, 346 + (i % cols) * (w + 8), 86 + Math.floor(i / cols) * 100, w, 92));
  });
  function pick(i) {
    if (!live(game)) return;
    if (i !== pz.secret) {
      game.streak = 0; game.wrong = (game.wrong || 0) + 1;
      say(`Not the ${pz.cards[i].name}! Ask me another question.`, "gentle");
      return;
    }
    const asked = game.asked.length + 2 * (game.wrong || 0);
    const points = asked <= 2 ? 3 : asked <= 4 ? 2 : 1;
    game.score += points;
    say(`Yes! It was the ${secret.name}! ${points === 3 ? "Brilliant detective work!" : "Well done!"}`);
    cheer(560, 200, 20, 160);
    game.index++; game.asked = []; game.wrong = 0;
    setTimeout(() => { if (live(game)) guess(game); }, 1600);
  }
}

// ----- Story Quest: scenes, each with a question to go on (kg_games._story_*) -----
function story(game) {
  const tale = game.round.stories[0];
  game.outOf = tale.scenes.length;
  if (game.index === 0 && game.drawn === undefined) saySoon(`Story time! ${tale.title}.`);
  if (game.index >= tale.scenes.length) {
    const { screen } = page(game, tale.title);
    screen.appendChild(at(h("div", { class: "story-end", text: tale.ending }), 80, 100, 640, 200));
    say(tale.ending, "warm");
    return setTimeout(() => { if (live(game)) finish(game, game.score, game.outOf); }, 4500);
  }
  const scene = tale.scenes[game.index];
  if (game.drawn !== game.index) {
    game.drawn = game.index; game.missed = false; game.tries = []; game.guided = false;
    say(scene.text, "warm"); sayAlso(scene.prompt, "curious");
  }
  const { screen, colour } = page(game, tale.title, [game.index, tale.scenes.length]);
  // The scene as a picture-book page: the drawing on the left, the words beside it.
  visualCard(screen, scene.visual || { kind: "emoji", items: ["📖"] });
  // Little ones cannot read the sentences yet: the picture and Liza's voice
  // carry the story (Mayer: narration + picture beats words on screen), and
  // the words are there on a tap for the grown-up beside them.
  const words = at(h("div", { class: "story-scene side", text: scene.text }), SIDE[0], SIDE[1], SIDE[2], 98);
  screen.appendChild(words);
  if (isKG(state.profile)) {
    words.style.display = "none";
    const listen = at(h("button", { class: "choice-btn side listen-btn", onclick: () => say(scene.text, "warm") },
      h("span", { text: "🔊" }), h("span", { text: "Hear it again" })), SIDE[0], SIDE[1] + 14, 250, 64);
    const show = at(h("button", { class: "choice-btn side words-btn", text: "Aa  Words" }), SIDE[0] + 262, SIDE[1] + 14, 126, 64);
    show.onclick = () => { words.style.display = ""; listen.style.display = show.style.display = "none"; };
    words.onclick = () => { words.style.display = "none"; listen.style.display = show.style.display = ""; };
    listen.style.borderColor = show.style.borderColor = colour;
    screen.append(listen, show);
  } else if ([1, 2].includes(band())) {
    // Classes 1-4 read the page to her (Ello-style): she waits for the whole
    // page, then praises, and practises at most two words with them.
    words.style.width = `${SIDE[2] - 62}px`;
    const mic = at(h("button", { class: "read-btn", title: "Read it to Liza" }, h("span", { text: "🎤" }), h("small", { text: "Read" })),
      SIDE[0] + SIDE[2] - 54, SIDE[1], 54, 98);
    mic.onclick = () => readAloud(game, scene, words, mic);
    screen.appendChild(mic);
  }
  screen.appendChild(at(h("div", { class: "game-prompt side", text: scene.prompt, style: { fontSize: promptSize(scene.prompt) } }), SIDE[0], SIDE[1] + 100, SIDE[2], 42));
  let answered = false;
  const spots = slots(scene.options.length, [SIDE[0], SIDE[1] + 146, SIDE[2], SIDE[3] - 140], tooLong(scene.options));
  scene.options.forEach((option, i) => {
    const [bx, by, bw, bh] = spots[i];
    const btn = answerButton(option, scene.option_pictures, tooLong(scene.options) ? " side stack" : " side");
    btn.style.borderColor = colour;
    btn.onclick = () => {
      if (answered || !live(game)) return;
      if (option !== scene.answer) {
        game.missed = true;
        oops(bx + bw / 2, by + bh / 2);
        if (!game.tries.includes(option)) game.tries.push(option);
        if (game.tries.length === 2 && !game.guided && scene.options.length > 2) {
          react(game, "oops");
          return guide(game, screen, { prompt: `${scene.text} ${scene.prompt}`, options: scene.options });
        }
        return missed(game);
      }
      answered = true;
      point(game, scene, !game.missed, true);
      btn.classList.add("right");
      cheer(bx + bw / 2, by + bh / 2, 14, 120);
      game.index++;
      setTimeout(() => { if (live(game)) story(game); }, 900);
    };
    screen.appendChild(at(btn, bx, by, bw, bh));
  });
  armNudge(game, { prompt: `${scene.text} ${scene.prompt}`, options: scene.options }, screen);
}

const band = () => {
  const c = String(state.profile.class || "");
  return isKG(state.profile) ? 0 : ({ 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 4, 8: 4 })[c] || 5;
};

async function readAloud(game, scene, words, mic) {
  if (mic.classList.contains("on")) return;
  const id = game.id;
  clearTimeout(game.nudge);
  speaker.stop();
  mic.classList.add("on");
  mic.querySelector("small").textContent = "Listening";
  react(game, "nudge", "I'm listening...");
  // A whole page, read slowly: a long wait to start, and a long pause ends it.
  // Seeded with the names only: seeding with the whole page would let Whisper
  // "hear" the page whatever was read.
  const names = [...new Set(scene.text.match(/\b[A-Z][a-z]+\b/g) || [])].join(" ");
  const heard = await hear({ startS: 8, phraseS: 45, endS: 2.6, seed: names });
  mic.classList.remove("on");
  mic.querySelector("small").textContent = "Read";
  if (game.id !== id || !words.isConnected) return;
  let out;
  try { out = await api.send("POST", `/api/profiles/${state.profile.id}/games/read`, { text: scene.text, heard }); }
  catch (_) { return; }
  if (game.id !== id || !words.isConnected) return;
  // The words to practise, marked in the page itself.
  if (out.missed.length) {
    const marked = new Set(out.missed.map((w) => w.toLowerCase()));
    words.replaceChildren(...scene.text.split(/(\s+)/).map((part) =>
      marked.has(part.replace(/[^A-Za-z']/g, "").toLowerCase()) ? h("mark", { text: part }) : document.createTextNode(part)));
  }
  react(game, out.score >= 0.55 ? "happy" : "oops");
  if (out.score >= 0.85 && heard) cheer(SIDE[0] + 190, SIDE[1] + 50, 16, 120);
  say(out.line, "warm");
  if (out.missed.length && out.score >= 0.55) out.missed.forEach((w) => sayAlso(`${w}.`, "gentle"));
  if (heard && out.score < 0.55) sayAlso(scene.text, "warm");
}

// ----- Tug of War, Rocket Race, Boat Race: race Liza (kg_games._tug_*; duel.js draws the scene) -----
const DUEL_INTRO = {
  tug: "Tug of war! Answer before I do, and the rope comes your way!",
  rocket: "Rocket race to the Moon! Answer before I do and your rocket zooms ahead!",
  boat: "Boat race! Every right answer rows your boat forward. Ready, row!",
};
const DUEL_WON = { tug: "You won the tug of war!", rocket: "You reached the Moon first!", boat: "Your boat won the race!" };

function tug(game) {
  const r = game.round, win = r.win || 5, theme = r.theme || "tug";
  if (!game.tug) { game.tug = { you: 0, liza: 0, pos: 0 }; saySoon(DUEL_INTRO[theme] || DUEL_INTRO.tug); }
  const t = game.tug;
  const over = theme === "tug" ? Math.abs(t.pos) >= win : Math.max(t.you, t.liza) >= win;
  if (over || game.index >= r.questions.length) {
    game.outOf = Math.max(1, game.index);
    saySoon(t.you > t.liza ? DUEL_WON[theme] || DUEL_WON.tug : t.liza > t.you ? "I won this time! Rematch?" : "It's a draw!");
    return finish(game, game.score, game.outOf);
  }
  const q = r.questions[game.index];
  game.missed = false;
  const { screen, colour } = page(game, "Answer before Liza does!");
  const view = duelScene(theme, avatar(state.profile.avatar), { ...t, win, pull: null });
  screen.appendChild(at(view.el, 24, 78, 752, 150));
  // The scores: bottom corners under the rope; in a race they label the two lanes.
  const chips = theme === "tug" ? [[34, 200], [680, 200]] : [[32, 78 + LANES[0] - 11], [32, 78 + LANES[1] - 11]];
  [[`You  ${t.you}`, "you"], [`Liza  ${t.liza}`, "liza"]].forEach(([text, who], i) =>
    screen.appendChild(at(h("b", { class: `duel-chip ${who}`, text }), chips[i][0], chips[i][1], 86, 22)));
  screen.appendChild(at(h("div", { class: "game-prompt", text: q.prompt,
    style: { fontSize: q.prompt.length < 34 ? "24px" : q.prompt.length < 60 ? "19px" : "16px" } }), 50, 236, 700, 28));
  const n = q.options.length;
  const grid = n > 2 && Math.max(...q.options.map((o) => String(o).length)) > 12;     // long answers: two by two
  const cols = grid ? 2 : n;
  const w = Math.min(grid ? 340 : 170, Math.floor((700 - 12 * (cols - 1)) / cols)), bh = grid ? 32 : 60;
  let answered = false, timer = null;
  const buttons = {};
  q.options.forEach((option, i) => {
    const btn = h("button", { class: `choice-btn${grid ? " small" : ""}`, text: option, style: { borderColor: colour } });
    btn.addEventListener("click", () => {
      if (answered || !live(game) || btn.classList.contains("out")) return;
      if (option !== q.answer) { game.missed = true; btn.classList.add("out"); missed(game); return; }
      resolve(true);
    });
    buttons[option] = btn;
    const col = i % cols, row = Math.floor(i / cols), inRow = Math.min(cols, n - row * cols);   // a lone last answer sits in the middle
    screen.appendChild(at(btn, 400 - (inRow * w + 12 * (inRow - 1)) / 2 + col * (w + 12), 272 + row * (bh + 6), w, bh));
  });
  // Liza's thinking bar: when it fills, she answers and moves.
  const fill = h("div");
  screen.appendChild(at(h("div", { class: "tug-bar" }, fill), 230, 348, 340, 16));
  screen.appendChild(at(h("div", { class: "tug-thinking", text: "Liza is thinking..." }), 0, 366, 800, 18));
  say(q.prompt.replace("= ?", "is what?").replace("−", "minus").replace("×", "times").replace("÷", "divided by"), "curious");
  const from = Date.now(), due = from + r.liza_s * 1000, id = game.id;
  const tick = () => {
    if (answered || !live(game) || game.id !== id || !fill.isConnected) return;
    const share = Math.min(1, (Date.now() - from) / (due - from));
    fill.style.width = `${Math.max(5, 100 * share)}%`;
    if (share >= 1) return resolve(false);
    timer = setTimeout(tick, 100);
  };
  tick();
  function resolve(you) {
    answered = true; clearTimeout(timer);
    buttons[q.answer].classList.add("right");
    const before = { ...t };
    if (you) {
      if (game.missed) game.missedItems.push(q);     // right in the end, after a wrong tap
      point(game, q, true); t.you++; t.pos++;
      cheer(400, 300, 12, 90);
    } else {
      point(game, q, false); t.liza++; t.pos--;
      say(`Got it! It's ${q.answer}.`);
    }
    game.index++;
    // The rope (or the rocket, or the boat) moves over about a second.
    const who = you ? "you" : "liza", start = performance.now();
    const move = (now) => {
      const p = Math.min(1, (now - start) / 700), ease = 1 - (1 - p) ** 3;
      const shown = {};
      for (const k of ["you", "liza", "pos"]) shown[k] = before[k] + (t[k] - before[k]) * ease;
      view.set({ ...shown, win, pull: [who, p] });
      if (p < 1 && view.el.isConnected) requestAnimationFrame(move);
    };
    requestAnimationFrame(move);
    setTimeout(() => { if (live(game)) tug(game); }, you ? 1200 : 1800);
  }
}

// ----- Word Rescue: a clue, a word, balloons for lives (kg_games._rescue_*) -----
function rescue(game) {
  const r = game.round, words = r.words;
  if (game.index >= words.length) return finish(game, game.score, game.outOf || words.length);
  const item = words[game.index], word = item.word;
  const fresh = game.drawn !== game.index;
  if (fresh) { game.drawn = game.index; game.guessed = new Set([word[0], word[word.length - 1]].slice(0, r.reveal || 0)); game.wrong = new Set(); game.done = null; }
  const { screen, colour } = page(game, "Guess the word, letter by letter", [game.index, words.length]);
  if (fresh) banner(screen, game, item);
  screen.appendChild(at(h("div", { class: "rescue-cat", text: (item.category || "Word").toUpperCase(), style: { background: colour } }), 330, 84, 140, 20));
  screen.appendChild(at(h("div", { class: "game-prompt rescue-clue", text: item.clue }), 40, 108, 720));
  // The balloons, the basket and the kitten.
  const lost = game.wrong.size, done = game.done;
  const left = done === "landed" ? 0 : r.lives - lost;
  const drop = done === "saved" ? -24 : done === "landed" ? 96 : (70 * lost) / r.lives;
  const by = 262 + drop, cx = 140;
  const lines = [];
  for (let i = 0; i < left; i++) {
    const bx = cx + (i - (left - 1) / 2) * Math.min(26, 150 / Math.max(1, left)), byy = by - 86 - (i % 2 ? 12 : 0);
    lines.push(`<line x1="${bx}" y1="${byy + 14}" x2="${cx}" y2="${by - 22}"/>`);
    screen.appendChild(at(h("span", { class: "rescue-emoji", text: "🎈", style: { fontSize: "28px" } }), bx - 16, byy - 18, 32, 36));
  }
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "rescue-strings"); svg.setAttribute("viewBox", "0 0 800 480");
  svg.innerHTML = lines.join("");
  screen.insertBefore(at(svg, 0, 0, 800, 480), screen.firstChild?.nextSibling || null);
  screen.appendChild(at(h("span", { class: "rescue-emoji", text: "🐱", style: { fontSize: "28px" } }), cx - 17, by - 38, 34, 36));
  screen.appendChild(at(h("span", { class: "rescue-emoji", text: "🧺", style: { fontSize: "48px" } }), cx - 30, by - 22, 60, 60));
  screen.appendChild(at(h("div", { class: "rescue-grass", text: done ? "" : `${left} balloon${left === 1 ? "" : "s"} left` }), 40, 352, 200, 28));
  if (done) screen.appendChild(at(h("div", { class: `rescue-done ${done}`, text: done === "saved" ? "Saved!" : "Soft landing!" }), 40, done === "saved" ? 184 : 208, 200, 24));
  // The word, then the keyboard with used letters coloured.
  const n = word.length, size = Math.min(40, Math.floor(470 / n));
  [...word].forEach((ch, i) => {
    const show = game.guessed.has(ch) || done === "landed";
    screen.appendChild(at(h("div", { class: `word-slot${show && game.guessed.has(ch) ? " on" : show ? " told" : ""}`, text: show ? ch : "" }),
      520 - (n * size) / 2 + i * size + 2, 152, size - 4, size));
  });
  ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"].forEach((row, ri) => [...row].forEach((letter, i) => {
    const cls = game.guessed.has(letter) ? " good" : game.wrong.has(letter) ? " bad" : "";
    screen.appendChild(at(h("button", { class: `word-tile rescue-key${cls}`, text: letter, onclick: () => key(letter) }),
      520 - (row.length * 49) / 2 + i * 49, 210 + ri * 52, 44, 44));
  }));
  if (fresh) say(item.clue, "curious");
  function key(letter) {
    if (!live(game) || game.done || game.guessed.has(letter) || game.wrong.has(letter)) return;
    if (word.includes(letter)) {
      game.guessed.add(letter);
      if ([...word].every((c) => game.guessed.has(c))) { game.done = "saved"; point(game, item, true); say("You saved it!"); }
    } else {
      game.wrong.add(letter);
      if (game.wrong.size >= r.lives) { game.done = "landed"; point(game, item, false); say(`Soft landing! The word was ${word}.`, "gentle"); }
    }
    rescue(game);
    if (game.done) {
      if (game.done === "saved") cheer(140, 200, 16, 110);
      game.index++;
      setTimeout(() => { if (live(game)) rescue(game); }, game.done === "saved" ? 1400 : 2600);
    }
  }
}

// ----- Make a Game: any topic the child names (kg_games.show_make / make_game) -----
export async function makeScreen() {
  speaker.stop();
  const screen = frame("play", "Make a game");
  const board = at(h("div", { class: "level-board make-board" }), 14, 74, 772, 330);
  board.style.setProperty("--c", "#F97316");
  const input = h("input", { class: "make-input", type: "text", maxLength: 40, placeholder: "Type a topic...",
    "aria-label": "Topic for the game" });
  const goBtn = h("button", { class: "make-go", text: "Make it ▶", onclick: () => makeGame(input.value) });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") makeGame(input.value); });
  const chips = h("div", { class: "make-chips" });
  board.append(
    at(h("button", { class: "clay-back", text: "‹ Games", onclick: () => go("play") }), 12, 10, 100, 36),
    at(h("b", { class: "level-title make-title", text: "What should our game be about?" }), 120, 6, 640, 34),
    at(h("small", { class: "level-sub make-sub", text: "Tap a topic or type your own -- Liza writes the questions!" }), 120, 40, 640, 20),
    at(chips, 20, 74, 732, 96),
    at(input, 96, 176, 440, 50), at(goBtn, 548, 176, 128, 50),
    at(h("div", { class: "make-note", text: "Liza writes 8 questions just for you, and checks every answer before you see it." }), 40, 252, 692, 24));
  screen.appendChild(board);
  say("What should our game be about? Tap one, or type your own!");
  try {
    const { topics } = await api.get(`/api/profiles/${state.profile.id}/make-topics`);
    for (const topic of topics) chips.appendChild(h("button", { class: "make-chip", text: topic, onclick: () => makeGame(topic) }));
  } catch (_) { /* typing still works */ }
}

// game_bank.make_game_topic / clean_topic: "make a game about volcanoes",
// "quiz me on fractions" -> the topic, or null.
const RE_MAKE_GAME = /\b(?:make|create|start|play|give me|have|do)\b[^.?!]{0,20}?\b(?:game|quiz)\b\s+(?:about|on|of|for)\s+(?:the\s+)?([a-z0-9][a-z0-9 '\-]{1,40}?)(?:\s+(?:please|now|liza|for me))*\s*[.?!]*$|\bquiz me\s+(?:about|on)\s+(?:the\s+)?([a-z0-9][a-z0-9 '\-]{1,40}?)(?:\s+(?:please|now|liza))*\s*[.?!]*$/i;
const RE_TOPIC_NO = /\b(?:kill\w*|murder\w*|gun\w*|bomb\w*|weapon\w*|war|blood|gore|sex\w*|naked|drug\w*|alcohol|beer|wine|smok\w*|cigarette\w*|suicide|horror|ghost\w*|swear\w*|curse\w*|hate)\b/i;
export function makeGameTopic(said) {
  const m = RE_MAKE_GAME.exec(String(said || "").trim());
  if (!m) return null;
  const topic = (m[1] || m[2]).replace(/[^A-Za-z0-9 '\-]/g, " ").split(/\s+/).join(" ").slice(0, 40).trim();
  return topic.length >= 2 && !RE_TOPIC_NO.test(topic) ? topic : null;
}

export async function makeGame(topic) {
  topic = String(topic || "").trim();
  if (topic.length < 2) return toast("Type a topic first!");
  const game = { key: "make", round: { title: `Game: ${topic}`, picture: "🪄", colour: "#F97316" }, level: 1, id: ++session };
  const { screen } = page(game, `Liza is making your game about ${topic}`);
  screen.appendChild(at(h("div", { class: "make-wand", text: "🪄" }), 350, 130, 100, 90));
  const note = at(h("div", { class: "game-prompt", text: "Writing your questions..." }), 50, 236, 700);
  screen.append(note, at(h("div", { class: "tug-thinking", text: "This takes about ten seconds" }), 0, 286, 800, 20));
  say(`Ooh, ${topic}! Give me a few seconds to make your game.`);
  let round;
  try {
    round = await api.send("POST", `/api/profiles/${state.profile.id}/games/make`, { topic });
  } catch (err) {
    if (game.id !== session) return;
    note.textContent = err.message;
    pill(screen, ROW3[2], "Pick a topic", () => makeScreen(), { primary: true });
    return;
  }
  if (game.id !== session) return;
  start("make", round, 1);
}

// ----- Snakes & Ladders against Liza: answer right to roll (kg_games._board_*) -----
const CELL = 54, BX = 34, BY = 90;
function boardXY(n) {
  n = Math.max(1, n);
  const row = Math.floor((n - 1) / 6);
  let col = (n - 1) % 6;
  if (row % 2) col = 5 - col;
  return [BX + col * CELL + CELL / 2, BY + (4 - row) * CELL + CELL / 2];
}

function board(game) {
  if (!game.bd) {
    game.bd = { you: 0, liza: 0, asked: 0, msg: "", dice: 0 };
    saySoon("Snakes and ladders! Answer right to roll the dice. First to thirty wins!");
  }
  boardAsk(game);
}

function boardDraw(game, ask) {
  const r = game.round, bd = game.bd;
  const { screen, colour } = page(game, "Answer to roll -- first to 30 wins!");
  let cells = "", art = "";
  for (let n = 1; n <= r.size; n++) {
    const [x, y] = boardXY(n);
    cells += `<rect x="${x - CELL / 2}" y="${y - CELL / 2}" width="${CELL}" height="${CELL}" fill="${n === r.size ? "#FDE68A" : n % 2 ? "#FEF3C7" : "#E0F2FE"}" stroke="#CBD5E1"/>`
      + `<text x="${x - CELL / 2 + 4}" y="${y - CELL / 2 + 12}" class="bd-num">${n}</text>`;
  }
  for (const [a, b] of r.ladders) {
    const [x1, y1] = boardXY(a), [x2, y2] = boardXY(b);
    const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1, ox = (-dy / len) * 7, oy = (dx / len) * 7;
    art += `<line x1="${x1 + ox}" y1="${y1 + oy}" x2="${x2 + ox}" y2="${y2 + oy}" class="bd-rail"/><line x1="${x1 - ox}" y1="${y1 - oy}" x2="${x2 - ox}" y2="${y2 - oy}" class="bd-rail"/>`;
    for (let k = 1; k < Math.floor(len / 14); k++) {
      const f = (k * 14) / len;
      art += `<line x1="${x1 + dx * f + ox}" y1="${y1 + dy * f + oy}" x2="${x1 + dx * f - ox}" y2="${y1 + dy * f - oy}" class="bd-rung"/>`;
    }
  }
  for (const [a, b] of r.snakes) {
    const [x1, y1] = boardXY(a), [x2, y2] = boardXY(b);
    const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
    const pts = [...Array(9)].map((_, k) => {
      const f = k / 8, wave = k > 0 && k < 8 ? (k % 2 ? 10 : -10) : 0;
      return `${x1 + dx * f - (dy / len) * wave},${y1 + dy * f + (dx / len) * wave}`;
    });
    art += `<polyline points="${pts.join(" ")}" class="bd-snake"/><circle cx="${x1}" cy="${y1}" r="8" fill="#15803D"/>`
      + `<circle cx="${x1 - 3}" cy="${y1 - 3}" r="1.6" fill="#fff"/><circle cx="${x1 + 3}" cy="${y1 - 3}" r="1.6" fill="#fff"/>`;
  }
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "bd-svg"); svg.setAttribute("viewBox", "0 0 800 480");
  svg.innerHTML = cells + art;
  screen.appendChild(at(svg, 0, 0, 800, 480));
  const [yx, yy] = boardXY(bd.you), [lx, ly] = boardXY(bd.liza);
  screen.appendChild(at(h("img", { class: "bd-token", src: avatar(state.profile.avatar), alt: "You" }), yx - 25, yy - 6, 28, 28));
  screen.appendChild(at(h("span", { class: "bd-token liza", text: "🐰" }), lx - 3, ly - 8, 30, 30));
  screen.appendChild(at(h("div", { class: "bd-score", text: `You: ${bd.you}      Liza: ${bd.liza}` }), 380, 84, 390, 22));
  screen.appendChild(at(h("div", { class: "bd-msg", text: bd.msg }), 380, 106, 390, 22));
  if (bd.dice) screen.appendChild(at(h("div", { class: "bd-dice", text: "⚀⚁⚂⚃⚄⚅"[bd.dice - 1] }), 540, 296, 70, 70));
  if (!ask) return;
  screen.appendChild(at(h("div", { class: "bd-question", text: ask.prompt }), 380, 132, 390, 50));
  if (ask.picture) screen.appendChild(at(h("div", { class: /[\p{L}\p{N}₹+]/u.test(ask.picture) ? "game-picture-text" : "game-picture-row", text: ask.picture, style: { fontSize: "30px" } }), 380, 178, 390, 40));
  const top = ask.picture ? 222 : 190, hh = ask.options.length > 2 ? 44 : 56;
  let answered = false;
  ask.options.forEach((option, i) => {
    const btn = h("button", { class: `choice-btn bd-opt${isPicture(option) ? " pic" : ""}`, text: option, style: { borderColor: colour } });
    btn.addEventListener("click", () => {
      if (answered || !live(game)) return;
      answered = true;
      bd.asked += 1;
      const right = [...screen.querySelectorAll(".bd-opt")].find((b) => b.textContent === ask.answer);
      if (right) right.classList.add("right");
      if (option === ask.answer) {
        point(game, ask, true);
        setTimeout(() => { if (live(game)) boardRoll(game, "you"); }, 700);
      } else {
        point(game, ask, false);
        btn.classList.add("out");
        screen.appendChild(at(h("div", { class: "bd-msg", text: `It's ${ask.answer}. No roll this time!`, style: { color: "#B45309" } }), 380, 370, 390, 22));
        setTimeout(() => { if (live(game)) boardLiza(game); }, 1800);
      }
    });
    screen.appendChild(at(btn, 386 + (i % 2) * 194, top + Math.floor(i / 2) * (hh + 8), 184, hh));
  });
}

function boardAsk(game) {
  const r = game.round, bd = game.bd;
  if (bd.you >= r.size || bd.liza >= r.size || bd.asked >= r.questions.length) return boardEnd(game);
  const q = r.questions[bd.asked];
  bd.dice = 0; bd.msg = "Your turn: answer right to roll!";
  boardDraw(game, q);
  say(q.prompt.replace("___", "blank"), "curious");
}

function boardLiza(game) {
  const bd = game.bd;
  bd.msg = "Liza is answering her question..."; bd.dice = 0;
  boardDraw(game);
  setTimeout(() => {
    if (!live(game)) return;
    if (Math.random() < game.round.liza_right) {
      bd.msg = "Liza got hers right -- she rolls!";
      say(["I got it! My turn to roll.", "Yes! Rolling now.", "Got it right!"][Math.floor(Math.random() * 3)]);
      boardDraw(game);
      setTimeout(() => { if (live(game)) boardRoll(game, "liza"); }, 700);
    } else {
      bd.msg = "Liza got hers wrong -- no roll for her!";
      say(["Oops, I got mine wrong!", "Oh no, wrong answer for me!", "Hmm, I missed that one!"][Math.floor(Math.random() * 3)], "gentle");
      boardDraw(game);
      setTimeout(() => { if (live(game)) boardAsk(game); }, 1300);
    }
  }, 1300);
}

function boardRoll(game, who) {
  const r = game.round, bd = game.bd, value = 1 + Math.floor(Math.random() * 6);
  const name = who === "you" ? "You" : "Liza";
  let i = 0;
  const shake = () => {
    if (!live(game)) return;
    bd.dice = i < 7 ? 1 + Math.floor(Math.random() * 6) : value;
    bd.msg = i < 7 ? `${name} rolled...` : `${name} rolled a ${value}!`;
    boardDraw(game);
    if (i++ < 7) setTimeout(shake, 80); else setTimeout(() => walk(value), 400);
  };
  const walk = (left) => {
    if (!live(game)) return;
    if (left && bd[who] < r.size) { bd[who] += 1; boardDraw(game); return setTimeout(() => walk(left - 1), 220); }
    const jump = (r.ladders.find(([a]) => a === bd[who]) || [])[1], bite = (r.snakes.find(([a]) => a === bd[who]) || [])[1];
    if (jump || bite) {
      bd[who] = jump || bite;
      const mine = who === "you";
      bd.msg = jump ? (mine ? "A ladder! Up you go!" : "Liza found a ladder!") : (mine ? "Oh no, a snake! Down you slide." : "A snake got Liza!");
      say(bd.msg, (jump && mine) || (bite && !mine) ? "excited" : "gentle");
      return setTimeout(() => { if (live(game)) { boardDraw(game); setTimeout(after, 900); } }, 500);
    }
    after();
  };
  const after = () => {
    if (!live(game)) return;
    if (bd[who] >= r.size) boardEnd(game);
    else if (who === "you") boardLiza(game);
    else boardAsk(game);
  };
  shake();
}

function boardEnd(game) {
  const bd = game.bd, size = game.round.size;
  const youWon = Math.max(bd.you, bd.liza) < size ? bd.you >= bd.liza : bd.you >= size;
  game.resultText = `${youWon ? "You won the race!" : "Liza won this time!"}  (${bd.you} – ${bd.liza})`;
  saySoon(youWon ? "You reached the top first! You win!" : "I reached the top first! Rematch?");
  finish(game, game.score, Math.max(1, bd.asked));
}

// ----- Liza Says: watch the pads, then tap them back (kg_games._simon_*) -----
const PADS = [["Red", "#EF4444", "🍎"], ["Blue", "#3B82F6", "🐳"], ["Green", "#22C55E", "🐸"], ["Yellow", "#EAB308", "🌟"]];
const PAD_BOXES = [[214, 92], [406, 92], [214, 236], [406, 236]];

function simon(game) {
  if (game.sLen === undefined) {
    Object.assign(game, { sLen: game.round.start, sRound: 0, outOf: game.round.rounds });
    saySoon("Watch the colours light up, then tap them in the same order!");
    return setTimeout(() => { if (live(game)) simonNext(game); }, 1500);
  }
  simonNext(game);
}

function simonDraw(game, lit = -1, note = "") {
  const { screen } = page(game, "Watch, remember, repeat!", [game.sRound, game.round.rounds]);
  PADS.forEach(([name, colour, pic], i) => {
    const pad = h("button", { class: `simon-pad${i === lit ? " lit" : ""}`, onclick: () => simonTap(game, i) },
      h("span", { text: pic }), h("b", { text: name }));
    pad.style.setProperty("--c", colour);
    screen.appendChild(at(pad, PAD_BOXES[i][0], PAD_BOXES[i][1], 180, 134));
  });
  screen.appendChild(at(h("div", { class: "simon-side", text: `Round ${game.sRound + 1}\nof ${game.round.rounds}` }), 30, 120, 160, 60));
  screen.appendChild(at(h("div", { class: "simon-len", text: `${game.sLen} colours` }), 30, 200, 160, 24));
  screen.appendChild(at(h("div", { class: `simon-note${game.sPhase === "repeat" ? " go" : ""}`, text: note || (game.sPhase === "repeat" ? "Your turn!" : "Watch...") }), 600, 180, 180, 50));
}

function simonNext(game) {
  if (game.sRound >= game.round.rounds) return finish(game, game.score, game.round.rounds);
  game.sPhase = "watch"; game.sTyped = [];
  const seq = game.round.seq.slice(0, game.sLen), flash = game.round.flash_ms, id = game.id;
  const show = (i) => {
    if (!live(game) || game.id !== id || game.sPhase !== "watch") return;
    if (i >= seq.length) { game.sPhase = "repeat"; simonDraw(game); return say("Your turn!"); }
    simonDraw(game, seq[i]);
    setTimeout(() => { if (!live(game)) return; simonDraw(game); setTimeout(() => show(i + 1), Math.max(150, flash / 3)); }, flash);
  };
  simonDraw(game);
  say("Watch!", "curious");
  setTimeout(() => show(0), 900);
}

function simonTap(game, k) {
  if (game.sPhase !== "repeat" || !live(game)) return;
  const seq = game.round.seq.slice(0, game.sLen);
  game.sTyped.push(k);
  const wrong = game.sTyped[game.sTyped.length - 1] !== seq[game.sTyped.length - 1];
  if (wrong) {
    game.sPhase = "done";
    point(game, {}, false);
    const right = seq.map((i) => PADS[i][0]).join(", ");
    simonDraw(game, -1, `Oops! It was ${right}`);
    say(`Oops! It was ${right}.`, "gentle");
  } else if (game.sTyped.length === seq.length) {
    game.sPhase = "done";
    point(game, { points: 1 }, true);
    game.sLen += 1;
    simonDraw(game, -1, "Perfect!");
    cheer(400, 230, 18, 160);
  } else {
    simonDraw(game, k);
    return setTimeout(() => { if (live(game) && game.sPhase === "repeat") simonDraw(game); }, 180);
  }
  game.sRound += 1;
  setTimeout(() => { if (live(game)) simonNext(game); }, wrong ? 2200 : 1400);
}

// ----- Hot or Cold: guess her secret number (kg_games._hc_*) -----
const HEAT = { "Very hot": "#DC2626", Warm: "#F97316", Cool: "#38BDF8", Cold: "#2563EB" };
function hotness(g, secret, high) {      // game_bank.hotness
  const gap = Math.abs(g - secret) / high;
  return [g < secret ? "Higher" : "Lower", gap <= 0.05 ? "Very hot" : gap <= 0.15 ? "Warm" : gap <= 0.35 ? "Cool" : "Cold"];
}

function guessnum(game) {
  if (game.hcIndex === undefined) { game.hcIndex = 0; game.outOf = 3 * game.round.secrets.length; }
  hcNew(game);
}

function hcNew(game) {
  const r = game.round;
  if (game.hcIndex >= r.secrets.length) return finish(game, game.score, game.outOf);
  Object.assign(game, { hcLo: r.low, hcHi: r.high, hcGuesses: [], hcTyped: "", hcNote: "", hcDone: false });
  hcDraw(game);
  say(`I'm thinking of a number from ${r.low} to ${r.high}. Can you guess it?`);
}

function hcDraw(game) {
  const r = game.round, secret = r.secrets[game.hcIndex];
  const { screen } = page(game, `Number ${game.hcIndex + 1} of ${r.secrets.length}  ·  ${game.hcGuesses.length} of ${r.most} guesses`);
  screen.appendChild(at(h("div", { class: "game-prompt", text: `I'm thinking of a number from ${r.low} to ${r.high}`, style: { fontSize: "19px" } }), 50, 84, 700));
  const X = (v) => 70 + (660 * (v - r.low)) / Math.max(1, r.high - r.low);
  screen.appendChild(at(h("div", { class: "hc-line" }), 66, 135, 668, 10));
  if (game.hcLo <= game.hcHi) screen.appendChild(at(h("div", { class: "hc-line open" }), X(game.hcLo) - 4, 135, Math.max(10, X(game.hcHi) - X(game.hcLo) + 8), 10));
  for (const v of [r.low, r.high]) screen.appendChild(at(h("div", { class: "hc-end", text: String(v) }), X(v) - 30, 150, 60, 16));
  for (const g of game.hcGuesses) {
    const colour = g === secret ? "#22C55E" : HEAT[hotness(g, secret, r.high)[1]];
    screen.appendChild(at(h("div", { class: "hc-dot", style: { background: colour } }), X(g) - 7, 133, 14, 14));
    screen.appendChild(at(h("div", { class: "hc-end", text: String(g), style: { color: colour } }), X(g) - 30, 114, 60, 16));
  }
  screen.appendChild(at(h("div", { class: "hc-note", text: game.hcNote }), 0, 172, 800, 30));
  if (r.high <= 20) {
    const n = r.high - r.low + 1, per = n > 10 ? 10 : n;
    for (let v = r.low; v <= r.high; v++) {
      const i = v - r.low, ok = game.hcLo <= v && v <= game.hcHi && !game.hcDone;
      screen.appendChild(at(h("button", { class: `word-tile hc-tile${ok ? "" : " off"}`, text: String(v), onclick: () => ok && hcGuess(game, v) }),
        400 - (per * 66) / 2 + (i % per) * 66, 214 + Math.floor(i / per) * 70, 58, 60));
    }
    return;
  }
  screen.appendChild(at(h("div", { class: "hc-typed", text: game.hcTyped || "?" }), 310, 206, 180, 46));
  ["12345", "67890"].forEach((row, ri) => [...row].forEach((d, i) => screen.appendChild(at(
    h("button", { class: "word-tile hc-tile", text: d, onclick: () => hcKey(game, d) }), 235 + i * 66, 264 + ri * 62, 58, 54))));
  screen.appendChild(at(h("button", { class: "word-tile hc-tile off", text: "⌫", onclick: () => hcKey(game, "<") }), 575, 264, 80, 54));
  screen.appendChild(at(h("button", { class: "word-tile hc-go", text: "Guess", onclick: () => hcKey(game, "go") }), 575, 326, 80, 54));
}

function hcKey(game, key) {
  if (game.hcDone || !live(game)) return;
  if (key === "<") game.hcTyped = game.hcTyped.slice(0, -1);
  else if (key === "go") { if (game.hcTyped) return hcGuess(game, Number(game.hcTyped)); }
  else if (game.hcTyped.length < String(game.round.high).length) game.hcTyped = (game.hcTyped + key).replace(/^0+/, "");
  hcDraw(game);
}

function hcGuess(game, g) {
  const r = game.round;
  if (game.hcDone || !live(game)) return;
  game.hcTyped = "";
  if (!(r.low <= g && g <= r.high)) { game.hcNote = `Pick a number from ${r.low} to ${r.high}!`; return hcDraw(game); }
  const secret = r.secrets[game.hcIndex];
  game.hcGuesses.push(g);
  const tries = game.hcGuesses.length;
  if (g === secret) {
    const points = tries <= r.best ? 3 : tries <= r.best + 2 ? 2 : 1;
    game.hcDone = true;
    game.hcNote = `Yes! It was ${secret}! (${tries} guess${tries > 1 ? "es" : ""})`;
    point(game, { points }, true);
    hcDraw(game);
    cheer(400, 186, 18, 150);
    say(`Yes! It was ${secret}! You found it in ${tries} guess${tries > 1 ? "es" : ""}.`);
  } else {
    const [direction, warmth] = hotness(g, secret, r.high);
    if (g < secret) game.hcLo = Math.max(game.hcLo, g + 1); else game.hcHi = Math.min(game.hcHi, g - 1);
    if (tries >= r.most) {
      game.hcDone = true;
      game.hcNote = `It was ${secret}! Next one...`;
      point(game, { points: 1 }, false);
      hcDraw(game);
      say(`Out of guesses! It was ${secret}.`, "gentle");
    } else {
      game.hcNote = `${direction}!  ${warmth} ${warmth === "Very hot" || warmth === "Warm" ? "🔥" : "❄️"}`;
      hcDraw(game);
      return say(`${direction}! ${warmth}.`);
    }
  }
  game.hcIndex += 1;
  setTimeout(() => { if (live(game)) hcNew(game); }, 2400);
}
