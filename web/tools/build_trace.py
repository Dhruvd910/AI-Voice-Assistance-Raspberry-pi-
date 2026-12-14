"""Bake the tracing page's letters for the website, from the device's tracing.py.

For every set (English, numbers, and each home language's letters) writes
web/frontend/data/trace/<key>.png -- the guides as the device draws them,
COLS to a row -- and <key>.json -- the letters and each one's target points
-- so the page draws and judges exactly as the device does, with no server
(it works offline). Run with the device's venv python after changing
tracing.py or languages.py:  ~/liza/.venv/bin/python web/tools/build_trace.py
"""
import json
import os
import sys

from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import languages  # noqa: E402
import tracing    # noqa: E402

OUT = os.path.join(ROOT, "web", "frontend", "data", "trace")
COLS = 10


def guide_picture(mask):
    """kg_path._trace_guide_image, on a clear background."""
    box = tracing.BOX
    image = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    image.paste((226, 232, 240, 255), (0, 0), mask)
    edge = mask.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
    image.paste((148, 163, 184, 255), (0, 0), edge)
    return image


def main():
    os.makedirs(OUT, exist_ok=True)
    keys = {}
    for home in languages.LANGUAGES:
        for key, label, letters in tracing.sets(home):
            keys[key] = (label, letters)
    for key, (label, letters) in keys.items():
        box = tracing.BOX
        rows = (len(letters) + COLS - 1) // COLS
        sheet = Image.new("RGBA", (COLS * box, rows * box), (0, 0, 0, 0))
        targets = []
        for i, char in enumerate(letters):
            mask = tracing.guide(char, key)
            sheet.paste(guide_picture(mask), ((i % COLS) * box, (i // COLS) * box))
            targets.append([v for point in tracing.targets(mask) for v in point])
        sheet.save(os.path.join(OUT, f"{key}.png"), optimize=True)
        with open(os.path.join(OUT, f"{key}.json"), "w", encoding="utf-8") as out:
            json.dump({"label": label, "letters": letters, "cols": COLS, "box": box,
                       "targets": targets}, out, ensure_ascii=False, separators=(",", ":"))
        print(key, len(letters))
    rules = {"BOX": tracing.BOX, "STEP": tracing.STEP, "PEN": tracing.PEN, "STRAY": tracing.STRAY,
             "PASS_COVER": tracing.PASS_COVER, "PASS_STRAY": tracing.PASS_STRAY}
    with open(os.path.join(OUT, "rules.json"), "w") as out:
        json.dump(rules, out)


if __name__ == "__main__":
    main()
