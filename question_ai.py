"""Fresh questions Liza writes herself, checked before any child sees them.

Used by the device (kg_games.py) and the website (web/backend/app.py) alike;
each passes in its own `complete(messages, max_tokens) -> text` and its own
storage for the pools.

There is no study of how often AI-written quiz items for children are wrong,
so nothing goes into a pool unchecked:
  1. shape: valid JSON, the fields there, the answer not among the wrong
     ones, nothing over-long;
  2. maths: a sum in the question is worked out here and must match;
  3. a second, separate pass answers every question WITHOUT being told the
     answer; only the questions where it agrees are kept.

Kinds (game keys), each with its own shape:
  choice     {prompt, answer, wrong[3], why}            blank, odd, india, mix, chats
  truefalse  {text, true}                               facts
  riddle     {clues[3], answer, wrong[3]}               riddle
  story      {title, scenes[4]{text, prompt, answer, wrong[2]}, ending}   story
  word       {word, clue, category}                     rescue
"""
import json
import random
import re
import threading

CLASS_LABEL = ["kindergarten (age 4-5)", "Class 1-2 (age 6-7)", "Class 3-4 (age 8-9)", "Class 5-6 (age 10-11)",
               "Class 7-8 (age 12-13)", "Class 9-10 (age 14-15)", "Class 11-12 (age 16-17)"]

KINDS = {
    "facts": ("truefalse", "science facts from their syllabus, each either clearly true or clearly false "
                           "(about half of each); no trick wording"),
    "blank": ("choice", "English grammar: a sentence with one missing word shown as ___ and the word that fits"),
    "odd": ("choice", "odd one out: the prompt is 'Which one does not belong?'; three options share a clear "
                      "category from science, maths or general knowledge and the answer does not; put the "
                      "category in why"),
    "india": ("choice", "India: history, geography, culture, festivals, science achievements and civics, "
                        "only facts that are settled and not disputed"),
    "mix": ("choice", "a mix: science, maths reasoning (worked out exactly), English words, geography and "
                      "general knowledge, one subject per question, from their school syllabus (CBSE/NCERT)"),
    "riddle": ("riddle", "'Who am I?' / 'What am I?' riddles about animals, objects, places, science ideas or "
                         "famous Indians: three clues, from hardest to easiest"),
    "story": ("story", "a short adventure story for them in four scenes; each scene ends with a small "
                       "question from their syllabus the hero needs answered to go on"),
    "rescue": ("word", "single important words from their syllabus (science, maths, geography, English) to "
                       "guess letter by letter: the word in CAPITAL letters A-Z only, 3 to 12 letters, one "
                       "common spelling, no spaces; a one-line clue that does not contain the word; and a "
                       "one- or two-word category such as Biology or Geography"),
}

SHAPES = {
    "choice": '[{"prompt": "...", "answer": "...", "wrong": ["...", "...", "..."], "why": "one sentence"}]',
    "truefalse": '[{"text": "...", "true": true}]',
    "riddle": '[{"clues": ["hardest clue", "middle clue", "easiest clue"], "answer": "...", '
              '"wrong": ["...", "...", "..."]}]',
    "story": '[{"title": "...", "scenes": [{"text": "two or three sentences", "prompt": "the question", '
             '"answer": "...", "wrong": ["...", "..."]}], "ending": "two sentences"}]',
    "word": '[{"word": "GRAVITY", "clue": "The force that pulls things towards the Earth", "category": "Physics"}]',
}

SYSTEM = (
    "You write questions for Liza, a friendly tutor for Indian school children. Everything must be "
    "correct, kind, safe for children, and pitched exactly at the class given. Use simple, clear English "
    "and Indian names and places where a name is needed. Never ask about anything violent, scary or "
    "about religion beyond festivals. Reply with JSON only, no other text.")


def _parse(text):
    """The JSON array in a reply (it may come in ``` fences)."""
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < start:
        return []
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def _short(value, most=220):
    return isinstance(value, str) and 0 < len(value.strip()) <= most


def _clean_choice(item, wrongs=3):
    if not isinstance(item, dict) or not _short(item.get("answer"), 80):
        return None
    wrong = item.get("wrong")
    if not isinstance(wrong, list) or len(wrong) < wrongs or not all(_short(w, 80) for w in wrong[:wrongs]):
        return None
    options = [item["answer"].strip()] + [w.strip() for w in wrong[:wrongs]]
    if len({o.lower() for o in options}) != len(options):
        return None
    return options


RE_SUM = re.compile(r"(-?\d+(?:\.\d+)?)\s*([+\-−x×*/÷])\s*(-?\d+(?:\.\d+)?)\s*=?\s*\??\s*$")


