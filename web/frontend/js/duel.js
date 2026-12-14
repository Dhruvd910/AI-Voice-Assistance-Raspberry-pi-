// The animated scene above the question in Tug of War, Rocket Race and Boat
// Race: duel_scene.py draws the same on the device, with the same numbers --
// change both together.
//
// state: { pos, you, liza, win, pull: null | ["you" | "liza", 0..1] }

export const W = 752, H = 150;
export const LANES = [42, 112];          // race: the child's lane, then Liza's
const START = 170, FINISH = 650;
const YOU = "#2563EB", LIZA = "#7C3AED";

// A small seeded random, so the stars and palms sit in the same places every time.
function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

// Liza's idle frames: the same sheet the Mascot plays.
let liza = null;
const lizaReady = fetch("assets/mascot/sheets.json").then((r) => r.json()).then((info) => new Promise((resolve) => {
  const image = new Image();
  image.onload = () => { liza = { image, ...info.idle }; resolve(); };
  image.onerror = resolve;
  image.src = "assets/mascot/idle.webp";
})).catch(() => {});

function lizaFrame(t) {
  if (!liza) return null;
  const i = Math.floor(t / 0.06) % liza.frames;        // her clip's own speed: a frame every 60 ms (ui.py FRAME_MS)
  return { sx: (i % liza.cols) * liza.w, sy: Math.floor(i / liza.cols) * liza.h, k: liza.w / 187 };
}

function ell(c, cx, cy, rx, ry, fill) { c.beginPath(); c.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); c.fillStyle = fill; c.fill(); }
function rect(c, x0, y0, x1, y1, fill, r = 0) { c.beginPath(); c.roundRect(x0, y0, x1 - x0, y1 - y0, r); c.fillStyle = fill; c.fill(); }
function poly(c, points, fill) { c.beginPath(); points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.closePath(); c.fillStyle = fill; c.fill(); }
function line(c, points, stroke, width) {
  c.beginPath(); points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
  c.strokeStyle = stroke; c.lineWidth = width; c.lineCap = "round"; c.lineJoin = "round"; c.stroke();
}
function gradient(c, y0, y1, top, bottom) { const g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, top); g.addColorStop(1, bottom); return g; }
const rgba = (hex, a) => `rgba(${parseInt(hex.slice(1, 3), 16)},${parseInt(hex.slice(3, 5), 16)},${parseInt(hex.slice(5, 7), 16)},${a / 255})`;

