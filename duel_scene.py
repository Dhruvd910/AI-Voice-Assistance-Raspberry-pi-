"""The animated scene above the question in the race-Liza games: Tug of War,
Rocket Race and Boat Race (game_bank: engine "tug", round["theme"]).

Drawn frame by frame with PIL on the device (kg_games._tug_*), about ten a
second. web/frontend/js/duel.js draws the same scene with the same numbers on
a canvas -- change both together.

state: {"pos": rope position, + towards the child (tug),
        "you", "liza": points so far, fractional while one is moving (race),
        "win": points (race) or rope steps (tug) that end it,
        "pull": None or ("you" | "liza", 0..1) while a point is being won}
"""
import math
import random

from PIL import Image, ImageDraw

W, H = 752, 150
S = 2                       # drawn at twice the size, then halved: smooth edges
THEMES = ("tug", "rocket", "boat")
YOU, LIZA = "#2563EB", "#7C3AED"
LANES = (42, 112)           # race: the child's lane, then Liza's (y of each)
START, FINISH = 170, 650    # race: where the noses start and finish

_cache = {}


def _c(hex_colour, alpha=255):
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def _mix(a, b, t):
    a, b = _c(a), _c(b)
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,)


class _Pen:
    """ImageDraw in 1x units."""
    def __init__(self, image):
        self.d = ImageDraw.Draw(image, "RGBA")

    def ell(self, cx, cy, rx, ry, fill, outline=None, width=0):
        self.d.ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=fill,
                       outline=outline, width=int(width * S))

    def rect(self, x0, y0, x1, y1, fill, r=0):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=r * S, fill=fill)

    def poly(self, points, fill):
        self.d.polygon([(x * S, y * S) for x, y in points], fill=fill)

    def line(self, points, fill, width):
        self.d.line([(x * S, y * S) for x, y in points], fill=fill, width=max(1, int(width * S)), joint="curve")


def _gradient(w, h, top, bottom):
    strip = Image.new("RGBA", (1, h))
    for y in range(h):
        strip.putpixel((0, y), _mix(top, bottom, y / max(1, h - 1)))
    return strip.resize((w, h))


