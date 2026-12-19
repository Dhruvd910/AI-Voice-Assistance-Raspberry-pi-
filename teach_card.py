"""Two cards for TEACHING a sum rather than solving it, after Aristotle's board.

    problem      a question for the child to try, dressed in something they
                 like: the numbers in big boxes, what each number IS written
                 under it ("Attack damage", "Mangoes in a box"), and an empty
                 box for the answer.
                 [ACTION: show_visual:problem | Your sword's hit; 8 × 1.5 + 3 = ?;
                  labels = Attack damage | Critical hit | Sharpness; answer = 15]

    difference   two look-alikes side by side for a mix-up, so the child sees
                 the difference instead of being told the right answer.
                 [ACTION: show_visual:difference | What's the difference?;
                  8 ÷ 1/2 :: how many halves in 8; 8 ÷ 2 :: 8 shared by 2]

While they are up, the card follows the talk (ui.py and the website's
teachcard.js do the following; this module only answers):
    lit(card, line)      the boxes whose number or label she is saying now
    bubble(line)         her question, for the speech bubble beside Liza
    heard(card, text)    the child's answer: written in the empty box, green
                         when right, red when not

A leaf: visuals and solution are reached at call time, as solution does.
NOTHING THE MODEL SENDS IS EVALUATED: the answer it gives is the answer.
"""

import re
from fractions import Fraction

from PIL import Image, ImageDraw

INK = "#1E2233"
DIM = "#5A6478"
TILE = "#FFFFFF"
TILE_EDGE = "#CBD5E1"
LIT = "#FDE68A"            # the box she is talking about
LIT_EDGE = "#D97706"
LABEL_BG = "#F3E8D2"       # a paper-coloured tag under each number
LABEL_INK = "#6B4F2A"
GOOD, GOOD_SOFT = "#15803D", "#DCFCE7"
BAD, BAD_SOFT = "#B91C1C", "#FEE2E2"
BUBBLE = "#3D2B1F"

KINDS = ("problem", "difference")
MAX_TILES = 9

RE_PART = re.compile(r'^\s*(labels?|answer|ans|उत्तर|question|ask)\s*[:=]\s*(.*)$',
                     re.IGNORECASE | re.DOTALL)
# 8, 1.5, 1/2, 2x, x, ?, __ and the signs between them.
RE_TOKEN = re.compile(r'\d+(?:\.\d+)?(?:/\d+)?[a-zA-Z]?|[a-zA-Z]|\?|_+|□|[-+−×÷=<>()]')
WORD_NUMBERS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "half": Fraction(1, 2), "quarter": Fraction(1, 4),
}
_STOP = {"the", "and", "this", "that", "with", "from", "your", "what", "many",
         "much", "how", "has", "have", "each", "into", "for", "are", "was"}


def has_devanagari(text):
    return any("ऀ" <= ch <= "ॿ" for ch in text or "")


def _value(text):
    """A number as a Fraction (so 1.5 == 3/2), or None."""
    text = (text or "").strip().replace(",", "")
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def numbers_in(text):
    """Every number said or written in `text`, in order: "it's 15", "fifteen",
    "1.5". Words count only for the plain ones; "twenty five" is 25."""
    found = []
    words = re.findall(r'\d+(?:\.\d+)?(?:/\d+)?|[a-z]+', (text or "").lower().replace(",", ""))
    pending = None
    for word in words + [""]:
        value = _value(word) if word[:1].isdigit() else WORD_NUMBERS.get(word)
        if value is not None and pending is not None and pending >= 20 and pending % 10 == 0 \
                and value < 10 and word.isalpha():
            pending += value            # "twenty" "five"
            continue
        if pending is not None:
            found.append(pending)
            pending = None
        if value is not None:
            pending = value
    return found


def _norm(text):
    """The way a tile and a spoken number are compared."""
    value = _value(text)
    return str(value) if value is not None else (text or "").lower()