def _maths_ok(prompt, answer):
    """If the question is a plain sum, the answer must be its value."""
    m = RE_SUM.search(prompt or "")
    if not m:
        return True
    a, op, b = float(m.group(1)), m.group(2), float(m.group(3))
    value = {"+": a + b, "-": a - b, "−": a - b, "x": a * b, "×": a * b, "*": a * b,
             "/": a / b if b else None, "÷": a / b if b else None}[op]
    try:
        return value is not None and abs(float(re.sub(r"[^\d.\-]", "", answer)) - value) < 1e-6
    except ValueError:
        return False


def validate(kind, items):
    """Only well-formed items of this kind."""
    shape = KINDS[kind][0]
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if shape == "truefalse":
            if _short(item.get("text"), 160) and isinstance(item.get("true"), bool):
                out.append({"text": item["text"].strip(), "true": item["true"]})
        elif shape == "choice":
            options = _clean_choice(item)
            if options and _short(item.get("prompt")) and _maths_ok(item["prompt"], item["answer"]):
                out.append({"prompt": item["prompt"].strip(), "answer": options[0], "wrong": options[1:],
                            "why": item.get("why", "").strip()[:200] if isinstance(item.get("why"), str) else ""})
        elif shape == "word":
            word = str(item.get("word", "")).strip().upper()
            clue = item.get("clue")
            if (re.fullmatch(r"[A-Z]{3,12}", word) and _short(clue, 160) and word.lower() not in clue.lower()):
                category = item.get("category") if _short(item.get("category"), 24) else "Word"
                out.append({"word": word, "clue": clue.strip(), "category": category.strip()})
        elif shape == "riddle":
            options = _clean_choice(item)
            clues = item.get("clues")
            if options and isinstance(clues, list) and len(clues) >= 3 and all(_short(c, 160) for c in clues[:3]):
                out.append({"clues": [c.strip() for c in clues[:3]], "answer": options[0], "wrong": options[1:]})
        else:   # story
            scenes = item.get("scenes")
            if not (_short(item.get("title"), 60) and _short(item.get("ending"), 400)
                    and isinstance(scenes, list) and len(scenes) >= 3):
                continue
            good = []
            for scene in scenes[:4]:
                options = _clean_choice(scene, wrongs=2)
                if not (options and _short(scene.get("text"), 400) and _short(scene.get("prompt"))
                        and _maths_ok(scene["prompt"], scene["answer"])):
                    break
                good.append({"text": scene["text"].strip(), "prompt": scene["prompt"].strip(),
                             "answer": options[0], "wrong": options[1:]})
            if len(good) == len(scenes[:4]):
                out.append({"title": item["title"].strip(), "scenes": good, "ending": item["ending"].strip()})
    return out


def _questions_of(kind, item):
    """(prompt, options, answer) for each question an item asks, for the check."""
    shape = KINDS[kind][0]
    if shape == "truefalse":
        return [(f"True or false: {item['text']}", ["true", "false"], "true" if item["true"] else "false")]
    if shape == "choice":
        return [(item["prompt"], [item["answer"]] + item["wrong"], item["answer"])]
    if shape == "riddle":
        return [(" ".join(item["clues"]) + " Who or what am I?", [item["answer"]] + item["wrong"], item["answer"])]
    if shape == "word":
        return [(f"Clue: {item['clue']} ({item['category']}, {len(item['word'])} letters). What is the word? "
                 "Answer with the word in capital letters.", [], item["word"])]
    return [(s["prompt"], [s["answer"]] + s["wrong"], s["answer"]) for s in item["scenes"]]


def check(kind, items, complete, band):
    """Keep only the items a second, blind pass answers the same way."""
    asks = []
    for i, item in enumerate(items):
        for prompt, options, answer in _questions_of(kind, item):
            shown = list(options)
            random.shuffle(shown)
            asks.append((i, prompt, shown, answer))
    if not asks:
        return []
    listing = "\n".join(f"{n + 1}. {prompt}" + (f"  Options: {' | '.join(shown)}" if shown else "")
                         for n, (_i, prompt, shown, _a) in enumerate(asks))
    messages = [{"role": "system", "content": "You are a careful teacher checking a quiz for "
                 f"{CLASS_LABEL[band]}. Answer every question yourself. Reply with JSON only: "
                 'a list like [{"n": 1, "answer": "the exact option text"}]. If a question is '
                 'wrong, unclear, or has more than one right option, answer "BAD".'},
                {"role": "user", "content": listing}]
    try:
        replies = _parse(complete(messages, 1500))
    except Exception as exc:
        print(f"[AI-Q] Check failed ({exc}).", flush=True)
        return []
    said = {r.get("n"): str(r.get("answer", "")).strip().lower() for r in replies if isinstance(r, dict)}
    bad = set()
    for n, (i, _prompt, _shown, answer) in enumerate(asks):
        if said.get(n + 1) != answer.strip().lower():
            bad.add(i)
    return [item for i, item in enumerate(items) if i not in bad]


