"""Trace a letter with a finger: the guide letter and the check.

The device's tracing page (ui.py, _trace_*) and the website's
(web/frontend/js/screens/trace.js) both draw guide() and judge the strokes
with the same rule: score() here, mirrored line for line in trace.js. The
website gets the guides and their target points baked into
web/frontend/data/trace/<set>.{png,json} by web/tools/build_trace.py.
"""
import math

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import languages

BOX = 280       # the guide's square, in screen pixels
STEP = 6        # target points every STEP pixels
PEN = 16        # a stroke covers this far round itself (a fingertip)
STRAY = 2 * PEN  # ink further than this from the letter is off the letter
PASS_COVER, PASS_STRAY = 0.70, 0.30

FONTS = {
    "latin": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
}
NOTO = "/usr/share/fonts/truetype/noto/{}-Bold.ttf"


def sets(home=languages.DEFAULT):
    """[(key, button label, letters)]: English, numbers, and the home script."""
    out = [("en", "A B C", [chr(c) for c in range(65, 91)]),
           ("num", "1 2 3", list("0123456789"))]
    letters = languages.letters(home)
    if letters:
        out.append((home, " ".join(letters[:3]), letters))
    return out


def font_for(key, size):
    if key in ("en", "num"):
        return ImageFont.truetype(FONTS["latin"], size)
    family = languages.LANGUAGES[key][3].replace(" ", "")
    return ImageFont.truetype(NOTO.format(family), size)


def guide(char, key):
    """The letter, white on black, BOX x BOX, centred and as big as fits."""
    size = int(BOX * 0.86)
    while True:
        font = font_for(key, size)
        left, top, right, bottom = font.getbbox(char)
        if max(right - left, bottom - top) <= BOX * 0.80 or size < 40:
            break
        size -= 8
    image = Image.new("L", (BOX, BOX), 0)
    ImageDraw.Draw(image).text(((BOX - (right - left)) / 2 - left, (BOX - (bottom - top)) / 2 - top),
                               char, font=font, fill=255)
    return image


def targets(mask):
    """The points a tracing must pass over: the letter's middle, thinned a
    little (a finger follows the middle of a fat letter, not its edges), one
    every STEP pixels."""
    core = mask.filter(ImageFilter.MinFilter(9))
    if core.getbbox() is None:      # a thin glyph would vanish entirely
        core = mask
    data, width = core.load(), core.size[0]
    return [(x, y) for y in range(STEP // 2, core.size[1], STEP)
            for x in range(STEP // 2, width, STEP) if data[x, y] > 127]


def _dense(strokes):
    """Every stroke as points no more than STEP/2 apart."""
    points = []
    for stroke in strokes:
        for i, (x, y) in enumerate(stroke):
            if i:
                px, py = stroke[i - 1]
                n = int(math.hypot(x - px, y - py) // (STEP / 2))
                points.extend((px + (x - px) * k / (n + 1), py + (y - py) * k / (n + 1))
                              for k in range(1, n + 1))
            points.append((x, y))
    return points


def score(target_points, strokes):
    """{"cover", "stray", "stars"}: the share of the letter gone over, the
    share of the ink that is off it, and 0-3 stars (0 = try again)."""
    points = _dense(strokes)
    if not target_points or not points:
        return {"cover": 0.0, "stray": 1.0 if points else 0.0, "stars": 0}
    inked = set()
    reach = PEN // STEP + 1
    for x, y in points:
        cx, cy = int(x // STEP), int(y // STEP)
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                if math.hypot(dx * STEP, dy * STEP) <= PEN:
                    inked.add((cx + dx, cy + dy))
    cells = {(int(x // STEP), int(y // STEP)) for x, y in target_points}
    cover = sum((int(x // STEP), int(y // STEP)) in inked for x, y in target_points) / len(target_points)
    far = STRAY // STEP + 1
    stray = sum(1 for x, y in points
                if not any((int(x // STEP) + dx, int(y // STEP) + dy) in cells
                           for dx in range(-far, far + 1) for dy in range(-far, far + 1))) / len(points)
    passed = cover >= PASS_COVER and stray <= PASS_STRAY
    stars = 0 if not passed else 3 if cover >= 0.9 else 2 if cover >= 0.8 else 1
    return {"cover": round(cover, 3), "stray": round(stray, 3), "stars": stars}


if __name__ == "__main__":
    for key, _label, letters in sets("ta") + sets("hi")[2:]:
        for char in letters:
            assert targets(guide(char, key)), (key, char)
    a = targets(guide("A", "en"))
    # Going over every target point, row by row as short strokes, passes.
    rows = {}
    for x, y in a:
        rows.setdefault(y, []).append((x, y))
    assert score(a, list(rows.values()))["stars"] == 3
    # A scribble somewhere else does not.
    assert score(a, [[(0, 0), (40, 0), (40, 40)]])["stars"] == 0
    # Scribbling over the whole box covers the letter but is mostly off it.
    zigzag = [[(0 if i % 2 else BOX, y) for i, y in enumerate(range(0, BOX, 12))]]
    assert score(a, zigzag)["stars"] == 0, score(a, zigzag)
    assert score(a, [])["stars"] == 0
    print("ok")