# ---------------------------------------------------------------------------
# reading the tag
# ---------------------------------------------------------------------------
def parse(kind, payload):
    """The card as a plain dict (it goes to the website as JSON), or None."""
    parts = [p.strip() for p in (payload or "").split(";") if p.strip()]
    if kind == "difference":
        return _parse_difference(parts)
    if kind != "problem":
        return None
    title, sum_text, labels, answer = "", "", [], ""
    for part in parts:
        match = RE_PART.match(part)
        if match:
            key, value = match.group(1).lower(), match.group(2).strip()
            if key.startswith("label"):
                labels = [l.strip() for l in re.split(r'\|', value) if l.strip()]
            elif key in ("answer", "ans", "उत्तर"):
                answer = value
            continue
        if not sum_text and re.search(r'[?_□=]', part) and re.search(r'\d', part):
            sum_text = part
        elif not title:
            title = part
    if not sum_text:
        return None
    text = sum_text.replace("*", "×").replace("−", "-")
    text = re.sub(r'(?<=\d)\s*[xX]\s*(?=\d)', " × ", text)
    text = re.sub(r'(?<=\d)\s+/\s+(?=\d)', " ÷ ", text)
    tiles, numbered = [], 0
    for token in RE_TOKEN.findall(text):
        if token in "?□" or token.startswith("_"):
            tiles.append({"text": "", "type": "blank"})
        elif token[0].isdigit() or token.isalpha():
            label = labels[numbered] if numbered < len(labels) else ""
            numbered += 1
            tiles.append({"text": token, "type": "num", "label": label, "key": _norm(token)})
        else:
            tiles.append({"text": token, "type": "op"})
    if not any(t["type"] == "blank" for t in tiles) or len(tiles) > MAX_TILES * 2:
        return None
    answer_value = numbers_in(answer)
    return {"kind": "problem", "title": title or "Try this one", "sum": sum_text.strip(),
            "tiles": tiles, "answer": answer,
            "answer_value": str(answer_value[0]) if answer_value else "",
            "lit": [], "given": "", "right": None, "bubble": "",
            "hindi": has_devanagari(title + " ".join(labels))}


def _parse_difference(parts):
    question, sides = "", []
    for part in parts:
        match = RE_PART.match(part)
        if match and match.group(1).lower() in ("question", "ask"):
            question = match.group(2).strip()
            continue
        for chunk in part.split("|") if "|" in part else [part]:
            raw, _, note = chunk.partition("::")
            if re.search(r'\d|[=+×÷]', raw) and len(sides) < 2:
                sides.append({"text": raw.strip(), "note": note.strip()})
            elif not question:
                question = chunk.strip()
    if len(sides) != 2:
        return None
    return {"kind": "difference", "title": question or "What's the difference?",
            "sides": sides, "lit": [], "bubble": "", "hindi": has_devanagari(question)}


def describe(card):
    """For ON_BOARD: what the child can see."""
    if card["kind"] == "difference":
        a, b = card["sides"]
        return f"two things side by side to compare: {a['text']} and {b['text']}"
    labels = [t["label"] for t in card["tiles"] if t.get("label")]
    text = f"a question for them to try: {card['sum']}" + (
        f" (the numbers are {', '.join(labels)})" if labels else "")
    if card.get("given"):
        text += (f"; they answered {card['given']}, "
                 + ("which is right" if card.get("right") else "which is not right yet"))
    return text


# ---------------------------------------------------------------------------
# following the talk
# ---------------------------------------------------------------------------
def lit(card, line):
    """Indices of the boxes (or, on a difference card, the sides) that the
    spoken `line` is about, or None when it names none of them -- then the
    light stays where it is."""
    said = {str(n) for n in numbers_in(line)}
    words = {w for w in re.findall(r'[a-zऀ-ॿ]{3,}', (line or "").lower())
             if w not in _STOP}
    hits = []
    if card["kind"] == "difference":
        for index, side in enumerate(card["sides"]):
            mine = [str(n) for n in numbers_in(side["text"])]
            if mine and set(mine) <= said:
                hits.append(index)
        return hits if len(hits) == 1 else None
    for index, tile in enumerate(card["tiles"]):
        if tile["type"] != "num":
            continue
        label_words = {w for w in re.findall(r'[a-zऀ-ॿ]{4,}', tile["label"].lower())
                       if w not in _STOP}
        if _norm(tile["text"]) in said or tile["text"].lower() in words \
                or (label_words and label_words & words):
            hits.append(index)
    return hits or None


def bubble(line):
    """Her question, short enough for the bubble beside her, or ""."""
    line = (line or "").strip()
    return line if line.endswith("?") and len(line) <= 70 else ""


def heard(card, text):
    """The child's answer to a problem card: (given, right) or None when no
    number was in what they said."""
    if card.get("kind") != "problem":
        return None
    numbers = numbers_in(text)
    if not numbers:
        return None
    want = _value(card.get("answer_value"))
    given = next((n for n in numbers if want is not None and n == want), numbers[-1])
    shown = str(float(given)).rstrip("0").rstrip(".") if given.denominator != 1 and \
        (given * 100).denominator == 1 else str(given)
    return shown, (want is not None and given == want)