// ------------------------------------------------------------ backgrounds
const backgrounds = {};
function background(theme) {
  if (backgrounds[theme]) return backgrounds[theme];
  const canvas = document.createElement("canvas");
  canvas.width = W * 2; canvas.height = H * 2;
  const c = canvas.getContext("2d");
  c.scale(2, 2);
  const random = rng(7);
  if (theme === "rocket") {
    c.fillStyle = gradient(c, 0, H, "#0B1026", "#312E81"); c.fillRect(0, 0, W, H);
    ell(c, -30, 205, 130, 130, "#2563EB");
    [[-40, 110, 40, 18], [40, 130, 34, 14], [0, 150, 50, 12]].forEach(([x, y, rx, ry]) => ell(c, x, y, rx, ry, "#22C55E"));
    c.beginPath(); c.arc(-30, 205, 136, 0, Math.PI * 2); c.strokeStyle = rgba("#93C5FD", 120); c.lineWidth = 3; c.stroke();
    ell(c, 712, 75, 40, 40, rgba("#94A3B8", 70));
    ell(c, 712, 75, 34, 34, "#E5E7EB");
    [[700, 64, 7], [722, 86, 9], [716, 60, 4], [698, 92, 5]].forEach(([x, y, r]) => ell(c, x, y, r, r, "#CBD5E1"));
    for (let y = 8; y < H; y += 14) line(c, [[678, y], [678, y + 6]], rgba("#FDE68A", 180), 2);
  } else if (theme === "boat") {
    c.fillStyle = gradient(c, 0, 44, "#7DD3FC", "#E0F2FE"); c.fillRect(0, 0, W, 44);
    c.fillStyle = gradient(c, 44, H, "#38BDF8", "#0369A1"); c.fillRect(0, 44, W, H - 44);
    rect(c, 0, 30, W, 46, "#15803D");
    for (let x0 = 10; x0 < W; x0 += 46) {
      const x = x0 + Math.round(random() * 16 - 8), top = 6 + Math.round(random() * 8);
      line(c, [[x, 40], [x + 4, top]], "#78350F", 2.5);
      [-150, -110, -60, -20, 20].forEach((a) => {
        const r = (a * Math.PI) / 180;
        line(c, [[x + 4, top], [x + 4 + 15 * Math.cos(r), top + 9 + 8 * Math.sin(r) + 6]], "#166534", 3);
      });
    }
    rect(c, 0, 44, W, 48, rgba("#A7F3D0", 160));
    rect(c, 676, 0, 682, H, "#B91C1C");
    for (let i = 0; i < 8; i++) for (let j = 0; j < 2; j++) rect(c, 682 + j * 8, 4 + i * 8, 690 + j * 8, 12 + i * 8, (i + j) % 2 ? "#111827" : "#FFFFFF");
    line(c, [[0, 79], [W, 79]], rgba("#FFFFFF", 90), 2);
  } else {
    c.fillStyle = gradient(c, 0, 100, "#7DD3FC", "#E0F2FE"); c.fillRect(0, 0, W, 100);
    ell(c, 690, 30, 26, 26, rgba("#FEF08A", 140));
    ell(c, 690, 30, 17, 17, "#FDE047");
    ell(c, 140, 128, 260, 60, "#A7F3D0");
    ell(c, 600, 132, 300, 58, "#86EFAC");
    for (let i = 0, y = 100; y < H; y += 10, i++) rect(c, 0, y, W, y + 10, i % 2 ? "#4ADE80" : "#22C55E");
    ell(c, 376, 132, 64, 12, "#A16207");
    ell(c, 376, 133, 48, 8, "#854D0E");
    ell(c, 356, 131, 10, 3, rgba("#CA8A04", 200));
    const sag = (x) => 6 + 14 * Math.sin((Math.PI * x) / W);
    const pts = []; for (let x = 0; x <= W; x += 8) pts.push([x, sag(x)]);
    line(c, pts, "#64748B", 1.2);
    const colours = ["#EF4444", "#F59E0B", "#22C55E", "#3B82F6", "#A855F7", "#EC4899"];
    for (let i = 0, x = 10; x < W; x += 30, i++) poly(c, [[x - 8, sag(x)], [x + 8, sag(x)], [x, sag(x) + 14]], colours[i % colours.length]);
  }
  return (backgrounds[theme] = canvas);
}

function stars(c, t) {
  [[50, 12, 1.0, 150], [24, 40, 1.6, 230]].forEach(([n, speed, r, alpha], layer) => {
    const random = rng(layer + 3);
    for (let i = 0; i < n; i++) {
      const x = (((random() * W - t * speed) % W) + W) % W, y = random() * H;
      ell(c, x, y, r, r, `rgba(255,255,255,${(alpha / 255) * (0.6 + 0.4 * Math.sin(t * 3 + x))})`);
    }
  });
}

function waves(c, t) {
  const random = rng(5);
  for (let i = 0; i < 26; i++) {
    const x = (((random() * W - t * 30) % W) + W) % W, y = 52 + random() * (H - 58);
    line(c, [[x - 8, y], [x - 4, y - 2], [x, y], [x + 4, y - 2], [x + 8, y]], rgba("#BAE6FD", 170), 1.4);
  }
}

// A face picture in a white-ringed circle, d across, centred on (cx, cy).
function roundFace(c, image, cx, cy, d, crop) {
  if (!image) return;
  ell(c, cx, cy, d / 2 + 1.5, d / 2 + 1.5, "#FFFFFF");
  c.save(); c.beginPath(); c.arc(cx, cy, d / 2, 0, Math.PI * 2); c.clip();
  if (crop) c.drawImage(image, ...crop, cx - d / 2, cy - d / 2, d, d);
  else c.drawImage(image, cx - d / 2, cy - d / 2, d, d);
  c.restore();
}

// Turn point (x, y) about the feet (fx, fy) the way PIL's rotate does (degrees, counter-clockwise).
function turn(x, y, fx, fy, degrees) {
  const r = (degrees * Math.PI) / 180, hx = x - fx, hy = y - fy;
  return [fx + hx * Math.cos(r) + hy * Math.sin(r), fy - hx * Math.sin(r) + hy * Math.cos(r)];
}