def generate(kind, band, complete, avoid=(), n=10, about=None, topic=None):
    """New, checked items of one kind for one class band. `about` is a list of
    topics to ask about (the "From our chats" round); `topic` is the one the
    child chose for Make a Game (already cleaned by game_bank.clean_topic)."""
    shape = KINDS[kind][0] if kind in KINDS else "choice"
    what = KINDS[kind][1] if kind in KINDS else KINDS["mix"][1]
    if topic:
        what = (f"questions about \"{topic}\", the topic the child chose: interesting facts, ideas and words "
                "about it at their class level, one idea per question, from easy to a little harder. If the "
                "topic is not suitable for a child, write questions about a nearby suitable topic instead")
    if about:
        what = ("questions about these things the child talked about with Liza recently (one or two "
                f"questions each, factual, at their level): {'; '.join(about)}")
    count = 2 if shape == "story" else n
    avoid_text = ("\nDo NOT repeat or closely copy any of these, which they have already had:\n- "
                  + "\n- ".join(list(avoid)[-40:])) if avoid else ""
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Write {count} new items for {CLASS_LABEL[band]}: {what}. "
                 f"Make them varied and interesting, never the obvious textbook first example."
                 f"{avoid_text}\nJSON shape: {SHAPES[shape]}"}]
    try:
        raw = _parse(complete(messages, 3500 if shape == "story" else 2500))
    except Exception as exc:
        print(f"[AI-Q] Could not write {kind} for band {band} ({exc}).", flush=True)
        return []
    items = validate(kind if kind in KINDS else "mix", raw)
    kept = check(kind if kind in KINDS else "mix", items, complete, band)
    print(f"[AI-Q] {kind} band {band}: {len(raw)} written, {len(items)} well-formed, {len(kept)} passed the check.",
          flush=True)
    return kept


def describe(kind, item):
    """One line that identifies an item, for "do not repeat" and for no-repeat keys."""
    shape = KINDS.get(kind, KINDS["mix"])[0]
    if shape == "truefalse":
        return item["text"]
    if shape == "riddle":
        return item["answer"] + ": " + item["clues"][-1]
    if shape == "story":
        return item["title"]
    if shape == "word":
        return item["word"]
    return item["prompt"]


# ----- pools: kept by the caller's storage, shared by all children of a band -----
POOL_MIN = {"story": 4, "riddle": 15}     # refill below this many unseen (default 20)
POOL_MAX = 300
_busy = set()
_lock = threading.Lock()


def refill_later(kind, band, load, save, complete, unseen_count):
    """Top the pool up in the background when this child has few unseen left."""
    if unseen_count >= POOL_MIN.get(kind, 20):
        return
    key = (kind, band)
    with _lock:
        if key in _busy:
            return
        _busy.add(key)

    def work():
        try:
            pool = load(kind, band)
            new = generate(kind, band, complete, avoid=[describe(kind, i) for i in pool])
            have = {describe(kind, i).lower() for i in pool}
            pool += [i for i in new if describe(kind, i).lower() not in have]
            save(kind, band, pool[-POOL_MAX:])
        finally:
            with _lock:
                _busy.discard(key)
    threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    # The checks, with no network: shape, maths, and the blind-answer pass.
    good = {"prompt": "What is 7 × 8?", "answer": "56", "wrong": ["54", "48", "64"], "why": "7 eights are 56."}
    wrong_sum = {"prompt": "What is 7 × 8?", "answer": "54", "wrong": ["56", "48", "64"]}
    dup = {"prompt": "Pick one", "answer": "A", "wrong": ["a", "B", "C"]}
    assert len(validate("mix", [good, wrong_sum, dup, "junk"])) == 1
    assert validate("facts", [{"text": "Water boils at 100 C at sea level.", "true": True}, {"text": "x"}])[0]["true"]
    story = {"title": "Space trip", "ending": "They got home.", "scenes": [
        {"text": "Asha flies to Mars.", "prompt": "Which planet is red?", "answer": "Mars", "wrong": ["Venus", "Earth"]}] * 4}
    assert len(validate("story", [story])) == 1
    fake = lambda messages, most: json.dumps([{"n": 1, "answer": "56"}, {"n": 2, "answer": "BAD"}])
    other = dict(good, prompt="What is 6 × 9?", answer="54", wrong=["56", "48", "64"])
    assert check("mix", validate("mix", [good, other]), fake, 3) == validate("mix", [good])
    assert _parse("```json\n[1, 2]\n```") == [1, 2]
    words = validate("rescue", [{"word": "gravity", "clue": "The pull of the Earth", "category": "Physics"},
                                {"word": "SUN", "clue": "The sun shines", "category": "Space"},
                                {"word": "TWO WORDS", "clue": "x", "category": "y"}])
    assert words == [{"word": "GRAVITY", "clue": "The pull of the Earth", "category": "Physics"}], words
    assert describe("rescue", words[0]) == "GRAVITY"
    print("ok")