def _round_face(face, d):
    """A face picture cut to a circle d (2x pixels) across, with a white ring."""
    face = face.convert("RGBA").resize((d, d), Image.LANCZOS)
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, d - 1, d - 1], fill=255)
    out = Image.new("RGBA", (d + 6, d + 6), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse([0, 0, d + 5, d + 5], fill=(255, 255, 255, 255))
    out.paste(face, (3, 3), mask)
    return out


def liza_face(frame):
    """Liza's head from one of her frames (187x250: the face sits round 93,85)."""
    k = frame.width / 187
    return frame.crop((int(46 * k), int(36 * k), int(140 * k), int(130 * k)))


# ------------------------------------------------------------ backgrounds
def _background(theme):
    """The parts that never move, once per theme (2x pixels)."""
    if theme in _cache:
        return _cache[theme]
    rng = random.Random(7)
    if theme == "rocket":
        im = _gradient(W * S, H * S, "#0B1026", "#312E81")
        p = _Pen(im)
        p.ell(-30, 205, 130, 130, _c("#2563EB"))                     # Earth, behind the start
        for cx, cy, rx, ry in ((-40, 110, 40, 18), (40, 130, 34, 14), (0, 150, 50, 12)):
            p.ell(cx, cy, rx, ry, _c("#22C55E"))
        p.ell(-30, 205, 136, 136, None, outline=_c("#93C5FD", 120), width=3)
        p.ell(712, 75, 40, 40, _c("#94A3B8", 70))                     # the Moon, at the finish
        p.ell(712, 75, 34, 34, _c("#E5E7EB"))
        for cx, cy, r in ((700, 64, 7), (722, 86, 9), (716, 60, 4), (698, 92, 5)):
            p.ell(cx, cy, r, r, _c("#CBD5E1"))
        for x in range(8, H, 14):
            p.line([(678, x), (678, x + 6)], _c("#FDE68A", 180), 2)
    elif theme == "boat":
        im = Image.new("RGBA", (W * S, H * S))
        im.paste(_gradient(W * S, 44 * S, "#7DD3FC", "#E0F2FE"), (0, 0))
        im.paste(_gradient(W * S, (H - 44) * S, "#38BDF8", "#0369A1"), (0, 44 * S))
        p = _Pen(im)
        p.rect(0, 30, W, 46, _c("#15803D"))                           # the far bank
        for x in range(10, W, 46):                                     # coconut palms
            x += rng.randint(-8, 8)
            top = 6 + rng.randint(0, 8)
            p.line([(x, 40), (x + 4, top)], _c("#78350F"), 2.5)
            for a in (-150, -110, -60, -20, 20):
                r = math.radians(a)
                p.line([(x + 4, top), (x + 4 + 15 * math.cos(r), top + 9 + 8 * math.sin(r) + 6)], _c("#166534"), 3)
        p.rect(0, 44, W, 48, _c("#A7F3D0", 160))
        for y in (8, 142):                                             # the finish posts
            p.rect(676, y - 2, 682, y + 40 if y < 50 else y + 2, _c("#B91C1C"))
        p.rect(676, 0, 682, H, _c("#B91C1C"))
        for i in range(8):                                             # chequered banner
            for j in range(2):
                p.rect(682 + j * 8, 4 + i * 8, 690 + j * 8, 12 + i * 8, _c("#111827" if (i + j) % 2 else "#FFFFFF"))
        p.line([(0, 79), (W, 79)], _c("#FFFFFF", 90), 2)               # the two lanes
    else:   # tug
        im = Image.new("RGBA", (W * S, H * S))
        im.paste(_gradient(W * S, 100 * S, "#7DD3FC", "#E0F2FE"), (0, 0))
        p = _Pen(im)
        p.ell(690, 30, 26, 26, _c("#FEF08A", 140))
        p.ell(690, 30, 17, 17, _c("#FDE047"))
        p.ell(140, 128, 260, 60, _c("#A7F3D0"))                         # hills
        p.ell(600, 132, 300, 58, _c("#86EFAC"))
        for i, y in enumerate(range(100, H, 10)):                       # the mown field
            p.rect(0, y, W, y + 10, _c("#4ADE80" if i % 2 else "#22C55E"))
        p.ell(376, 132, 64, 12, _c("#A16207"))                          # the mud in the middle
        p.ell(376, 133, 48, 8, _c("#854D0E"))
        p.ell(356, 131, 10, 3, _c("#CA8A04", 200))
        sag = [(x, 6 + 14 * math.sin(math.pi * x / W)) for x in range(0, W + 1, 8)]
        p.line(sag, _c("#64748B"), 1.2)                                 # bunting
        colours = ["#EF4444", "#F59E0B", "#22C55E", "#3B82F6", "#A855F7", "#EC4899"]
        for i, x in enumerate(range(10, W, 30)):
            y = 6 + 14 * math.sin(math.pi * x / W)
            p.poly([(x - 8, y), (x + 8, y), (x, y + 14)], _c(colours[i % len(colours)]))
    _cache[theme] = im
    return im


def _stars(p, t):
    for layer, (n, speed, r, alpha) in enumerate(((50, 12, 1.0, 150), (24, 40, 1.6, 230))):
        rng = random.Random(layer + 3)
        for _ in range(n):
            x = (rng.uniform(0, W) - t * speed) % W
            y = rng.uniform(0, H)
            twinkle = 0.6 + 0.4 * math.sin(t * 3 + x)
            p.ell(x, y, r, r, (255, 255, 255, int(alpha * twinkle)))


def _waves(p, t):
    rng = random.Random(5)
    for _ in range(26):
        x = (rng.uniform(0, W) - t * 30) % W
        y = rng.uniform(52, H - 6)
        p.line([(x - 8, y), (x - 4, y - 2), (x, y), (x + 4, y - 2), (x + 8, y)], _c("#BAE6FD", 170), 1.4)


# ------------------------------------------------------------ the players
def _child(face, lean, arm_out=1.0):
    """The child, standing on (0, 0) and leaning back by `lean` degrees, their
    hands out in front. Returns (sprite, feet point in it, hands point in it)."""
    key = ("child", id(face), round(lean, 1))
    if key in _cache:
        return _cache[key]
    w, h = 90, 130
    im = Image.new("RGBA", (w * S, h * S))
    p = _Pen(im)
    fx, fy = 45, 126
    p.line([(45, 92), (36, 124)], _c("#1E3A8A"), 8)                    # legs
    p.line([(45, 92), (56, 124)], _c("#1E3A8A"), 8)
    p.ell(34, 125, 8, 4, _c("#111827"))
    p.ell(58, 125, 8, 4, _c("#111827"))
    p.rect(31, 56, 59, 96, _c(YOU), r=9)                                # shirt
    p.rect(31, 72, 59, 78, _c("#93C5FD"))
    p.line([(52, 64), (80, 70)], _c("#F5C08A"), 6)                      # arms
    p.line([(40, 66), (80, 74)], _c("#E8A96B"), 6)
    p.ell(81, 72, 4.5, 4.5, _c("#F5C08A"))
    if face is not None:
        f = _round_face(face, 44 * S)
        im.alpha_composite(f, (int((45 - 25) * S), int(10 * S)))
    im = im.rotate(lean, resample=Image.BICUBIC, center=(fx * S, fy * S))
    r = math.radians(lean)
    hx, hy = 81 - fx, 72 - fy
    hands = (fx + hx * math.cos(r) + hy * math.sin(r), fy - hx * math.sin(r) + hy * math.cos(r))
    out = _cache[key] = (im, (fx, fy), hands)
    if len(_cache) > 400:
        _cache.clear()
    return out


def _liza(frame, lean):
    """Liza from one of her frames, 120 tall, leaning back (to the right)."""
    key = ("liza", id(frame), round(lean, 1))
    if key in _cache:
        return _cache[key]
    k = 120 / frame.height
    w = round(frame.width * k)
    im = frame.resize((w * S, 120 * S), Image.LANCZOS)
    fx, fy = 93 * k, 118
    im = im.rotate(-lean, resample=Image.BICUBIC, center=(fx * S, fy * S), expand=False)
    r = math.radians(-lean)
    hx, hy = 38 * k - fx, 195 * k - fy
    hands = (fx + hx * math.cos(r) + hy * math.sin(r), fy - hx * math.sin(r) + hy * math.cos(r))
    out = _cache[key] = (im, (fx, fy), hands)
    return out


def _rocket(p, x, y, colour, flame):
    p.poly([(x - 34, y - 10), (x - 46, y - 24), (x - 22, y - 10)], _c(colour))     # fins
    p.poly([(x - 34, y + 10), (x - 46, y + 24), (x - 22, y + 10)], _c(colour))
    p.poly([(x - 36, y - 6), (x - 36 - flame, y), (x - 36, y + 6)], _c("#F97316"))
    p.poly([(x - 36, y - 3), (x - 36 - flame * 0.6, y), (x - 36, y + 3)], _c("#FDE047"))
    p.rect(x - 38, y - 13, x + 22, y + 13, _c("#F8FAFC"), r=12)
    p.poly([(x + 18, y - 13), (x + 42, y), (x + 18, y + 13)], _c(colour))
    p.rect(x - 38, y - 4, x - 30, y + 4, _c(colour), r=2)


def _boat(p, x, y, colour, t, speed):
    p.poly([(x - 52, y + 2), (x - 60, y - 22), (x - 54, y - 24), (x - 44, y - 4), (x + 50, y - 2),
            (x + 46, y + 6), (x - 40, y + 8)], _c("#78350F"))           # the snake boat, its high stern
    p.line([(x - 40, y - 1), (x + 46, y - 1)], _c("#FCD34D"), 1.5)
    p.ell(x - 57, y - 24, 3, 3, _c(colour))
    for i in range(4):                                                  # rowers' oars
        ox = x - 20 + i * 16
        a = math.sin(t * (6 + 6 * speed) + i * 0.6)
        p.line([(ox, y - 4), (ox - 8 + 10 * a, y + 12)], _c("#FDE68A"), 2)
        p.ell(ox, y - 8, 3.5, 3.5, _c(colour))
    for i in range(3):                                                  # the wake
        p.line([(x - 50 - i * 12, y + 6 + i * 2), (x - 62 - i * 12, y + 10 + i * 3)], _c("#E0F2FE", 200 - i * 50), 2)


# ------------------------------------------------------------ one frame
def frame(theme, state, t, you_face=None, liza_frame=None):
    """One RGBA frame, W x H."""
    theme = theme if theme in THEMES else "tug"
    im = _background(theme).copy()
    p = _Pen(im)
    pull = state.get("pull")
    if theme == "tug":
        _tug(im, p, state, t, pull, you_face, liza_frame)
    else:
        if theme == "rocket":
            _stars(p, t)
        else:
            _waves(p, t)
        win = max(1, state.get("win", 6))
        x0, x1 = START, FINISH
        for who, y, colour, face in (("you", LANES[0], YOU, you_face),
                                     ("liza", LANES[1], LIZA, liza_face(liza_frame) if liza_frame else None)):
            share = min(1.0, state.get(who, 0) / win)
            x = x0 + share * (x1 - x0)
            boost = math.sin(math.pi * pull[1]) if pull and pull[0] == who else 0.0
            y += 2.5 * math.sin(t * 3 + (0 if who == "you" else 1.7))
            if theme == "rocket":
                _rocket(p, x, y, colour, 14 + 5 * math.sin(t * 37 + y) + 30 * boost)
                fx, fy, d = x - 8, y, 22
            else:
                _boat(p, x, y + 8, colour, t, boost)
                fx, fy, d = x - 60, y - 22, 26
            if boost:
                for i in range(5):
                    r = 3 + 6 * boost
                    p.ell(x - 60 - i * 14 * boost, y + (i - 2) * 5, r, r, (255, 255, 255, int(120 * boost)))
            if face is not None:
                f = _round_face(face, d * S)
                im.alpha_composite(f, (int((fx - d / 2) * S) - 3, int((fy - d / 2) * S) - 3))
    return im.reduce(S)


def _tug(im, p, state, t, pull, you_face, liza_frame):
    win = max(1, state.get("win", 5))
    step = min(40, 200 / win)
    for x, colour in ((376 - win * step, YOU), (376 + win * step, LIZA)):          # the two lines to pull past
        p.rect(x - 2, 70, x + 2, 140, _c("#475569"))
        p.poly([(x + 2, 70), (x + 26 * (1 if colour == LIZA else -1) + 2, 78), (x + 2, 86)], _c(colour))
        p.rect(x - 10, 136, x + 10, 140, _c("#FFFFFF", 200))
    dx = -state.get("pos", 0) * step
    heave = math.sin(t * 5)
    winner = pull[0] if pull else None
    burst = math.sin(math.pi * pull[1]) if pull else 0.0
    lean_you = 14 + 3 * heave + (12 * burst if winner == "you" else -6 * burst if winner else 0)
    lean_liza = 12 - 3 * heave + (12 * burst if winner == "liza" else -6 * burst if winner else 0)
    child, (cfx, cfy), (chx, chy) = _child(you_face, lean_you)
    feet_you = (246 + dx + 1.5 * heave, 136)
    rope_l = (feet_you[0] + chx - cfx, feet_you[1] + chy - cfy)
    rope_r = None
    if liza_frame is not None:
        liza, (lfx, lfy), (lhx, lhy) = _liza(liza_frame, lean_liza)
        feet_liza = (506 + dx - 1.5 * heave, 138)
        rope_r = (feet_liza[0] + lhx - lfx, feet_liza[1] + lhy - lfy)
    rope_r = rope_r or (496 + dx, 100)
    # the rope: taut, a little shiver
    n = 40
    pts = [(rope_l[0] + (rope_r[0] - rope_l[0]) * i / n,
            rope_l[1] + (rope_r[1] - rope_l[1]) * i / n + 0.8 * math.sin(t * 30 + i)) for i in range(n + 1)]
    p.line(pts, _c("#B45309"), 6)
    for i in range(0, n, 2):
        x, y = pts[i]
        p.line([(x - 2, y - 2.5), (x + 2, y + 2.5)], _c("#78350F"), 1.4)
    # the red ribbon in the middle of the rope
    kx = 376 + dx
    ky = rope_l[1] + (rope_r[1] - rope_l[1]) * (kx - rope_l[0]) / max(1, rope_r[0] - rope_l[0])
    sway = 3 * math.sin(t * 4)
    p.poly([(kx, ky), (kx - 9, ky - 7), (kx - 9, ky + 7)], _c("#E11D48"))
    p.poly([(kx, ky), (kx + 9, ky - 7), (kx + 9, ky + 7)], _c("#E11D48"))
    p.line([(kx, ky), (kx - 4 + sway, ky + 20)], _c("#E11D48"), 3)
    p.line([(kx, ky), (kx + 4 + sway, ky + 20)], _c("#BE123C"), 3)
    p.ell(kx, ky, 3.5, 3.5, _c("#9F1239"))
    # dust where the loser's feet slide
    if winner:
        fx = feet_you[0] if winner == "liza" else (506 + dx)
        for i in range(4):
            r = 4 + 9 * pull[1] + i * 2
            p.ell(fx + (i - 1.5) * 9 * (1 if winner == "liza" else -1), 136 - i * 2, r, r * 0.7,
                  (214, 211, 209, int(200 * (1 - pull[1]))))
    im.alpha_composite(child, (int((feet_you[0] - cfx) * S), int((feet_you[1] - cfy) * S)))
    if liza_frame is not None:
        im.alpha_composite(liza, (int((feet_liza[0] - lfx) * S), int((feet_liza[1] - lfy) * S)))


if __name__ == "__main__":
    import glob
    import os
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/duel_sheet.png"
    paths = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                          "Animations/cache-2026-10/idle/*.png")))
    lz = Image.open(paths[0]).convert("RGBA") if paths else None
    face = None
    faces = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "**/Profile_01.png"), recursive=True))
    if faces:
        face = Image.open(faces[0])
    sheet = Image.new("RGBA", (W, H * 6), "white")
    cases = [("tug", {"pos": 0, "win": 5}, None), ("tug", {"pos": 5, "win": 5}, ("you", 0.5)),
             ("rocket", {"you": 2, "liza": 3.5, "win": 6}, ("liza", 0.5)), ("rocket", {"you": 5, "liza": 1, "win": 6}, None),
             ("boat", {"you": 1.5, "liza": 3, "win": 6}, ("you", 0.5)), ("boat", {"you": 6, "liza": 4, "win": 6}, None)]
    import time
    t0 = time.time()
    for i, (theme, st, pull) in enumerate(cases):
        sheet.alpha_composite(frame(theme, dict(st, pull=pull), 1.3 + i, face, lz), (0, H * i))
    took = (time.time() - t0) / len(cases)
    for theme, st, pull in cases:            # every frame is the right size, and draws fast enough
        assert frame(theme, dict(st, pull=pull), 0.5, face, lz).size == (W, H)
    assert frame("nope", {"pos": 9}, 0).size == (W, H)
    sheet.save(out)
    print(f"{out}  {took * 1000:.0f} ms a frame (first, uncached)")