// ------------------------------------------------------------ the players
function child(c, face, feet, lean) {
  // Drawn in the sprite's own units (feet at 45,126), leaning back by `lean` degrees.
  c.save();
  c.translate(feet[0], feet[1]); c.rotate((-lean * Math.PI) / 180); c.translate(-45, -126);
  line(c, [[45, 92], [36, 124]], "#1E3A8A", 8);
  line(c, [[45, 92], [56, 124]], "#1E3A8A", 8);
  ell(c, 34, 125, 8, 4, "#111827"); ell(c, 58, 125, 8, 4, "#111827");
  rect(c, 31, 56, 59, 96, YOU, 9);
  rect(c, 31, 72, 59, 78, "#93C5FD");
  line(c, [[52, 64], [80, 70]], "#F5C08A", 6);
  line(c, [[40, 66], [80, 74]], "#E8A96B", 6);
  ell(c, 81, 72, 4.5, 4.5, "#F5C08A");
  roundFace(c, face, 45, 35, 44);
  c.restore();
  const [hx, hy] = turn(81, 72, 45, 126, lean);
  return [feet[0] + hx - 45, feet[1] + hy - 126];
}

function lizaStanding(c, frame, feet, lean) {
  const k = 120 / 250, w = 187 * k;          // her frame, 120 tall
  c.save();
  c.translate(feet[0], feet[1]); c.rotate((lean * Math.PI) / 180); c.translate(-93 * k, -118);
  c.drawImage(liza.image, frame.sx, frame.sy, liza.w, liza.h, 0, 0, w, 120);
  c.restore();
  const [hx, hy] = turn(38 * k, 195 * k, 93 * k, 118, -lean);
  return [feet[0] + hx - 93 * k, feet[1] + hy - 118];
}

function rocket(c, x, y, colour, flame) {
  poly(c, [[x - 34, y - 10], [x - 46, y - 24], [x - 22, y - 10]], colour);
  poly(c, [[x - 34, y + 10], [x - 46, y + 24], [x - 22, y + 10]], colour);
  poly(c, [[x - 36, y - 6], [x - 36 - flame, y], [x - 36, y + 6]], "#F97316");
  poly(c, [[x - 36, y - 3], [x - 36 - flame * 0.6, y], [x - 36, y + 3]], "#FDE047");
  rect(c, x - 38, y - 13, x + 22, y + 13, "#F8FAFC", 12);
  poly(c, [[x + 18, y - 13], [x + 42, y], [x + 18, y + 13]], colour);
  rect(c, x - 38, y - 4, x - 30, y + 4, colour, 2);
}

function boat(c, x, y, colour, t, speed) {
  poly(c, [[x - 52, y + 2], [x - 60, y - 22], [x - 54, y - 24], [x - 44, y - 4], [x + 50, y - 2], [x + 46, y + 6], [x - 40, y + 8]], "#78350F");
  line(c, [[x - 40, y - 1], [x + 46, y - 1]], "#FCD34D", 1.5);
  ell(c, x - 57, y - 24, 3, 3, colour);
  for (let i = 0; i < 4; i++) {
    const ox = x - 20 + i * 16, a = Math.sin(t * (6 + 6 * speed) + i * 0.6);
    line(c, [[ox, y - 4], [ox - 8 + 10 * a, y + 12]], "#FDE68A", 2);
    ell(c, ox, y - 8, 3.5, 3.5, colour);
  }
  for (let i = 0; i < 3; i++) line(c, [[x - 50 - i * 12, y + 6 + i * 2], [x - 62 - i * 12, y + 10 + i * 3]], rgba("#E0F2FE", 200 - i * 50), 2);
}

// ------------------------------------------------------------ one frame
export function draw(c, theme, state, t, face) {
  theme = ["tug", "rocket", "boat"].includes(theme) ? theme : "tug";
  c.drawImage(background(theme), 0, 0, W, H);
  const pull = state.pull;
  const frame = lizaFrame(t);
  if (theme === "tug") return tug(c, state, t, pull, face, frame);
  if (theme === "rocket") stars(c, t); else waves(c, t);
  const win = Math.max(1, state.win || 6);
  [["you", LANES[0], YOU], ["liza", LANES[1], LIZA]].forEach(([who, y0, colour]) => {
    const x = START + Math.min(1, (state[who] || 0) / win) * (FINISH - START);
    const boost = pull && pull[0] === who ? Math.sin(Math.PI * pull[1]) : 0;
    const y = y0 + 2.5 * Math.sin(t * 3 + (who === "you" ? 0 : 1.7));
    let fx, fy, d;
    if (theme === "rocket") { rocket(c, x, y, colour, 14 + 5 * Math.sin(t * 37 + y) + 30 * boost); [fx, fy, d] = [x - 8, y, 22]; }
    else { boat(c, x, y + 8, colour, t, boost); [fx, fy, d] = [x - 60, y - 22, 26]; }
    if (boost) for (let i = 0; i < 5; i++) { const r = 3 + 6 * boost; ell(c, x - 60 - i * 14 * boost, y + (i - 2) * 5, r, r, `rgba(255,255,255,${(120 * boost) / 255})`); }
    if (who === "you") roundFace(c, face, fx, fy, d);
    else if (frame) { const k = frame.k; roundFace(c, liza.image, fx, fy, d, [frame.sx + 46 * k, frame.sy + 36 * k, 94 * k, 94 * k]); }
  });
}