def follow(card, line):
    """Light and bubble from one spoken line; True when the card changed."""
    changed = False
    hits = lit(card, line)
    if hits is not None and hits != card["lit"]:
        card["lit"], changed = hits, True
    said = bubble(line)
    if said and said != card["bubble"]:
        card["bubble"], changed = said, True
    return changed


def answer(card, text):
    """Write the child's answer in; True when the card changed."""
    got = heard(card, text)
    if got is None or (got[0], got[1]) == (card.get("given"), card.get("right")):
        return False
    card["given"], card["right"] = got
    card["bubble"] = ""            # her question was before their answer
    return True


# ---------------------------------------------------------------------------
# the picture, for the Pi's board
# ---------------------------------------------------------------------------
_mascot = []


def _liza(height):
    """Liza herself, small, for pointing at the board. None when the frames
    are not on this device."""
    import os
    if not _mascot:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "Animations", "cache-2026-10", "idle", "f0000.png")
        try:
            _mascot.append(Image.open(path).convert("RGBA"))
        except Exception:
            _mascot.append(None)
    image = _mascot[0]
    if image is None:
        return None
    return image.resize((round(image.width * height / image.height), height), Image.LANCZOS)


def _text(text, size, colour=INK, bold=False, width=None, lines=None):
    import solution
    return solution.text_image(text, size, colour, bold, width, lines)


def _paste(base, image, x, y):
    if image is not None:
        base.paste(image, (int(x), int(y)), image)


def _bubble(image, draw, text, x0, y_mid, x1):
    words = _text(text, 28, "#FFFFFF", width=x1 - x0 - 36, lines=2)
    if words is None:
        return
    w, h = words.width + 32, words.height + 18
    top = y_mid - h / 2
    draw.rounded_rectangle((x0 + 14, top, x0 + 14 + w, top + h), 16, fill=BUBBLE)
    draw.polygon([(x0, y_mid), (x0 + 16, y_mid - 9), (x0 + 16, y_mid + 9)], fill=BUBBLE)
    _paste(image, words, x0 + 30, top + 9)


def _latex(text):
    """8 ÷ 1/2 as maths sets it: a real fraction, real signs."""
    text = re.sub(r'(\d+)\s*/\s*(\d+)', r'\\frac{\1}{\2}', text)
    return text.replace("÷", r" \div ").replace("×", r" \times ")


