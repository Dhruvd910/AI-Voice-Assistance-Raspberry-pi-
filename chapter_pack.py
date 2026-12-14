"""Chapter Explorer: one chapter of the student's own CBSE book becomes a
picture, a short story, a mind map of its big ideas and five questions -- the
idea of Google's "Learn Your Way" (2026-12-09).

Shared by the device (books in Postgres) and the website (web/backend/
chapters.json, exported from the device with `python chapter_pack.py export`).

    make(klass, subject, title, text, complete) -> pack or None
    pack = {"title", "picture", "story", "ideas": [{"idea", "detail", "emoji"}],
            "questions": [{"prompt", "answer", "options", "why"}]}
The questions go through question_ai.check (a blind second pass must answer
each the same way), so a wrong answer key never reaches a child.
"""
import json
import random
import re

import question_ai

TEXT_CHARS = 7000           # how much of the chapter the writer reads


def band_of(klass):
    k = str(klass)
    return 0 if k.upper() == "KG" else min(6, (int(k) + 1) // 2) if k.isdigit() else 4


SYSTEM = (
    "You turn one chapter of an Indian school textbook into a short, friendly learning pack for a child "
    "of the class given. Everything must be correct and come from the chapter text given. Kind, simple, "
    "clear English; Indian names and places. Reply with JSON only, no other text.")

SHAPE = ('{"title": "the chapter\'s real title, short", '
         '"picture": "one sentence describing ONE picture that shows the chapter\'s main idea, concrete and '
         'child-friendly, no words or labels in it", '
         '"story": "a story of 120 to 170 words in which an Indian child discovers the chapter\'s main idea; '
         'it must teach the real facts of the chapter", '
         '"ideas": [{"idea": "a big idea in 2 to 5 words", "detail": "one short sentence", "emoji": "one emoji"}] '
         '(4 to 6 of them, the chapter\'s most important ideas in order), '
         '"questions": [{"prompt": "...", "answer": "...", "wrong": ["...", "...", "..."], "why": "one short '
         'sentence"}] (exactly 5, from easy to harder, each answerable from the chapter)}')


def messages(klass, subject, title, text):
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Class {klass}, {subject}. Chapter: {title}.\n\nChapter text (parts):\n"
                                        f"{text[:TEXT_CHARS]}\n\nJSON shape: {SHAPE}"}]


def _parse(reply):
    reply = re.sub(r"^```(?:json)?\s*|\s*```$", "", (reply or "").strip())
    start, end = reply.find("{"), reply.rfind("}")
    try:
        return json.loads(reply[start:end + 1]) if 0 <= start < end else None
    except ValueError:
        return None


def validate(raw):
    """The pack in its final shape, or None if any part is missing or odd."""
    if not isinstance(raw, dict):
        return None
    short = lambda v, most: isinstance(v, str) and 0 < len(v.strip()) <= most
    if not (short(raw.get("title"), 80) and short(raw.get("picture"), 300) and short(raw.get("story"), 1400)):
        return None
    if len(raw["story"].split()) < 60:
        return None
    ideas = [i for i in raw.get("ideas") or [] if isinstance(i, dict) and short(i.get("idea"), 40)
             and short(i.get("detail"), 160)][:6]
    if len(ideas) < 3:
        return None
    for i in ideas:
        i["emoji"] = i.get("emoji") if short(i.get("emoji"), 8) else "⭐"
    questions = []
    for q in raw.get("questions") or []:
        options = question_ai._clean_choice(q) if isinstance(q, dict) and short(q.get("prompt"), 220) else None
        if options:
            questions.append({"prompt": q["prompt"].strip(), "answer": options[0], "wrong": options[1:],
                              "why": q.get("why", "") if short(q.get("why"), 200) else ""})
    return {"title": raw["title"].strip(), "picture": raw["picture"].strip(), "story": raw["story"].strip(),
            "ideas": [{k: i[k].strip() for k in ("idea", "detail", "emoji")} for i in ideas],
            "questions": questions}


