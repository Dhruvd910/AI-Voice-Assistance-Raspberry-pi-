"""The picture beside a game question, drawn with PIL for the device's Tk
screens. The same specs (game_bank: q["visual"]) as web/frontend/js/visual.js
draws in the browser; keep the two in step.

    render(v, w, h, accent, step=None) -> RGBA image
`step` is how far the answer animation has got (moves made / hops hopped /
turns turned); None draws the question as asked. steps(v) is how many there are.
"""
import math

from PIL import Image, ImageDraw, ImageFont

FONT_FILES = ["/home/pi1/.local/share/fonts/baloo2/Baloo2[wght].ttf",
              "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
INK = (30, 27, 75)
SOFT = (100, 116, 139)
ASK_FILL, ASK_LINE = (254, 243, 199), (245, 158, 11)
_fonts = {}


def font(px):
    if px not in _fonts:
        _fonts[px] = ImageFont.load_default()
        for path in FONT_FILES:
            try:
                f = ImageFont.truetype(path, px)
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    pass
                _fonts[px] = f
                break
            except OSError:
                continue
    return _fonts[px]


def _rgb(colour):
    colour = colour.lstrip("#")
    return tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _emoji(img, text, cx, cy, px):
    import ui                      # the device's emoji renderer (Noto Color Emoji)
    pic = ui.emoji_image(text, px)
    if pic is not None:
        pic = pic.convert("RGBA")
        img.alpha_composite(pic, (int(cx - pic.width / 2), int(cy - pic.height / 2)))


def _text(d, xy, text, px, fill=INK, anchor="mm"):
    d.text(xy, str(text), font=font(px), fill=fill, anchor=anchor)


def _box(d, box, fill, line, radius=14, width=3, shadow=None):
    x0, y0, x1, y1 = box
    if shadow:
        d.rounded_rectangle((x0, y0 + 4, x1, y1 + 4), radius, fill=shadow)
    d.rounded_rectangle(box, radius, fill=fill, outline=line, width=width)


def _chips(img, d, labels, y, w, accent, on=None):
    """A centred row of little labels (the moves); `on` is the one now happening."""
    widths = [d.textlength(t, font=font(15)) + 22 for t in labels]
    x = (w - sum(widths) - 6 * (len(labels) - 1)) / 2
    for i, (t, cw) in enumerate(zip(labels, widths)):
        lit = i == on
        _box(d, (x, y, x + cw, y + 26), accent if lit else _mix(accent, (255, 255, 255), .85),
             _mix(accent, (255, 255, 255), .5), radius=12, width=2)
        _text(d, (x + cw / 2, y + 13), t, 15, fill=(255, 255, 255) if lit else INK)
        x += cw + 6


TURN = {"right": 1, "left": -1, "around": 2}
ARROW = {"up": "↑", "down": "↓", "right": "→", "left": "←"}
STEP = {"up": (0, 1), "down": (0, -1), "right": (1, 0), "left": (-1, 0)}


def steps(v):
    return len(v.get("moves") or v.get("hops") or []) if v.get("kind") in ("robot", "line", "grid") else \
        1 if v.get("kind") == "people" else 0


def render(v, w, h, accent="#0891B2", step=None):
    img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    acc = _rgb(accent)
    kind = v.get("kind")
    if kind == "robot":
        cx, cy, r = w / 2, (h - 40) / 2, min(w, h - 40) / 2 - 26
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(acc, (255, 255, 255), .93),
                  outline=_mix(acc, (255, 255, 255), .55), width=3)
        for i, name in enumerate("NESW"):
            a = i * math.pi / 2
            _text(d, (cx + math.sin(a) * (r + 15), cy - math.cos(a) * (r + 15)), name, 17, fill=SOFT)
        face = v["face"] + sum(TURN[m] for m in v["moves"][:step or 0])
        a = face * math.pi / 2
        tip = (cx + math.sin(a) * (r - 6), cy - math.cos(a) * (r - 6))
        d.line((cx, cy, *tip), fill=acc, width=6)
        side = (math.cos(a), math.sin(a))
        back = (tip[0] - math.sin(a) * 16, tip[1] + math.cos(a) * 16)
        d.polygon([tip, (back[0] + side[0] * 10, back[1] + side[1] * 10),
                   (back[0] - side[0] * 10, back[1] - side[1] * 10)], fill=acc)
        _emoji(img, "\U0001F916", cx, cy, 44)
        _chips(img, d, [m for m in v["moves"]], h - 30, w, acc, on=(step - 1) if step else None)
    elif kind == "line":
        pad, y = 18, (h - 40) * 0.62
        unit = (w - 2 * pad) / v["max"]
        X = lambda n: pad + n * unit
        d.line((pad, y, w - pad, y), fill=(51, 65, 85), width=3)
        for n in range(v["max"] + 1):
            big = n == v["start"] or (n % 5 == 0 and abs(n - v["start"]) > 1)
            d.line((X(n), y - (8 if big else 4), X(n), y + (8 if big else 4)), fill=(51, 65, 85), width=2)
            if big:
                _text(d, (X(n), y + 22), n, 17 if n == v["start"] else 15, fill=acc if n == v["start"] else SOFT)
        at = v["start"]
        for n in v["hops"][:step or 0]:
            to = at + n
            top = y - 30 - abs(n) * unit * 0.35
            pts = [((1 - t) ** 2 * X(at) + 2 * (1 - t) * t * (X(at) + X(to)) / 2 + t * t * X(to),
                    (1 - t) ** 2 * (y - 4) + 2 * (1 - t) * t * top + t * t * (y - 4)) for t in [i / 16 for i in range(17)]]
            d.line(pts, fill=(22, 163, 74) if n > 0 else (234, 88, 12), width=3)
            at = to
        if step:
            _text(d, (X(at), y + 44), f"= {at}", 18, fill=(22, 163, 74))
        _emoji(img, "\U0001F438", X(at), y - 24, 32)
        _chips(img, d, [f"+{n}" if n > 0 else f"−{-n}" for n in v["hops"]], h - 30, w, acc,
               on=(step - 1) if step else None)
    elif kind == "grid":
        gw = w - 64
        cell = int(min((gw - 22) / 10, (h - 22) / 10))
        left, top = 18, 2
        X = lambda x: left + x * cell + cell / 2
        Y = lambda y: top + (9 - y) * cell + cell / 2
        for i in range(10):
            for j in range(10):
                d.rectangle((left + i * cell, top + j * cell, left + (i + 1) * cell, top + (j + 1) * cell),
                            fill=(238, 242, 255) if (i + j) % 2 == 0 else (248, 250, 252), outline=(203, 213, 225))
            _text(d, (X(i), top + 10 * cell + 9), i, 11, fill=SOFT)
            _text(d, (left - 9, Y(i)), i, 11, fill=SOFT)
        x, y = v["start"]
        d.rectangle((left + x * cell + 1, top + (9 - y) * cell + 1, left + (x + 1) * cell - 1,
                     top + (10 - y) * cell - 1), fill=_mix(acc, (255, 255, 255), .75))
        for way, n in v["moves"][:step or 0]:
            dx, dy = STEP[way]
            d.line((X(x), Y(y), X(x + dx * n), Y(y + dy * n)), fill=acc, width=5)
            x, y = x + dx * n, y + dy * n
        _emoji(img, "\U0001F916", X(x), Y(y), int(cell * 0.9))
        for i, (way, n) in enumerate(v["moves"]):
            cy = (h - len(v["moves"]) * 32) / 2 + i * 32
            lit = step and i == step - 1
            _box(d, (w - 58, cy, w - 4, cy + 26), acc if lit else _mix(acc, (255, 255, 255), .85),
                 _mix(acc, (255, 255, 255), .5), radius=12, width=2)
            _text(d, (w - 31, cy + 13), f"{ARROW[way]} {n}", 15, fill=(255, 255, 255) if lit else INK)
    elif kind in ("machine", "tiles"):
        if kind == "machine":
            parts = [("ball", str(v["start"]))] + [("gear", s) for s in v["steps"]]
            if v.get("times"):
                parts.append(("note", f"× {v['times']} times"))
            parts.append(("ask", "?"))
        else:
            parts = [("ask" if t == "?" else "tile", t) for t in v["items"]]
        sizes = []
        for k, t in parts:
            tw = d.textlength(t, font=font(20)) + (26 if k in ("gear", "note") else 0)
            sizes.append(max(48 if kind == "machine" else (38 if len(parts) > 5 else 54), tw + 14))
        arrow = 22 if kind == "machine" else 6
        rows, row, width = [], [], 0
        for part, size in zip(parts, sizes):          # wrap into rows that fit
            if row and width + arrow + size > w - 12:
                rows.append(row)
                row, width = [], 0
            width += (arrow if row else 0) + size
            row.append((part, size))
        rows.append(row)
        hh = 54
        y = (h - len(rows) * (hh + 14)) / 2
        for row in rows:
            x = (w - sum(s for _p, s in row) - arrow * (len(row) - 1)) / 2
            for i, ((k, t), size) in enumerate(row):
                if i and kind == "machine":
                    _text(d, (x - arrow / 2, y + hh / 2), "→", 20, fill=(148, 163, 184))
                fill, line = {"ball": ((219, 234, 254), (59, 130, 246)), "gear": ((243, 232, 255), (168, 85, 247)),
                              "ask": (ASK_FILL, ASK_LINE), "note": ((255, 255, 255), (255, 255, 255)),
                              "tile": ((255, 255, 255), _mix(acc, (255, 255, 255), .55))}[k]
                _box(d, (x, y, x + size, y + hh), fill, line, radius=hh // 2 if k == "ball" else 14,
                     shadow=None if k == "note" else _mix(line, (0, 0, 0), .2))
                if k == "gear":
                    _emoji(img, "⚙️", x + 16, y + hh / 2, 18)
                    _text(d, (x + size / 2 + 10, y + hh / 2), t, 19)
                else:
                    _text(d, (x + size / 2, y + hh / 2), t, 24 if k != "note" else 15,
                          fill=(180, 83, 9) if k == "ask" else (126, 34, 206) if k == "note" else INK)
                x += size + arrow
            y += hh + 14
    elif kind == "digits":
        n = len(v["places"])
        bw, gap = 70, 12
        x = (w - n * bw - (n - 1) * gap) / 2
        for place, digit in zip(v["places"], v["known"]):
            ask = digit == "?"
            _box(d, (x, 60, x + bw, 140), ASK_FILL if ask else (236, 253, 245), ASK_LINE if ask else (16, 185, 129),
                 radius=16, shadow=(4, 120, 87) if not ask else (217, 119, 6))
            _text(d, (x + bw / 2, 100), digit, 40, fill=(180, 83, 9) if ask else INK)
            _text(d, (x + bw / 2, 160), place, 14, fill=SOFT)
            x += bw + gap
        if v.get("note"):
            tw = d.textlength(v["note"], font=font(15)) + 24
            _box(d, ((w - tw) / 2, 186, (w + tw) / 2, 214), (241, 245, 249), (241, 245, 249), radius=12)
            _text(d, (w / 2, 200), v["note"], 15)
    elif kind == "people":
        names, n = v["names"], len(v["names"])
        slot = w / n
        for i, name in enumerate(names):
            cx = slot * (i + 0.5)
            rank = v["order"].index(name)
            px = (92 - rank * 16) if step else 74
            _emoji(img, "\U0001F9CD", cx, h - 52 - px / 2, px)
            label = ("tallest" if rank == 0 else "shortest" if rank == n - 1 else "") if step else "?"
            _text(d, (cx, h - 60 - px - 8), label, 14, fill=acc)
            tw = d.textlength(name, font=font(14)) + 16
            _box(d, (cx - tw / 2, h - 44, cx + tw / 2, h - 20), _mix(acc, (255, 255, 255), .88),
                 _mix(acc, (255, 255, 255), .88), radius=10, width=1)
            _text(d, (cx, h - 32), name, 14)
    elif kind == "bulbs":
        bits = v["bits"]
        slot = min(56, (w - 10) / len(bits))
        x = (w - slot * len(bits)) / 2
        for i, b in enumerate(bits):
            cx = x + slot * (i + 0.5)
            if b == "1":
                d.ellipse((cx - 22, 64, cx + 22, 108), fill=(254, 240, 138))
            pic = Image.new("RGBA", img.size)
            _emoji(pic, "\U0001F4A1", cx, 86, 40)
            if b != "1":
                pic = Image.blend(Image.new("RGBA", img.size), pic.convert("LA").convert("RGBA"), 0.35)
            img.alpha_composite(pic)
            d = ImageDraw.Draw(img)
            _text(d, (cx, 128), b, 22)
            d.line((cx - 14, 144, cx + 14, 144), fill=(203, 213, 225), width=2)
            _text(d, (cx, 158), 2 ** (len(bits) - 1 - i), 13, fill=SOFT)
    elif kind == "cycle":
        a, b, c, e = v["stages"]
        cw, ch = (w - 40) / 2, (h - 36) / 2
        boxes = [(4, 4), (36 + cw, 4), (36 + cw, 32 + ch), (4, 32 + ch)]
        for (x, y), t in zip(boxes, [a, b, c, e]):
            ask = t == "?"
            _box(d, (x, y, x + cw, y + ch), ASK_FILL if ask else (239, 246, 255), ASK_LINE if ask else (96, 165, 250),
                 radius=16)
            words, lines, line = t.split(), [], ""
            for word in words:
                if line and d.textlength(f"{line} {word}", font=font(15)) > cw - 12:
                    lines.append(line)
                    line = word
                else:
                    line = f"{line} {word}".strip()
            lines.append(line)
            for k, ln in enumerate(lines):
                _text(d, (x + cw / 2, y + ch / 2 + (k - (len(lines) - 1) / 2) * 19), ln, 30 if ask else 15,
                      fill=(180, 83, 9) if ask else INK)
        _text(d, (w / 2, 4 + ch / 2), "→", 22, fill=(148, 163, 184))
        _text(d, (w - cw / 2 - 4, h / 2), "↓", 22, fill=(148, 163, 184))
        _text(d, (w / 2, 32 + ch * 1.5), "←", 22, fill=(148, 163, 184))
        _text(d, (4 + cw / 2, h / 2), "↑", 22, fill=(148, 163, 184))
    elif kind in ("emoji", "photo", "scene"):
        items = v.get("items") or [ch for ch in _split_emoji(v.get("emoji") or "\U0001F5BC️")]
        n = len(items)
        px = 120 if n == 1 else 92 if n == 2 else 70
        cols = min(n, 2 if n == 4 else 3)
        rows = math.ceil(n / cols)
        for i, e in enumerate(items):
            cx = w / 2 + ((i % cols) - (cols - 1) / 2) * (px + 18)
            cy = h / 2 + ((i // cols) - (rows - 1) / 2) * (px + 12)
            _emoji(img, e, cx, cy, px)
    return img


def _split_emoji(text):
    """Emoji in a string, keeping joiners and variation selectors with theirs."""
    out = []
    for ch in text:
        if out and (ch in "‍️⃣" or out[-1].endswith("‍") or 0x1F3FB <= ord(ch) <= 0x1F3FF):
            out[-1] += ch
        else:
            out.append(ch)
    return [e for e in out if e.strip()]


def photo(data, w, h):
    """A stored JPEG (pictures.py) cover-fitted to w x h with round corners."""
    import io
    pic = Image.open(io.BytesIO(data)).convert("RGBA")
    scale = max(w / pic.width, h / pic.height)
    pic = pic.resize((round(pic.width * scale), round(pic.height * scale)), Image.LANCZOS)
    left, top = (pic.width - w) // 2, (pic.height - h) // 2
    pic = pic.crop((left, top, left + w, top + h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=255)
    pic.putalpha(mask)
    return pic


if __name__ == "__main__":
    import random
    import sys
    import game_bank
    rng = random.Random(4)
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/visual_pi.png"
    sheet = Image.new("RGBA", (330 * 4, 258 * 3), (255, 255, 255, 255))
    makers = [game_bank._ct_turns, game_bank._ct_hops, game_bank._ct_hops, game_bank._ct_machine,
              game_bank._ct_letters, game_bank._ct_twosteps, game_bank._ct_clues, game_bank._ct_order,
              game_bank._ct_binary]
    specs = [f(b, 3, rng)["visual"] for f, b in zip(makers, [2, 2, 4, 4, 2, 2, 4, 4, 4])]
    specs += [{"kind": "cycle", "stages": ["Define the problem", "?", "Test AI tools", "Reflect and improve"]},
              {"kind": "emoji", "items": ["\U0001F426", "\U0001F333"]}, {"kind": "scene", "emoji": "\U0001F438⛵"}]
    for i, v in enumerate(specs):
        pic = render(v, 330, 258, "#0891B2", step=steps(v) if i in (1, 2, 7) else None)
        sheet.alpha_composite(pic, ((i % 4) * 330, (i // 4) * 258))
        assert pic.size == (330, 258)
    sheet.save(out)
    print("ok", out)