def render(card):
    """The card as a 760x420 picture (visuals.RENDER_W x RENDER_H)."""
    import visuals as v
    import solution
    W, H = v.RENDER_W, v.RENDER_H
    image = Image.new("RGB", (W, H), "#FFFBF3")
    draw = ImageDraw.Draw(image)
    title = _text(card["title"], 34, INK, bold=True, width=W - 60, lines=1)
    _paste(image, title, (W - title.width) / 2 if title else 0, 18)
    centres = []
    if card["kind"] == "difference":
        draw.line([(W / 2, 80), (W / 2, 290)], fill=TILE_EDGE, width=3)
        for index, side in enumerate(card["sides"]):
            x0 = 20 + index * W / 2
            if index in card["lit"]:
                draw.rounded_rectangle((x0, 78, x0 + W / 2 - 40, 292), 18,
                                       fill="#FFF7D6", outline=LIT_EDGE, width=3)
            maths = solution.maths_or_words(_latex(side["text"]), 48, INK, int(W / 2 - 80))
            cx = x0 + (W / 2 - 40) / 2
            _paste(image, maths, cx - maths.width / 2, 150 - maths.height / 2)
            note = _text(side["note"], 24, DIM, width=int(W / 2 - 80), lines=3)
            if note is not None:
                _paste(image, note, cx - note.width / 2, 222)
            centres.append(cx)
    else:
        tiles = card["tiles"]
        count = len(tiles)
        size = 124 if count <= 5 else 100 if count <= 7 else 78
        widths = [size if t["type"] != "op" else size * 0.55 for t in tiles]
        gap = 8
        x = (W - sum(widths) - gap * (count - 1)) / 2
        top = 78
        font = v._font(int(size * 0.46), True)
        for index, (tile, width) in enumerate(zip(tiles, widths)):
            cx = x + width / 2
            if tile["type"] == "op":
                glyph = tile["text"].replace("-", "−")
                w = draw.textlength(glyph, font=font)
                draw.text((cx - w / 2, top + size / 2 - font.size * 0.62), glyph,
                          font=font, fill=DIM)
            else:
                lit_here = index in card["lit"]
                fill, edge, ink = (LIT, LIT_EDGE, INK) if lit_here else (TILE, TILE_EDGE, INK)
                text = tile["text"]
                if tile["type"] == "blank":
                    if card.get("given"):
                        right = card.get("right")
                        fill, edge = (GOOD_SOFT, GOOD) if right else (BAD_SOFT, BAD)
                        ink = GOOD if right else BAD
                        text = card["given"]
                    else:
                        fill, edge, text = "#F8FAFC", "#94A3B8", "?"
                        ink = "#94A3B8"
                draw.rounded_rectangle((x, top, x + width, top + size), 14,
                                       fill=fill, outline=edge, width=4 if lit_here else 3)
                tfont = font if draw.textlength(text, font=font) < width - 10 else \
                    v._font(int(size * 0.32), True)
                w = draw.textlength(text, font=tfont)
                draw.text((cx - w / 2, top + size / 2 - tfont.size * 0.62), text,
                          font=tfont, fill=ink)
                if tile.get("label"):
                    label = _text(tile["label"], 22 if size > 90 else 18, LABEL_INK,
                                  bold=True, width=int(max(width, size) + gap - 4), lines=2)
                    if label is not None:
                        lx, ly = cx - label.width / 2, top + size + 10
                        draw.rounded_rectangle((lx - 6, ly - 3, lx + label.width + 6,
                                                ly + label.height + 3), 6, fill=LABEL_BG)
                        _paste(image, label, lx, ly)
            centres.append(cx)
            x += width + gap
    # Liza, under what she is talking about, with her question beside her.
    liza = _liza(128)
    at = [centres[i] for i in card["lit"] if i < len(centres)]
    cx = sum(at) / len(at) if at else W * 0.2
    if liza is not None:
        lx = min(max(cx - liza.width / 2, 10), W * 0.55)
        _paste(image, liza, lx, H - liza.height - 4)
        if card.get("bubble"):
            _bubble(image, draw, card["bubble"], lx + liza.width - 6,
                    H - liza.height / 2 - 10, W - 14)
    elif card.get("bubble"):
        _bubble(image, draw, card["bubble"], 20, H - 60, W - 14)
    return image


def board_image(kind):
    """A visuals.KINDS renderer for `kind`: (image, why)."""
    def make(payload):
        card = parse(kind, payload)
        if card is None:
            return None, ("there was no sum with a ? to answer" if kind == "problem"
                          else "it needs two things to compare, split by |")
        return render(card), ""
    return make


if __name__ == "__main__":
    c = parse("problem", "Your sword's hit; 8 × 1.5 + 3 = ?; labels = Attack damage | "
              "Critical hit | Sharpness; answer = 15")
    assert [t["type"] for t in c["tiles"]] == ["num", "op", "num", "op", "num", "op", "blank"], c
    assert c["tiles"][2]["label"] == "Critical hit" and c["answer_value"] == "15"
    assert lit(c, "The sword does eight attack damage.") == [0]
    assert lit(c, "What's 1.5 times 8?") == [0, 2]
    assert lit(c, "Good thinking.") is None
    assert follow(c, "What's 1.5 times 8?") and c["bubble"] == "What's 1.5 times 8?"
    assert heard(c, "I think it's 13") == ("13", False)
    assert heard(c, "fifteen!") == ("15", True)
    assert heard(c, "twenty five") == ("25", False)
    assert heard(c, "no idea") is None
    assert numbers_in("one and a half") == [1, Fraction(1, 2)]
    h = parse("problem", "Mangoes; 3 x 4 = __; answer = 12")
    assert [t["text"] for t in h["tiles"]] == ["3", "×", "4", "=", ""], h
    assert parse("problem", "no sum here") is None
    d = parse("difference", "What's the difference?; 8 ÷ 1/2 :: halves in 8 | 8 ÷ 2 :: shared by 2")
    assert d and d["sides"][1]["note"] == "shared by 2", d
    assert lit(d, "And 8 divided by 2?") == [1]
    d2 = parse("difference", "Spot it; 2^3 :: 2 × 2 × 2; 2 × 3 :: 2 + 2 + 2")
    assert d2 and len(d2["sides"]) == 2
    print("teach_card ok")
