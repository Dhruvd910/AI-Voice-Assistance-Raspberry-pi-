"""Copy Liza's artwork into web/frontend/assets, sized for the browser.

    ~/liza/.venv/bin/python web/tools/build_assets.py

Run it again after changing anything under UI/ or Animations/. It reads only
the device's own files and writes only web/frontend/assets.

- UI/Home, UI/Profile and the KG tiles are copied as they are (they are drawn
  at the device's own 800x480 size, which is the size the page lays out at).
- The two wallpapers become WebP, which is a fraction of the PNG's size.
- The mascot's animations (Animations/*.gif: idle, listening, thinking,
  speaking, and going to sleep, asleep, waking) become one sprite sheet each,
  cut with ui.py's own crop and frame step at the page's size.
  `build_assets.py --mascot` rebuilds only these.
- The colouring pages become greyscale PNGs, kept lossless so the outlines
  stay closed for the fill.
"""
import glob
import json
import math
import os
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(REPO, "web", "frontend", "assets")
sys.path.insert(0, REPO)


def out(*parts):
    path = os.path.join(OUT, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def copy(src, *dest):
    shutil.copyfile(src, out(*dest))


def webp(src, dest, size=None, quality=82):
    image = Image.open(src).convert("RGB")
    if size:
        image = image.resize(size, Image.LANCZOS)
    image.save(out(dest), "WEBP", quality=quality, method=6)


def slug(name):
    return name.lower().replace(" ", "_")


def constant(name):
    """A literal from ui.py, read from its source: importing ui starts Tk."""
    import ast
    with open(os.path.join(REPO, "ui.py"), encoding="utf-8") as handle:
        for node in ast.parse(handle.read()).body:
            if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == name for t in node.targets):
                return ast.literal_eval(node.value)
    raise KeyError(name)


# The page draws her at 187x250 on the stage; frames at 225x300 stay sharp when
# the stage is scaled up to fill a big screen.
SHEET_H = 300
SHEET_COLS = 10


def mascot_sheets():
    """One WebP grid per clip, from the source GIFs with ui.py's crop and step,
    plus sheets.json saying which clips play once and what follows them."""
    crop = constant("MASCOT_CROP")
    sources = constant("MASCOT_SOURCES")
    once = constant("MASCOT_ONCE")
    step = constant("MASCOT_STEP")
    width = round(SHEET_H * (crop[2] - crop[0]) / (crop[3] - crop[1]))
    sheets = {}
    for state, fname in sources.items():
        path = os.path.join(REPO, "Animations", fname)
        if not os.path.exists(path):
            print(f"No {fname}; the page will not have '{state}'.")
            continue
        src = Image.open(path)
        frames = []
        for i in range(0, src.n_frames, step):
            src.seek(i)
            frames.append(src.convert("RGBA").crop(crop).resize((width, SHEET_H), Image.LANCZOS))
        rows = math.ceil(len(frames) / SHEET_COLS)
        sheet = Image.new("RGBA", (SHEET_COLS * width, rows * SHEET_H), (0, 0, 0, 0))
        for i, frame in enumerate(frames):
            sheet.paste(frame, ((i % SHEET_COLS) * width, (i // SHEET_COLS) * SHEET_H))
        sheet.save(out("mascot", f"{state}.webp"), "WEBP", quality=80, method=6)
        sheets[state] = {"frames": len(frames), "cols": SHEET_COLS, "w": width, "h": SHEET_H}
        if state in once:
            sheets[state]["then"] = once[state]
        print(f"Mascot {state}: {len(frames)} frames", flush=True)
    with open(out("mascot", "sheets.json"), "w") as handle:
        json.dump(sheets, handle)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)

    # Home screen pieces.
    for path in glob.glob(os.path.join(REPO, "UI", "Home", "*.png")):
        name = os.path.basename(path)
        if name in ("Background.png", "Home.png"):
            continue
        copy(path, "ui", "home", slug(name))
    # The garden ui.py draws behind everything (UI_BG_IMAGE). Not Home.png:
    # that is a mockup with the whole home screen painted into it.
    webp(os.path.join(REPO, "UI", "Home", "Background.png"), "ui/home/garden.webp", quality=88)
    for path in glob.glob(os.path.join(REPO, "UI", "Profile", "*.png")):
        copy(path, "ui", "profile", slug(os.path.basename(path)))
    for path in glob.glob(os.path.join(REPO, "UI", "KG Activity", "*.png")):
        copy(path, "ui", "kg", slug(os.path.basename(path)))
    webp(os.path.join(REPO, "UI", "KG Activity", "A_Z", "Class_bg.png"), "ui/kg/class_bg.webp")

    # Alphabet pictures (A for Apple...) and whatever else kg_content names.
    for path in glob.glob(os.path.join(REPO, "UI", "KG Activity", "A_Z", "*.png")):
        if os.path.basename(path) != "Class_bg.png":
            copy(path, "kg", os.path.basename(path).lower())
    for path in glob.glob(os.path.join(REPO, "pictures", "*.png")):
        name = os.path.basename(path).lower()
        if not os.path.exists(out("kg", name)):
            copy(path, "kg", name)

    mascot_sheets()

    # Colouring pages, in kg_workbook's order.
    import kg_workbook
    pictures = []
    for name, file in kg_workbook.PICTURES:
        src = os.path.join(kg_workbook.COLOURING_DIR, file)
        if not os.path.exists(src):
            continue
        image = Image.open(src)
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            ground = Image.new("RGBA", image.size, (255, 255, 255, 255))
            image = Image.alpha_composite(ground, image)
        image = image.convert("L")
        image.thumbnail((800, 800), Image.LANCZOS)
        image.save(out("colouring", file), "PNG", optimize=True)
        pictures.append({"name": name, "file": file})
    with open(out("colouring", "pictures.json"), "w") as handle:
        json.dump(pictures, handle)

    total = sum(os.path.getsize(p) for p in glob.glob(os.path.join(OUT, "**", "*"), recursive=True)
                if os.path.isfile(p))
    print(f"Wrote {OUT} ({total / 1e6:.1f} MB).")


if __name__ == "__main__":
    if "--mascot" in sys.argv:
        mascot_sheets()
    else:
        main()
