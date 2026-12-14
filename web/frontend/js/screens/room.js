// Liza's Room (ui_shell.show_room): stars buy Liza hats, glasses, things for
// her room and snacks; stickers won in games go on her wall. The rules are the
// device's games.room_* (/api/profiles/{id}/room).

import * as api from "../api.js";
import { at, h, toast } from "../ui.js";
import { frame } from "../shell.js";
import { state } from "../state.js";
import { speaker } from "../voice.js";
import { Mascot } from "../mascot.js";
import { cheer } from "./workbook.js";
import { go } from "../nav.js";

const TABS = [["dress", "Dress", ["hat", "glasses", "neck"]], ["decor", "Room", ["decor"]], ["food", "Feed", ["food"]], ["stickers", "Stickers", []]];
const WALL_AT = [[64, 160], [124, 160], [64, 226], [124, 226], [328, 160], [388, 160], [328, 226], [388, 226]];
const FLOOR_AT = [[62, 362], [390, 362], [110, 384], [342, 384], [36, 388], [416, 388]];
const LIZA = { left: 141, top: 166, width: 172, height: 230 };

// An item's picture: its drawing when it has one (item.art), else its emoji.
const pic = (item, size) => item.art
  ? h("img", { class: "room-art", src: item.art, alt: item.name, style: { width: `${size}px`, height: `${size}px` },
      onerror: (e) => e.target.replaceWith(h("span", { class: "room-emoji", text: item.picture, style: { fontSize: `${size}px` } })) })
  : h("span", { class: "room-emoji", text: item.picture, style: { fontSize: `${size}px` } });

export async function room({ tab = "dress" } = {}) {
  let data;
  try { data = await api.get(`/api/profiles/${state.profile.id}/room`); } catch (err) { return toast(err.message); }
  draw(data, tab);
}

function draw(data, tab) {
  const screen = frame("me", "Liza's Room");
  const items = Object.fromEntries(data.items.map((i) => [i.key, i]));
  const r = data.room;
  const scene = at(h("div", { class: "room-scene" }), 22, 76, 410, 326);
  screen.appendChild(scene);
  const put = (el, x, y, w, hgt) => screen.appendChild(at(el, x, y, w, hgt));
  put(h("button", { class: "clay-back room-back", text: "‹ Back", onclick: () => go("me") }), 32, 86, 86, 36);
  WALL_AT.forEach(([cx, cy], i) => {
    const s = r.wall[i];
    put(h("button", { class: `room-spot${s ? " on" : ""}`, text: s || "",
      onclick: () => (s ? act({ action: "unstick", spot: i }, "stickers") : draw({ ...data, line: "Pick a sticker for the wall!" }, "stickers")) }),
    cx - 27, cy - 27, 54, 54);
  });
  (r.wear.decor || []).slice(0, FLOOR_AT.length).forEach((key, i) => {
    const [cx, cy] = FLOOR_AT[i];
    put(h("div", { class: "room-thing" }, pic(items[key], 44)), cx - 22, cy - 22, 44, 44);
  });
  const liza = new Mascot(screen, LIZA);
  speaker.onStart = () => liza.set("speaking");
  speaker.onIdle = () => liza.set("idle");
  // games.ROOM_FIT: which edge of the drawing sits at (x, y) on her frame, and how wide it is.
  const k = LIZA.height / 250;
  for (const kind of ["neck", "glasses", "hat"]) {
    const item = items[r.wear[kind]];
    if (!item || !item.fit) continue;
    const [edge, fx, fy, fw] = item.fit;
    const img = h("img", { class: `room-worn ${edge}`, src: item.art, alt: item.name, style: { width: `${fw * k}px` } });
    put(h("div", { class: "room-anchor" }, img), LIZA.left + fx * k - (fw * k) / 2, LIZA.top + fy * k, fw * k, 0);
  }
  put(h("div", { class: "room-hearts", text: "♥".repeat(data.fed) + "♡".repeat(data.full - data.fed) }), 127, 82, 200, 30);
  if (data.line) put(h("div", { class: "room-bubble", text: data.line }), 130, 340, 194, 50);

  put(h("div", { class: "room-shop" }), 442, 76, 336, 326);
  put(h("div", { class: "room-coins", text: `⭐ ${data.coins} to spend` }), 442, 84, 336, 28);
  put(h("div", { class: "room-credit", text: data.credit }), 442, 384, 336, 14);
  TABS.forEach(([key, label], i) => put(h("button", { class: `room-tab${key === tab ? " on" : ""}`, text: label,
    onclick: () => draw({ ...data, line: null }, key) }), 452 + i * 80, 118, 74, 32));
  let cells;
  if (tab === "stickers") {
    // shortcut: the newest 11 stickers only; a page of them when someone has more.
    cells = data.stickers.slice(0, 11).map((s) => [h("span", { class: "room-emoji", text: s, style: { fontSize: "32px" } }), null,
      () => act({ action: "stick", sticker: s }, "stickers")]);
    cells.push([h("span", { class: "room-emoji", text: "📖", style: { fontSize: "32px" } }), "Book", () => go("stickers")]);
    if (!data.stickers.length) put(h("div", { class: "room-empty", text: "Win stickers by playing games!" }), 442, 360, 336, 24);
  } else {
    const kinds = TABS.find(([key]) => key === tab)[2];
    cells = data.items.filter((i) => kinds.includes(i.kind)).map((i) => {
      const owned = r.owned.includes(i.key);
      const on = r.wear[i.kind] === i.key || (r.wear.decor || []).includes(i.key);
      return [pic(i, 40), owned ? (on ? "On" : "Off") : `⭐ ${i.price}`, () => act({ action: "tap", key: i.key }, tab)];
    });
  }
  cells.slice(0, 12).forEach(([face, note, fn], i) => {
    const x = 452 + (i % 4) * 80, y = 154 + Math.floor(i / 4) * 78;
    put(h("button", { class: "room-cell", onclick: fn }, face, note ? h("small", { class: note === "On" ? "on" : "", text: note }) : null), x, y, 74, 74);
  });
}

async function act(body, tab) {
  let data;
  try { data = await api.send("POST", `/api/profiles/${state.profile.id}/room`, body); } catch (err) { return toast(err.message); }
  draw(data, tab);
  if (data.line) speaker.say(data.line, undefined, data.ok ? "excited" : "gentle");
  if (data.ok && body.action === "tap") cheer(227, 250, 14, 120);
}