function tug(c, state, t, pull, face, frame) {
  const win = Math.max(1, state.win || 5), step = Math.min(40, 200 / win);
  [[376 - win * step, YOU, -1], [376 + win * step, LIZA, 1]].forEach(([x, colour, side]) => {
    rect(c, x - 2, 70, x + 2, 140, "#475569");
    poly(c, [[x + 2, 70], [x + 26 * side + 2, 78], [x + 2, 86]], colour);
    rect(c, x - 10, 136, x + 10, 140, "rgba(255,255,255,.8)");
  });
  const dx = -(state.pos || 0) * step, heave = Math.sin(t * 5);
  const winner = pull ? pull[0] : null, burst = pull ? Math.sin(Math.PI * pull[1]) : 0;
  const leanYou = 14 + 3 * heave + (winner === "you" ? 12 * burst : winner ? -6 * burst : 0);
  const leanLiza = 12 - 3 * heave + (winner === "liza" ? 12 * burst : winner ? -6 * burst : 0);
  const feetYou = [246 + dx + 1.5 * heave, 136], feetLiza = [506 + dx - 1.5 * heave, 138];
  // The players are drawn after the rope, but their hands are needed first: draw them to a scratch spot.
  c.save(); c.globalAlpha = 0;
  const ropeL = child(c, null, feetYou, leanYou);
  const ropeR = frame ? lizaStanding(c, frame, feetLiza, leanLiza) : [496 + dx, 100];
  c.restore();
  const n = 40, pts = [];
  for (let i = 0; i <= n; i++) pts.push([ropeL[0] + ((ropeR[0] - ropeL[0]) * i) / n, ropeL[1] + ((ropeR[1] - ropeL[1]) * i) / n + 0.8 * Math.sin(t * 30 + i)]);
  line(c, pts, "#B45309", 6);
  for (let i = 0; i < n; i += 2) { const [x, y] = pts[i]; line(c, [[x - 2, y - 2.5], [x + 2, y + 2.5]], "#78350F", 1.4); }
  const kx = 376 + dx, ky = ropeL[1] + ((ropeR[1] - ropeL[1]) * (kx - ropeL[0])) / Math.max(1, ropeR[0] - ropeL[0]);
  const sway = 3 * Math.sin(t * 4);
  poly(c, [[kx, ky], [kx - 9, ky - 7], [kx - 9, ky + 7]], "#E11D48");
  poly(c, [[kx, ky], [kx + 9, ky - 7], [kx + 9, ky + 7]], "#E11D48");
  line(c, [[kx, ky], [kx - 4 + sway, ky + 20]], "#E11D48", 3);
  line(c, [[kx, ky], [kx + 4 + sway, ky + 20]], "#BE123C", 3);
  ell(c, kx, ky, 3.5, 3.5, "#9F1239");
  if (winner) {
    const fx = winner === "liza" ? feetYou[0] : 506 + dx, side = winner === "liza" ? 1 : -1;
    for (let i = 0; i < 4; i++) {
      const r = 4 + 9 * pull[1] + i * 2;
      ell(c, fx + (i - 1.5) * 9 * side, 136 - i * 2, r, r * 0.7, `rgba(214,211,209,${(200 * (1 - pull[1])) / 255})`);
    }
  }
  child(c, face, feetYou, leanYou);
  if (frame) lizaStanding(c, frame, feetLiza, leanLiza);
}

// A live scene: a canvas that redraws itself while it is on the page.
// Returns { el, set(state) }.
export function scene(theme, faceUrl, state) {
  const canvas = document.createElement("canvas");
  canvas.className = "duel-scene";
  canvas.width = W * 2; canvas.height = H * 2;
  const c = canvas.getContext("2d");
  c.scale(2, 2);
  let face = null, current = state;
  const image = new Image();
  image.onload = () => (face = image);
  image.src = faceUrl;
  const t0 = performance.now();
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const loop = (now) => {
    if (!canvas.isConnected && now - t0 > 1000) return;
    draw(c, theme, current, reduce ? 0 : (now - t0) / 1000, face);
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);        // Liza joins in once her sheet has loaded (lizaReady)
  return { el: canvas, set: (next) => (current = next) };
}