def make(klass, subject, title, text, complete, tries=2):
    """Write a pack and check its questions; None when it cannot be done well."""
    band = band_of(klass)
    for _ in range(tries):
        try:
            pack = validate(_parse(complete(messages(klass, subject, title, text), 3500)))
        except Exception as exc:
            print(f"[CHAPTER] Could not write ({exc}).", flush=True)
            pack = None
        if not pack:
            continue
        kept = question_ai.check("mix", pack["questions"], complete, min(band, 6))
        if len(kept) >= 3:
            rng = random.Random(pack["title"])
            for q in kept:
                q["options"] = [q["answer"]] + q.pop("wrong")
                rng.shuffle(q["options"])
            pack["questions"] = kept[:5]
            print(f"[CHAPTER] Class {klass} {subject} '{pack['title']}': {len(kept)} questions passed.", flush=True)
            return pack
        print(f"[CHAPTER] Only {len(kept)} questions passed the check; trying again.", flush=True)
    return None


# ----- the device's books (Postgres) -----
def chapters(klass, language="en"):
    """[{subject, chapter, title}] on the shelf for this class."""
    import store
    rows = store.query("""SELECT DISTINCT subject, chapter, title FROM books
                           WHERE class = %s AND chapter IS NOT NULL AND language = %s
                           ORDER BY subject, chapter""", (int(klass), language)) or []
    # Some titles are only the book's file code ("gecu108"): show the chapter number instead.
    good = lambda t: t and not re.fullmatch(r"[a-z]{2,6}\d{2,4}[a-z]?", t.strip().lower())
    return [{"subject": r["subject"], "chapter": r["chapter"],
             "title": r["title"] if good(r["title"]) else f"Chapter {r['chapter']}"} for r in rows]


def chapter_text(klass, subject, chapter, language="en"):
    """About TEXT_CHARS of the chapter, taken from its beginning, middle and end
    so the pack covers the whole chapter rather than its first pages."""
    import store
    rows = store.query("""SELECT c.content FROM book_chunks c JOIN books b ON c.book_id = b.id
                           WHERE b.class = %s AND b.subject = %s AND b.chapter = %s AND b.language = %s
                           ORDER BY c.page, c.id""", (int(klass), subject, int(chapter), language)) or []
    parts = [r["content"] for r in rows]
    if not parts:
        return ""
    step = max(1, len(parts) // 8)
    picked = parts[::step][:10]
    out, size = [], 0
    for part in picked:
        part = part[: max(300, TEXT_CHARS // len(picked))]
        out.append(part)
        size += len(part)
    return "\n...\n".join(out)[:TEXT_CHARS]


def export(path, classes=range(6, 13)):
    """The chapters and their sampled text, for the website (it has no books)."""
    data = []
    for klass in classes:
        for ch in chapters(klass):
            text = chapter_text(klass, ch["subject"], ch["chapter"])
            if len(text) > 800:
                data.append({"class": klass, **ch, "text": text})
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False)
    print(f"{len(data)} chapters -> {path}")


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["export"]:
        import config  # noqa: F401  (database settings from .env)
        export(sys.argv[2])
    else:
        raw = {"title": "Light", "picture": "A girl with a torch in a dark room",
               "story": " ".join(["word"] * 80), "ideas": [{"idea": "Light travels", "detail": "In straight lines.",
                                                           "emoji": "\U0001F526"}] * 3,
               "questions": [{"prompt": "Light travels in?", "answer": "Straight lines",
                              "wrong": ["Circles", "Zigzags", "Waves only"], "why": "Rays."}]}
        pack = validate(raw)
        assert pack and pack["questions"][0]["wrong"] == ["Circles", "Zigzags", "Waves only"]
        assert validate(dict(raw, story="too short")) is None
        assert band_of("7") == 4 and band_of("KG") == 0 and band_of("12") == 6
        print("ok")
