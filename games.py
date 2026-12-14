"""Games: learning by play, for KG to Class 12 (more in game_bank.py). Shared by the device
(kg_games.py) and the website (web/backend: /api/games/*, js/screens/games.js).

Four games, each pitched by class band and nudged by level:
  pop    Number Pop -- bubbles float up; tap the one that answers the sum.
  words  Word Builder -- tap the letters in order to make the word.
  pairs  Memory Match -- turn over cards two at a time to find pairs.
  sort   Sort It -- send each thing to the basket it belongs in.

What the research on children's games says, and what is taken from it here:
five levels a child climbs one by one (two stars on a level opens the next,
any open level can be replayed), each harder than the last in ways they can
see (level_plan); stars are earned for skill, not time spent;
coins add up; a personal best and a daily streak instead of a leaderboard
(no child is ranked against another); and a streak that survives a day off.

A round is plain data, so both screens draw the same thing. Every played
round is one progress row: kind "game", topic = game key, score/out_of, and
detail "level N" -- from which summary() works out the open levels, stars and coins.
"""
import random
from datetime import datetime, timedelta

import game_bank
import kg_content

GAMES = [
    # key, title, subtitle, picture, colour
    ("pop", "Number Pop", "Pop the right answer", "\U0001F388", "#E11D48"),
    ("words", "Word Builder", "Make the word", "\U0001F524", "#2563EB"),
    ("pairs", "Memory Match", "Find the pairs", "\U0001F0CF", "#7C3AED"),
    ("sort", "Sort It", "Into the right basket", "\U0001F9FA", "#059669"),
]
LEVELS = 5
POP_QUESTIONS = 8
WORDS_PER_ROUND = 5
SORT_ITEMS = 10


def band(class_value):
    """0 KG, 1 Class 1-2, 2 Class 3-4, 3 Class 5-6, 4 Class 7-8,
    5 Class 9-10, 6 Class 11-12."""
    text = str(class_value or "").upper()
    if text in ("KG", "LKG", "UKG", "NURSERY", ""):
        return 0
    try:
        n = int(text)
    except ValueError:
        return 1
    return min(6, (n + 1) // 2)


def _classic(class_value):
    """The four hand-built games stop at the Class 5-6 band."""
    return min(band(class_value), 3)


def stars(score, out_of):
    """0-3 stars for a round: a share right, not time played."""
    share = score / out_of if out_of else 0
    return 3 if share >= 0.9 else 2 if share >= 0.7 else 1 if share >= 0.5 else 0


LEVEL_NAMES = ["Starter", "Easy", "Medium", "Hard", "Champion"]
PASS_STARS = 2        # stars on a level that open the next one


def next_level(level, score, out_of):
    """The level a strong round opens: the next one, at two stars or more."""
    return min(LEVELS, level + 1) if stars(score, out_of) >= PASS_STARS else level


def level_plan(level, b):
    """What makes each level harder than the one before, for class band b:
    fewer answers to pick from at the start, questions from the class below
    (level 1) or above (4 and 5), and a clock on the top two."""
    level = max(1, min(LEVELS, int(level)))
    options = ({1: 2, 2: 3, 3: 3, 4: 4, 5: 4} if b == 0 else {1: 3, 2: 3, 3: 4, 4: 5, 5: 5})[level]
    shift, share = {1: (-1, 0.5), 4: (1, 0.3), 5: (1, 0.5)}.get(level, (0, 0))
    per_question = {4: 0 if b == 0 else 15, 5: 15 if b == 0 else 10}.get(level, 0)
    return {"options": options, "shift": shift, "share": share, "per_question": per_question}


LEVEL_LINES = ["Easy questions to start", "Your class level", "Trickier, more to pick from",
               "Harder questions", "The toughest ones"]


def level_line(level, b, timed=True):
    """One short line for the level screen: what this level is like."""
    line = LEVEL_LINES[level - 1]
    if timed and level_plan(level, b)["per_question"]:
        line += ", fast clock" if level == LEVELS else ", with a clock"
    return line


def summary(rows):
    """From progress rows (newest first), per game:
    level   the highest level open (the one to play next)
    stars   best stars on each level, [level 1, ..., level 5]
    best, plays
    and the coins (every star ever earned in a game). Rows from before
    levels had to be opened count too: a level they once played is open."""
    out = {key: {"level": 1, "stars": [0] * LEVELS, "best": 0, "plays": 0} for key in ALL_KEYS}
    coins = 0
    for row in rows:
        if row.get("kind") == "quiz":     # the daily quiz earns double
            coins += 2 * stars(row.get("score") or 0, row.get("out_of") or 0)
            continue
        if row.get("kind") != "game" or row.get("topic") not in out:
            continue
        game = out[row["topic"]]
        score, of = row.get("score") or 0, row.get("out_of") or 0
        earned = stars(score, of)
        coins += earned
        game["plays"] += 1
        game["best"] = max(game["best"], score * 100 // of if of else 0)
        try:
            played = max(1, min(LEVELS, int(str(row.get("detail") or "level 1").split()[-1])))
        except ValueError:
            played = 1
        game["stars"][played - 1] = max(game["stars"][played - 1], earned)
        game["level"] = max(game["level"], played, next_level(played, score, of))
    return {"games": out, "coins": coins}


# ----- Number Pop -----
def _pop_question(b, level, rng):
    """(question, answer as text)."""
    if b == 0:
        kind = rng.random()
        if kind < 0.2:
            n = rng.randint(2, 4 + 2 * level)
            return f"What comes before {n}?", str(n - 1)
        if kind < 0.35:
            a, c = rng.randint(1, 3), rng.randint(1, 2 + level // 2)
            thing = rng.choice(["\U0001F34E", "\U0001F36C", "\U0001F41D", "\u26BD"])
            return f"{thing * a}  +  {thing * c}  = ?", str(a + c)
        if kind < 0.45:
            animal, legs = rng.choice([("\U0001F414", 2), ("\U0001F415", 4), ("\U0001F41C", 6),
                                       ("\U0001F577\uFE0F", 8), ("\U0001F986", 2), ("\U0001F404", 4)])
            return f"How many legs does {animal} have?", str(legs)
        if rng.random() < 0.5:
            n = rng.randint(1, 3 + level)
            thing = rng.choice(["\U0001F34E", "⭐", "\U0001F41F", "\U0001F388", "\U0001F697"])
            return f"How many?  {thing * n}", str(n)
        n = rng.randint(1, 4 + 2 * level)
        return f"What comes after {n}?", str(n + 1)
    if b == 1:
        top = 10 * level
        a, c = rng.randint(1, top), rng.randint(1, top)
        if rng.random() < 0.5:
            return f"{a} + {c} = ?", str(a + c)
        a, c = max(a, c), min(a, c)
        return f"{a} − {c} = ?", str(a - c)
    if b == 2:
        a, c = rng.randint(2, 4 + level), rng.randint(2, 10)
        if rng.random() < 0.6:
            return f"{a} × {c} = ?", str(a * c)
        return f"{a * c} ÷ {a} = ?", str(c)
    kind = rng.choice(["fraction", "percent", "square", "decimal"])
    if kind == "fraction":
        d = rng.choice([2, 3, 4, 5])
        n = d * rng.randint(2, 4 + 2 * level)
        return f"1/{d} of {n} = ?", str(n // d)
    if kind == "percent":
        p = rng.choice([10, 20, 25, 50])
        n = rng.choice([40, 60, 80, 100, 120, 200]) * (1 if level < 3 else 2)
        return f"{p}% of {n} = ?", str(n * p // 100)
    if kind == "square":
        n = rng.randint(2, 6 + level)
        return f"{n}² = ?", str(n * n)
    a, c = rng.randint(1, 9 * level) / 10, rng.randint(1, 9) / 10
    return f"{a:g} + {c:g} = ?", f"{a + c:.1f}".rstrip("0").rstrip(".")


def _near(answer, rng, count=5):
    """Wrong answers close to the right one, never negative, never repeated."""
    try:
        value = float(answer)
    except ValueError:
        return []
    decimal = "." in answer
    out = set()
    # Bounded: near 0 there are only a few non-negative neighbours at these
    # steps, and an unbounded loop here froze the game (answer "0").
    for _ in range(200):
        if len(out) >= count:
            break
        step = rng.choice([1, 2, 3, 4, 5, 10]) * (0.1 if decimal else 1) * rng.choice([-1, 1])
        wrong = value + step
        text = (f"{wrong:.1f}".rstrip("0").rstrip(".") if decimal else str(int(wrong)))
        if wrong >= 0 and text != answer:
            out.add(text)
    return sorted(out)


def pop_round(class_value, level=1, seed=None):
    rng = random.Random(seed)
    b, questions = _classic(class_value), []
    while len(questions) < POP_QUESTIONS:
        question, answer = _pop_question(b, level, rng)
        if any(q["question"] == question for q in questions):
            continue
        choices = [answer] + _near(answer, rng)
        rng.shuffle(choices)
        questions.append({"question": question, "answer": answer, "choices": choices})
    return {"game": "pop", "level": level, "questions": questions}


# ----- Word Builder -----
# Classes 3-6: the clue is a meaning, not a picture.
CLUE_WORDS = [
    ("ocean", "A very big body of salt water"), ("planet", "Earth is one of these"),
    ("forest", "A big place full of trees"), ("bridge", "It takes a road over a river"),
    ("desert", "A dry, sandy place"), ("island", "Land with water all around it"),
    ("energy", "What you need to do work"), ("shadow", "It forms when light is blocked"),
    ("magnet", "It pulls iron towards it"), ("thirsty", "How you feel when you need water"),
    ("library", "A place full of books to borrow"), ("weather", "Rain, sun, wind and clouds"),
    ("insect", "A small animal with six legs"), ("liquid", "Water and milk are this"),
    ("triangle", "A shape with three sides"), ("volcano", "A mountain that can erupt"),
    ("habitat", "The home of an animal or plant"), ("oxygen", "The gas we breathe in"),
    ("calendar", "It shows the days and months"), ("fraction", "A part of a whole, like 1/2"),
    ("journey", "A long trip"), ("ancient", "Very, very old"),
    ("gravity", "It pulls things down to the ground"), ("harvest", "Cutting and gathering crops"),
    ("orbit", "The path of a planet round the Sun"), ("predator", "An animal that hunts others"),
    ("pollution", "Dirt in the air, water or land"), ("vertebrate", "An animal with a backbone"),
]


def words_round(class_value, level=1, seed=None):
    rng = random.Random(seed)
    b = _classic(class_value)
    if b <= 1:
        longest = 3 + (b * 2) + (level >= 3)
        bank = [(w["word"], w["hint"]) for w in kg_content.SPELLING_WORDS if len(w["word"]) <= longest]
        bank += [(word.lower(), picture) for letter, words in kg_content.ALPHABET_WORDS.items()
                 for word, picture in words if word.isalpha() and len(word) <= longest]
    else:
        longest = 6 + (b - 2) * 2 + level // 2
        bank = [(w, c) for w, c in CLUE_WORDS if len(w) <= longest]
    picked = rng.sample(bank, min(WORDS_PER_ROUND, len(bank)))
    out = []
    for word, clue in picked:
        letters = list(word.upper())
        # From level 3 up, two letters that are not in the word.
        spare = [c for c in "AEIOURSTLNMPDK" if c not in letters]
        letters += rng.sample(spare, 2 if level >= 3 else 0)
        rng.shuffle(letters)
        out.append({"word": word.upper(), "clue": clue, "letters": letters})
    return {"game": "words", "level": level, "words": out}


# ----- Memory Match -----
OPPOSITES = [("Hot", "Cold"), ("Big", "Small"), ("Fast", "Slow"), ("Happy", "Sad"),
             ("Day", "Night"), ("Up", "Down"), ("Open", "Close"), ("Early", "Late"),
             ("Strong", "Weak"), ("Light", "Heavy"), ("Push", "Pull"), ("Full", "Empty")]
FRACTIONS = [("1/2", "0.5"), ("1/4", "0.25"), ("3/4", "0.75"), ("1/5", "0.2"),
             ("1/10", "0.1"), ("2/5", "0.4"), ("3/10", "0.3"), ("1/100", "0.01")]


def pairs_round(class_value, level=1, seed=None):
    rng = random.Random(seed)
    b = _classic(class_value)
    count = min(8, 3 + b + (level + 1) // 2)
    if b == 0:
        letters = rng.sample(sorted(k for k, v in kg_content.ALPHABET_WORDS.items() if v), count)
        pairs = [(letter, rng.choice(kg_content.ALPHABET_WORDS[letter])[1]) for letter in letters]
    elif b == 1:
        pool = OPPOSITES if rng.random() < 0.5 else [(str(n), "●" * n) for n in range(1, 10)]
        pairs = rng.sample(pool, count)
    elif b == 2:
        facts = {(a, c) for a in range(2, 6 + level) for c in range(2, 11)}
        chosen, used = [], set()
        for a, c in rng.sample(sorted(facts), len(facts)):
            if a * c not in used:
                used.add(a * c)
                chosen.append((f"{a}×{c}", str(a * c)))
            if len(chosen) == count:
                break
        pairs = chosen
    else:
        pool = FRACTIONS + [(f"{p}%", f"{p / 100:g}") for p in (5, 15, 35, 60, 80)]
        pairs = rng.sample(pool, count)
    cards = [{"pair": i, "face": face} for i, pair in enumerate(pairs) for face in pair]
    rng.shuffle(cards)
    return {"game": "pairs", "level": level, "cards": cards, "pairs": len(pairs)}


# ----- Sort It -----
# (left basket, right basket, [(thing, 0 = left / 1 = right)])
SORTS = [
    [("Animals", "Fruits", [(p, 0) for p in "\U0001F436\U0001F431\U0001F42E\U0001F418\U0001F981\U0001F430\U0001F986\U0001F992"]
      + [(p, 1) for p in "\U0001F34E\U0001F34C\U0001F347\U0001F34A\U0001F353\U0001F96D\U0001F349\U0001F350"]),
     ("Big", "Small", [(p, 0) for p in "\U0001F418\U0001F433\U0001F692\U0001F3E0\U0001F333\U0001F992"]
      + [(p, 1) for p in "\U0001F41C\U0001F41D\U0001F34F\U0001F511\U0001F95A\U0001F41E"])],
    [("Living", "Non-living", [(w, 0) for w in ("Tree", "Dog", "Bird", "Fish", "Flower", "Baby", "Ant", "Cow")]
      + [(w, 1) for w in ("Rock", "Chair", "Car", "Book", "Spoon", "Ball", "Pencil", "Cup")]),
     ("Odd", "Even", [(str(n), n % 2) for n in range(1, 41)])],
    [("Noun", "Verb", [(w, 0) for w in ("Table", "River", "Teacher", "City", "Garden", "Pencil", "Bread", "Kite")]
      + [(w, 1) for w in ("Run", "Write", "Sing", "Jump", "Think", "Eat", "Swim", "Read")]),
     ("Solid", "Liquid", [(w, 0) for w in ("Ice", "Stone", "Wood", "Coin", "Brick", "Sugar", "Glass", "Salt")]
      + [(w, 1) for w in ("Water", "Milk", "Oil", "Juice", "Honey", "Ink", "Rain", "Tea")])],
    [("Prime", "Not prime", [(str(n), 0 if all(n % d for d in range(2, n)) else 1) for n in range(2, 60)]),
     ("Renewable", "Not renewable", [(w, 0) for w in ("Sunlight", "Wind", "Water flow", "Biogas", "Tides", "Wood")]
      + [(w, 1) for w in ("Coal", "Petrol", "Natural gas", "Diesel", "Uranium", "Kerosene")]),
     ("Herbivore", "Carnivore", [(w, 0) for w in ("Cow", "Deer", "Rabbit", "Elephant", "Goat", "Horse", "Giraffe")]
      + [(w, 1) for w in ("Lion", "Tiger", "Wolf", "Eagle", "Shark", "Leopard", "Crocodile")])],
]


def sort_round(class_value, level=1, seed=None):
    rng = random.Random(seed)
    b = _classic(class_value)
    left, right, things = rng.choice(SORTS[b])
    # Even shares of each basket, so guessing one side all round scores half.
    each = SORT_ITEMS // 2
    picked = (rng.sample([t for t in things if t[1] == 0], min(each, sum(t[1] == 0 for t in things)))
              + rng.sample([t for t in things if t[1] == 1], min(each, sum(t[1] == 1 for t in things))))
    rng.shuffle(picked)
    # Faster drops at higher levels: how long one thing takes to fall, in ms.
    return {"game": "sort", "level": level, "baskets": [left, right],
            "items": [{"thing": t, "side": s} for t, s in picked],
            "fall_ms": 6000 - 800 * (level - 1)}


ROUNDS = {"pop": pop_round, "words": words_round, "pairs": pairs_round, "sort": sort_round}


ALL_KEYS = list(ROUNDS) + list(game_bank.EXTRA)


def _raw_round(game, class_value, level, seed=None):
    if game in game_bank.EXTRA:
        b = band(class_value)
        data = game_bank.make(game, b, level, seed)
        title, _sub, picture, category, bands, _maker = game_bank.EXTRA[game]
        # Level 1 borrows from the class below, 4 and 5 from the class above.
        plan = level_plan(level, b)
        other = b + plan["shift"]
        field = next((f for f in ITEM_LISTS if isinstance(data.get(f), list)), None)
        if plan["shift"] and other in bands and field:
            items = data[field]
            take = int(len(items) * plan["share"])
            try:
                extra = game_bank.make(game, other, level, seed).get(field) or []
            except Exception:       # a game with no questions for that band
                extra = []
            have = {item_key(i) for i in items}
            extra = [i for i in extra if item_key(i) not in have][:take]
            if extra:
                keep = items[:len(items) - len(extra)]
                # Easy ones first on level 1, the stretch ones last on 4 and 5.
                data[field] = extra + keep if plan["shift"] < 0 else keep + extra
    else:
        data = {"engine": game, **ROUNDS[game](class_value, level, seed)}
        _k, title, _sub, picture, _c = next(g for g in GAMES if g[0] == game)
        category = game_bank.CLASSIC[game]
    colour = next(c for k, _n, _p, c in game_bank.CATEGORIES if k == category)
    return {**data, "title": title, "picture": picture, "colour": colour}


ITEM_LISTS = ("questions", "statements", "rounds", "words", "items", "stories", "puzzles", "songs", "moves", "steps")


def item_key(item):
    """What makes two questions the same question, as a short string."""
    import hashlib
    import json
    core = {k: item.get(k) for k in ("prompt", "text", "word", "thing", "picture", "answer", "clues", "title",
                                     "secret_name", "name")}       # "name": a Music Time song
    return hashlib.md5(json.dumps(core, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:12]


def fresh_round(game, class_value, level, seen=(), seed=None, tries=12):
    """A round of things this child has not seen yet (seen: item keys).
    Draws more rounds until it has enough new ones; only when the pool is
    spent does it let old ones back in. Returns (round, keys it uses)."""
    rng = random.Random(seed)
    data = _raw_round(game, class_value, level, rng.random())
    field = next((f for f in ITEM_LISTS if isinstance(data.get(f), list)), None)
    if field is None or data.get("engine") == "lesson":     # a lesson's steps belong together
        return data, []
    want = len(data[field])
    seen = set(seen)
    fresh, keys = [], []
    batch = data[field]
    for attempt in range(tries):
        if attempt:
            batch = _raw_round(game, class_value, level, rng.random())[field]
        for item in batch:
            key = item_key(item)
            if key not in seen and key not in keys:
                fresh.append(item)
                keys.append(key)
            if len(fresh) == want:
                break
        if len(fresh) == want:
            break
    for item in data[field]:                 # the pool is spent: fill up with old ones
        if len(fresh) >= want:
            break
        key = item_key(item)
        if key not in keys:
            fresh.append(item)
            keys.append(key)
    data[field] = fresh
    return data, keys


def add_twists(data, class_value, level, rng):
    """Surprises, so no two rounds play the same:
    a lucky question worth double, sometimes a harder boss question to
    finish, sometimes a beat-the-clock round."""
    engine = data.get("engine")
    field = next((f for f in ITEM_LISTS if isinstance(data.get(f), list)), None)
    if field is None or engine in ("pairs", "sort", "guess", "story", "tug", "board", "say", "jigsaw", "music", "move", "lesson"):
        return data
    items = data[field]
    for item in items:
        item.setdefault("points", 1)
    if len(items) >= 4 and rng.random() < 0.7:
        lucky = items[rng.randrange(len(items) - 1)]
        lucky["bonus"], lucky["points"] = "lucky", 2
    if engine in ("choice", "pop") and data.get("game") not in ("quiz", "chats", "riddle", "mix", "make") and rng.random() < 0.5:
        harder = _raw_round(data["game"], class_value, min(LEVELS, level + 2), rng.random()).get(field) or []
        have = {item_key(i) for i in items}
        boss = next((dict(i) for i in harder if item_key(i) not in have), None)
        if boss:
            boss["bonus"], boss["points"] = "boss", 2
            items[-1] = boss
    if engine == "choice" and level == 3 and not data.get("seconds") and rng.random() < 0.25:
        data["clock"] = 20 + 8 * len(items)       # beat the clock: the whole round
    return data


NO_CLOCK = ("riddle", "chats", "quiz", "make")     # clue by clue, or questions about them
NO_LEVELS = ("quiz", "chats", "make")       # one-off rounds: no level map


def apply_level(data, class_value, level, rng):
    """level_plan on a made round: trim the answers to pick from, and the
    clock on levels 4 and 5."""
    plan = level_plan(level, band(class_value))
    data["level_name"] = LEVEL_NAMES[level - 1]
    if data.get("engine") not in ("choice", "tug"):
        return data
    for q in data.get("questions", []):
        options = q.get("options")
        if not isinstance(options, list) or options == ["<", "=", ">"] or q.get("answer") not in options:
            continue
        wrong = [o for o in options if o != q["answer"]]
        if len(wrong) >= plan["options"]:
            keep = set(map(str, rng.sample(wrong, plan["options"] - 1)))
            q["options"] = [o for o in options if o == q["answer"] or str(o) in keep]
    if plan["per_question"] and data.get("engine") == "choice" and data.get("game") not in NO_CLOCK \
            and data.get("questions"):
        data["clock"] = 10 + plan["per_question"] * len(data["questions"])
    return data


FIXABLE = ("choice", "truefalse", "pop", "bee", "rescue", "tug", "board", "words", "order")


def fix_round(data, missed):
    """"Fix my mistakes": a practice round of only the ones they got wrong,
    with no clock and no bonuses. It is practice: it opens no level and wins
    no sticker (the screens see "practice")."""
    field = next((f for f in ITEM_LISTS if isinstance(data.get(f), list)), None)
    if field is None or data.get("engine") not in FIXABLE or not missed:
        return None
    out = {k: v for k, v in data.items() if k not in ("clock", "keys", "ends")}
    out[field] = [{k: v for k, v in item.items() if k not in ("bonus", "points")} for item in missed]
    out["engine"] = "choice" if data["engine"] in ("tug", "board") else data["engine"]
    out["practice"] = True
    if out["engine"] == "truefalse":
        out["seconds"] = max(int(out.get("seconds") or 0), 12 * len(missed))
    return out



# ---------------------------------------------- yesterday's tricky one
# Like a tutor who phones and remembers (Callee Me): the questions a child
# missed are kept in a little book, and the next day Liza offers one more go.
# book = {"items": [{"game", "day", "q"}], "offered": "YYYY-MM-DD"}
TRICKY_KEEP = 30


def tricky_items(missed):
    """The missed questions worth asking another day, in choice shape: a
    question, its answer and the choices (a story scene keeps its picture)."""
    out = []
    for m in missed or []:
        if not isinstance(m, dict) or not m.get("prompt") or not m.get("answer"):
            continue
        options = list(m.get("options") or [m["answer"]] + list(m.get("wrong") or []))
        if len(options) < 2 or m["answer"] not in options:
            continue
        keep = {k: m[k] for k in ("prompt", "answer", "why", "visual", "option_pictures", "stack", "picture")
                if m.get(k)}
        keep["options"] = options
        out.append(keep)
    return out


def remember_tricky(book, game, missed, today):
    items = [{"game": game, "day": today, "q": q} for q in tricky_items(missed)]
    book = dict(book or {})
    book["items"] = (items + list(book.get("items") or []))[:TRICKY_KEEP]
    return book


def tricky_offer(book, today):
    """Up to three from the latest earlier day, from one game, once a day:
    {"day", "game", "round"} -- or None."""
    if not book or book.get("offered") == today:
        return None
    earlier = [it for it in book.get("items") or [] if it.get("day", "") < today]
    if not earlier:
        return None
    first = earlier[0]
    pick = [it["q"] for it in earlier if it["day"] == first["day"] and it["game"] == first["game"]][:3]
    return {"day": first["day"], "game": first["game"],
            "round": {"engine": "choice", "questions": pick, "practice": True}}


def tricky_done(book, today, day, game, played):
    """Offered today; and if they played it, those questions leave the book."""
    book = dict(book or {})
    book["offered"] = today
    if played:
        book["items"] = [it for it in book.get("items") or [] if not (it["day"] == day and it["game"] == game)]
    return book

# ----- the word book: Say It words come back after 1, 3, 7 and 14 days -----
# Kept inside the tricky book (one file / one row per child, already saved by
# the Pi and the website), under "words" and "log".
WORD_GAPS = (1, 3, 7, 14)
LOG_DAYS = 8


def _day_after(today, days):
    from datetime import date, timedelta
    return (date.fromisoformat(today) + timedelta(days=days)).isoformat()


def word_result(book, word, stars, today, picture=""):
    """After a word in Say It (its best go). Said well and not in the book: a
    new word learned. Said badly: into the book, back tomorrow. A book word
    said well moves on a box, and leaves the book after the last one."""
    book = dict(book or {})
    words = dict(book.get("words") or {})
    log = {d: dict(v) for d, v in (book.get("log") or {}).items() if d > _day_after(today, -LOG_DAYS)}
    day = log.setdefault(today, {})
    key = word.lower()
    entry = words.get(key)
    if stars >= 2:
        if entry is None:
            day["good"] = list(dict.fromkeys((day.get("good") or []) + [word]))
        else:
            box = entry["box"] + 1
            if box >= len(WORD_GAPS):
                del words[key]
                day["mastered"] = list(dict.fromkeys((day.get("mastered") or []) + [word]))
            else:
                words[key] = dict(entry, box=box, due=_day_after(today, WORD_GAPS[box]))
            day["good"] = list(dict.fromkeys((day.get("good") or []) + [word]))
    else:
        words[key] = {"word": word, "picture": picture or "", "box": 0, "due": _day_after(today, WORD_GAPS[0])}
        day["practise"] = list(dict.fromkeys((day.get("practise") or []) + [word]))
    book["words"], book["log"] = words, log
    return book


def words_due(book, today, most=3):
    """Book words whose day has come, the longest waiting first."""
    due = [w for w in (book or {}).get("words", {}).values() if w.get("due", "") <= today]
    return sorted(due, key=lambda w: w["due"])[:most]


def with_review(data, book, today):
    """A Say It round with the words due today first (marked "review")."""
    due = words_due(book, today)
    if data.get("engine") != "say" or not due:
        return data
    have = {d["word"].lower() for d in due}
    rest = [w for w in data["words"] if w["word"].lower() not in have]
    data = dict(data, words=[{"word": d["word"], "picture": d.get("picture", ""), "points": 3, "review": True}
                             for d in due] + rest[:len(data["words"]) - len(due)])
    return data


# ----- the report for parents (sent by WhatsApp: a wa.me link / QR code) -----
KIND_NAMES = {"game": ("game", "games"), "quiz": ("daily quiz", "daily quizzes"), "story": ("story", "stories"),
              "letters": ("letter", "letters"), "trace": ("tracing", "tracing"),
              "workbook": ("workbook page", "workbook pages"), "lesson": ("topic", "topics")}


def parent_report(name, rows, book, today, day_name=""):
    """Today in a few lines for a parent: what was done, words said well,
    words to practise, and one thing to try at home."""
    name = name or "your child"
    mine = [r for r in rows or [] if str(r.get("created_at") or "")[:10] == today and r.get("kind") != "sticker"]
    kinds = {}
    stars_today = 0
    for r in mine:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        if r.get("kind") in ("game", "quiz") and r.get("out_of"):
            stars_today += stars(r.get("score") or 0, r["out_of"])
    day = ((book or {}).get("log") or {}).get(today) or {}
    good, practise, mastered = day.get("good") or [], day.get("practise") or [], day.get("mastered") or []
    lines = [f"\U0001F31F Liza's report for {name}" + (f" \u2014 {day_name}" if day_name else "")]
    if kinds:
        done = ", ".join(f"{n} {KIND_NAMES.get(k, (k, k))[n > 1]}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1]))
        lines.append(f"\u2705 Today: {done}" + (f" \u2014 {stars_today} \u2B50 earned" if stars_today else "") + ".")
    else:
        lines.append(f"\U0001F634 {name} hasn't played with Liza yet today.")
    if good:
        lines.append(f"\U0001F5E3\uFE0F Said well: {', '.join(good[:8])}.")
    if mastered:
        lines.append(f"\U0001F3C6 Learned for good: {', '.join(mastered[:6])}.")
    if practise:
        lines.append(f"\U0001F501 To practise: {', '.join(practise[:6])} (Liza will bring "
                     + ("it" if len(practise) == 1 else "them") + " back tomorrow).")
    tip = (f"Ask {name} to say \"{practise[0]}\" to you at dinner, and clap when they do!" if practise else
           f"Ask {name} what new word they learned today: \"{good[0]}\"!" if good else
           f"Ask {name} to show you their favourite game with Liza." if kinds else
           f"Ten minutes with Liza tomorrow is a great habit for {name}.")
    lines.append(f"\U0001F4A1 Try at home: {tip}")
    due = len((book or {}).get("words") or {})
    if due:
        lines.append(f"\U0001F4D2 Words in {name}'s practice book: {due}.")
    lines.append("\u2014 Liza \U0001F496")
    return "\n".join(lines)


def whatsapp_link(text):
    from urllib.parse import quote
    return "https://wa.me/?text=" + quote(text)


# ----- Liza's Room (Kiddopia-style): stars buy things for Liza -----
# Kept in the tricky book too, under "room". Stars spent come off the stars
# ever earned (summary()["coins"]); nothing earned is ever taken away.
# key: (picture, kind, price, name). Kinds: hat, glasses, neck (worn, one each),
# decor (stands in the room), food (eaten at once).
ROOM_ITEMS = {
    "cap": ("\U0001F9E2", "hat", 4, "cap"), "bow": ("\U0001F380", "hat", 4, "pink bow"),
    "grad": ("\U0001F393", "hat", 8, "graduation hat"), "tophat": ("\U0001F3A9", "hat", 10, "top hat"),
    "crown": ("\U0001F451", "hat", 20, "crown"),
    "specs": ("\U0001F453", "glasses", 5, "glasses"), "shades": ("\U0001F576\uFE0F", "glasses", 8, "sunglasses"),
    "medal": ("\U0001F3C5", "neck", 6, "medal"), "bowtie": ("\U0001F380", "neck", 6, "bow tie"),
    "plant": ("\U0001FAB4", "decor", 3, "plant"), "teddy": ("\U0001F9F8", "decor", 5, "teddy"),
    "ball": ("\u26BD", "decor", 4, "football"), "lamp": ("\U0001FA94", "decor", 6, "diya"),
    "guitar": ("\U0001F3B8", "decor", 10, "guitar"), "globe": ("\U0001F30D", "decor", 8, "globe"),
    "apple": ("\U0001F34E", "food", 1, "apple"), "banana": ("\U0001F34C", "food", 1, "banana"),
    "mango": ("\U0001F96D", "food", 2, "mango"), "cookie": ("\U0001F36A", "food", 2, "cookie"),
    "laddoo": ("\U0001F7E1", "food", 3, "laddoo"), "icecream": ("\U0001F366", "food", 3, "ice cream"),
}
ROOM_KINDS = ("hat", "glasses", "neck", "decor", "food")
# The drawings (UI/room/<key>.png, web assets/room/): Twemoji, CC-BY 4.0, except
# the cap and bow tie (openclipart, CC0) and the laddoo (drawn for Liza).
ROOM_CREDIT = "Pictures: Twemoji (CC-BY 4.0), openclipart (CC0)"
# How a worn drawing sits on Liza's idle frame (187 x 250): which edge of it
# goes at (x, y) -- "bottom" for hats on her head -- and how wide it is there.
ROOM_FIT = {"cap": ("bottom", 93, 64, 84), "bow": ("bottom", 118, 60, 44), "grad": ("bottom", 93, 70, 80),
            "tophat": ("bottom", 93, 62, 60), "crown": ("bottom", 93, 62, 66),
            "specs": ("center", 93, 86, 74), "shades": ("center", 93, 86, 74),
            "medal": ("top", 93, 124, 38), "bowtie": ("center", 93, 131, 42)}
ROOM_WALL = 8          # sticker spots on the wall
ROOM_FULL = 3          # snacks a day before she is full


def room_of(book):
    room = dict((book or {}).get("room") or {})
    room.setdefault("owned", [])
    room.setdefault("wear", {})
    room.setdefault("spent", 0)
    room.setdefault("wall", [None] * ROOM_WALL)
    room.setdefault("fed", {})
    return room


def room_coins(coins, room):
    return max(0, int(coins or 0) - int(room.get("spent") or 0))


def room_fed(room, today):
    fed = room.get("fed") or {}
    return fed.get("n", 0) if fed.get("day") == today else 0


def room_tap(book, key, coins, today, name=""):
    """Tap an item in the shop: buy it (and put it on), take it off / put it
    back on, or eat it. Returns (book, {"ok", "line"})."""
    if key not in ROOM_ITEMS:
        return book, {"ok": False, "line": ""}
    picture, kind, price, item = ROOM_ITEMS[key]
    book = dict(book or {})
    room = room_of(book)
    have = room_coins(coins, room)
    who = f", {name}" if name else ""
    if kind == "food":
        if room_fed(room, today) >= ROOM_FULL:
            return book, {"ok": False, "line": "I'm so full! Thank you. Let's play a game instead!"}
        if have < price:
            return book, {"ok": False, "line": f"That needs {price - have} more {'star' if price - have == 1 else 'stars'}. Play a game to win some!"}
        room["spent"] += price
        room["fed"] = {"day": today, "n": room_fed(room, today) + 1}
        line = random.choice([f"Yum! I love {item}! Thank you{who}!", f"Mmm, {item}! That was delicious!",
                              f"Crunch crunch! Thank you for the {item}{who}!"])
    elif key in room["owned"]:
        if kind == "decor":
            shown = room["wear"].setdefault("decor", [])
            room["wear"]["decor"] = [k for k in shown if k != key] if key in shown else shown + [key]
            line = f"Let's put the {item} away." if key in shown else f"The {item} looks lovely there!"
        elif room["wear"].get(kind) == key:
            room["wear"].pop(kind)
            line = f"Okay, I'll take off my {item}."
        else:
            room["wear"][kind] = key
            line = f"My {item}! How do I look{who}?"
    else:
        if have < price:
            return book, {"ok": False, "line": f"The {item} needs {price - have} more {'star' if price - have == 1 else 'stars'}. Play a game to win some!"}
        room["spent"] += price
        room["owned"] = room["owned"] + [key]
        if kind == "decor":
            room["wear"]["decor"] = room["wear"].get("decor", []) + [key]
        else:
            room["wear"][kind] = key
        some = item if item.endswith("glasses") else ("an " if item[0] in "aeiou" else "a ") + item
        line = random.choice([f"Wow, {some}! Thank you so much{who}!", f"{some[0].upper() + some[1:]} for me? I love it!"])
    book["room"] = room
    return book, {"ok": True, "line": line}


def room_stick(book, sticker, spot=None):
    """A sticker on the wall: in `spot`, else the first empty one, else over the oldest."""
    book = dict(book or {})
    room = room_of(book)
    wall = list(room["wall"]) + [None] * (ROOM_WALL - len(room["wall"]))
    if spot is None:
        spot = wall.index(None) if None in wall else int(room.get("next", 0)) % ROOM_WALL
        room["next"] = (spot + 1) % ROOM_WALL
    wall[int(spot) % ROOM_WALL] = sticker
    room["wall"] = wall[:ROOM_WALL]
    book["room"] = room
    return book


def room_unstick(book, spot):
    book = dict(book or {})
    room = room_of(book)
    wall = list(room["wall"])
    if 0 <= int(spot) < len(wall):
        wall[int(spot)] = None
    room["wall"] = wall
    book["room"] = room
    return book


# ----- the daily time limit a parent sets (minutes; 0 is no limit) -----
TIME_CHOICES = (0, 20, 30, 45, 60, 90)
TIME_EXTRA = 10


def time_next_limit(book):
    """The next choice after the one set: Off, 20, 30 ... 90, Off."""
    now = int((book or {}).get("limit") or 0)
    later = [c for c in TIME_CHOICES if c > now]
    return later[0] if later else 0


def time_used(book, today):
    return int(((book or {}).get("time") or {}).get(today, 0))


def time_add(book, today, minutes=1):
    book = dict(book or {})
    days = {d: n for d, n in (book.get("time") or {}).items() if d > _day_after(today, -LOG_DAYS)}
    days[today] = days.get(today, 0) + int(minutes)
    book["time"] = days
    return book


def time_left(book, today):
    """Minutes left today, or None when there is no limit."""
    limit = int((book or {}).get("limit") or 0)
    if not limit:
        return None
    extra = int(((book or {}).get("extra") or {}).get(today, 0))
    return limit + extra - time_used(book, today)


def time_give_extra(book, today):
    book = dict(book or {})
    book["extra"] = {today: int((book.get("extra") or {}).get(today, 0)) + TIME_EXTRA}
    return book


TIME_UP_LINES = ["I'm getting sleepy... that's our playing time for today. See you tomorrow!",
                 "Yawn! Liza needs to rest now. Let's learn more tomorrow!"]


def timed(game, class_value):
    """Does this game race a clock (so levels 4 and 5 say so)?"""
    if game in NO_CLOCK:
        return False
    if game in ROUNDS:
        return game in ("pop", "sort")
    try:
        return game_bank.make(game, band(class_value), 1, 0)["engine"] in ("choice", "truefalse")
    except Exception:
        return False


def make_round(game, class_value, level=1, seed=None, seen=(), name=""):
    """A round for one child: fresh questions, twists, and Liza's lines.
    `seen` is what they have already met; the result's "keys" are what to
    add to it."""
    level = max(1, min(LEVELS, int(level)))
    rng = random.Random(seed)
    data, keys = fresh_round(game, class_value, level, seen, rng.random())
    data = add_twists(data, class_value, level, rng)
    data = apply_level(data, class_value, level, rng)
    data = game_bank.illustrate(data, band(class_value))
    data["keys"] = keys
    data["host"] = game_bank.host_lines(name, rng)
    if data.get("intro"):           # pretend play opens with its own story
        data["host"]["intro"] = [data["intro"].format(name=(name or "friend").split()[0])]
    return data


def catalogue(class_value):
    """[{key, title, sub, picture, category}]: this class's own games
    (game_bank.CLASS_GAMES), grouped by subject."""
    b = band(class_value)
    mine = game_bank.CLASS_GAMES[b]
    out = []
    for cat, *_ in game_bank.CATEGORIES:
        for key in mine:
            classic = next((g for g in GAMES if g[0] == key), None)
            if classic:
                if game_bank.CLASSIC[key] == cat:
                    out.append({"key": key, "title": classic[1], "sub": classic[2],
                                "picture": classic[3], "category": cat})
                continue
            title, sub, picture, category, _bands, _maker = game_bank.EXTRA[key]
            if category == cat:
                out.append({"key": key, "title": title, "sub": sub, "picture": picture, "category": cat})
    return out


def quiz_today(rows, today):
    """Today's quiz row (newest first), or None: {score, out_of}."""
    for row in rows:
        if row.get("kind") == "quiz" and row.get("topic") == today:
            return {"score": row.get("score") or 0, "out_of": row.get("out_of") or 5}
    return None


def greeting(name, hour):
    """The line in the header: by the time of day. What she SAYS is friend_greeting."""
    part = ("Good morning" if 5 <= hour < 12 else "Good afternoon" if hour < 17
            else "Good evening" if hour < 21 else "Hello")
    name = (name or "").strip()
    first = f"{part}, {name}!" if name else f"{part}!"
    follow = {"Good morning": "Ready to learn something new today?",
              "Good afternoon": "How was school today?",
              "Good evening": "Shall we play a game or do today's quiz?"}.get(
        part, "It's late! Just a quick one today, then sleep well.")
    return first, follow


# WHAT SHE SAYS WHEN THEY OPEN HER, the way a friend would: she knows what day
# it is, whether they should be at school, and how long they have been away.
# key: [(line, tone, line, tone)]; tones are kg.KG_EMOTIONS'. Always ", {n}" for
# the name, so it can be dropped when there is none. Nothing here may claim to
# know what she cannot (it may be a holiday, they may be ill): she asks.
OPENERS = {
    "sunday_morning": [
        ("Ooh, it's Sunday! No school today!", "excited", "So, what's your plan{n}?", "curious"),
        ("Good morning{n}! Sunday is my favourite.", "warm", "Did you sleep in, or are you up early for something fun?", "curious"),
        ("You're up! On a Sunday!", "amazed", "I thought you'd still be in bed. What are we doing today?", "curious"),
        ("Happy Sunday{n}!", "excited", "Lazy day, or have you got big plans?", "curious"),
    ],
    "sunday_day": [
        ("Hey{n}! How's your Sunday going?", "warm", "Tell me the best bit so far.", "curious"),
        ("Sunday afternoon! I love these.", "warm", "Did you have something yummy for lunch?", "curious"),
        ("Oh good, you came! It's Sunday and I was getting bored.", "excited", "Want to do something fun together?", "curious"),
    ],
    "sunday_evening": [
        ("Aww, Sunday is almost over.", "gentle", "Is your bag packed for tomorrow{n}?", "curious"),
        ("Hey{n}! Sundays go by so fast, don't they?", "warm", "What did you do all day?", "curious"),
        ("Sunday evening already!", "amazed", "Any homework hiding somewhere? I can sit with you.", "warm"),
    ],
    "saturday": [
        ("It's Saturday{n}!", "excited", "Do you have school today, or is the whole day yours?", "curious"),
        ("Hey{n}! The weekend is here!", "excited", "What do you feel like doing?", "curious"),
        ("Saturday! Finally!", "excited", "Long week, wasn't it? How are you feeling?", "warm"),
        ("Oh, hello{n}! I like Saturdays.", "warm", "Are you going out anywhere today?", "curious"),
    ],
    "school_early": [
        ("Good morning{n}! You're up early.", "warm", "Getting ready for school?", "curious"),
        ("Oh, hi! Before school? That's nice.", "warm", "What have you got today? Anything fun?", "curious"),
        ("Morning{n}! Did you have breakfast?", "warm", "Don't go to school hungry, okay?", "gentle"),
        ("Hey, sleepyhead!", "excited", "Did you sleep well? Big day today?", "curious"),
    ],
    "school_hours": [
        ("Oh! You're here?", "amazed", "Aren't you going to school today? Are you okay{n}?", "gentle"),
        ("Wait, no school today?", "amazed", "Is it a holiday, or are you not feeling well?", "gentle"),
        ("Hey{n}! I didn't expect you now!", "amazed", "Is everything alright? Why are you home?", "gentle"),
        ("Hmm, shouldn't you be in class right now?", "curious", "Day off, or are you feeling sick?", "gentle"),
        ("Oh, hello{n}! You're home today.", "warm", "Are you feeling alright?", "gentle"),
    ],
    "after_school": [
        ("You're back! I was waiting for you{n}.", "excited", "How was school? Tell me one funny thing that happened.", "curious"),
        ("Hey{n}! School's done!", "excited", "Are you tired? Did you eat something?", "warm"),
        ("There you are!", "warm", "So, how did it go today? Good day or bad day?", "curious"),
        ("Hi{n}! How are you feeling after school?", "warm", "Who did you sit with at lunch?", "curious"),
        ("Oh, you're home!", "excited", "Did anything good happen today?", "curious"),
    ],
    "evening": [
        ("Hey{n}! How was your day?", "warm", "Did you get to play outside?", "curious"),
        ("Good evening{n}!", "warm", "Is the homework done, or are we pretending it doesn't exist?", "curious"),
        ("Oh, it's you! That makes my evening.", "warm", "What did you do today?", "curious"),
        ("Hi{n}! You sound like you need a break.", "gentle", "Shall we play, or just talk for a bit?", "curious"),
    ],
    "friday_evening": [
        ("It's Friday evening{n}!", "excited", "You made it through the week! How was it?", "warm"),
        ("Friday! The best evening of all.", "excited", "Any plans for the weekend?", "curious"),
        ("Hey{n}! The weekend is nearly here.", "warm", "What are you looking forward to?", "curious"),
    ],
    "night": [
        ("Oh, you're still awake{n}?", "amazed", "Can't sleep, or is there something on your mind?", "gentle"),
        ("Hey, it's late!", "gentle", "Is everything okay? We can talk for a little bit.", "gentle"),
        ("Hi, night owl!", "warm", "One small thing together, and then bed. Deal?", "warm"),
        ("Hey{n}. It's so quiet now, isn't it?", "gentle", "How was your day?", "warm"),
    ],
    "away": [
        ("{N}You're back! I missed you!", "excited", "Where have you been all these days?", "curious"),
        ("Oh, finally! It's been days{n}!", "amazed", "Is everything okay? What have you been up to?", "warm"),
        ("Hey{n}! I was wondering about you.", "warm", "It's been a while. How are you?", "curious"),
    ],
    "back": [
        ("Oh, you're back!", "excited", "Did you miss me already?", "warm"),
        ("Hello again{n}!", "warm", "What's new since we last talked?", "curious"),
        ("Hey, you again! Good.", "excited", "So, what now?", "curious"),
        ("There you are again{n}!", "warm", "Are you having a good day?", "curious"),
    ],
    "just_now": [
        ("I'm here{n}!", "warm", "", ""),
        ("That was quick!", "excited", "Where were we?", "curious"),
        ("Back so soon? Yay!", "excited", "", ""),
    ],
}
# The same days with the same dates every year. Festivals that move (Holi,
# Diwali, Eid) are not here: she asks whether it is a holiday instead.
SPECIAL_DAYS = {
    "01-01": ("Happy New Year{n}!", "excited", "Did you make a wish for this year?", "curious"),
    "01-26": ("Happy Republic Day{n}!", "proud", "Are you going to watch the parade?", "curious"),
    "08-15": ("Happy Independence Day{n}!", "proud", "Are you doing anything special for it?", "curious"),
    "09-05": ("Hey{n}, it's Teachers' Day!", "excited", "Who is your favourite teacher?", "curious"),
    "10-02": ("It's Gandhi Jayanti today{n}!", "warm", "It's a holiday! What are you going to do?", "curious"),
    "11-14": ("Happy Children's Day{n}!", "excited", "Today is all about you! What shall we do?", "curious"),
    "12-25": ("Merry Christmas{n}!", "excited", "Did you eat any cake?", "curious"),
}
# {w} is the event from her notebook (friend_memory.event_near).
EVENT_OPENERS = {
    -1: [("Hey{n}! I was thinking about you.", "warm", "How did your {w} go?", "curious"),
         ("Oh, good, you're here! Tell me, tell me!", "excited", "How was your {w} yesterday?", "curious")],
    0: [("{N}Today's the day!", "excited", "It's your {w}, right? How are you feeling?", "warm"),
        ("Hey{n}! I remembered. It's your {w} today!", "excited", "All the best! Are you ready?", "warm")],
    1: [("Hey{n}! Your {w} is tomorrow, isn't it?", "curious", "How are you feeling about it?", "warm"),
        ("Hi{n}! So, tomorrow is your {w}.", "warm", "Nervous, or excited?", "curious")],
}
# A KG child's home screen does not listen for an answer, so she is just as warm
# there but leaves them with something to do rather than a question in the air.
KG_INVITES = {
    "school_hours": "If you're not feeling well, we can play something gentle.",
    "night": "One little story, and then off to bed.",
    "sunday_evening": "Let's play one more game before bedtime.",
}
KG_INVITE = ["Come on, let's play!", "Pick something fun and let's do it together!", "I have so much to show you today!"]


def _opener_slot(now, class_value):
    """Which OPENERS key fits this day and hour."""
    day, hour = now.weekday(), now.hour
    if hour >= 21 or hour < 5:
        return "night"
    if day == 6:
        return "sunday_morning" if hour < 12 else "sunday_day" if hour < 17 else "sunday_evening"
    if day == 5:
        return "saturday"
    if hour < 8:
        return "school_early"
    if hour < (12 if band(class_value) == 0 else 14):
        return "school_hours"
    if hour < 17:
        return "after_school"
    return "friday_evening" if day == 4 else "evening"


def friend_greeting(name, now, class_value, book, event=None, rng=random):
    """(book, [(line, tone), ...]): how she says hello this time.

    `now` is the child's own clock. `event` is (word, days from today) out of
    her notebook. The book remembers when they last came and which lines she has
    used, so she does not say the same thing two days running."""
    seen = (book or {}).get("greet") or {}
    try:
        last = datetime.fromisoformat(seen["at"])
    except (KeyError, ValueError, TypeError):
        last = None
    gap = (now - last).total_seconds() if last else None
    first_today = last is None or last.date() != now.date()
    slots = [] if first_today else list(seen.get("slots") or [])
    slot = _opener_slot(now, class_value)
    special = SPECIAL_DAYS.get(now.strftime("%m-%d"))
    word = ""
    if gap is not None and 0 <= gap < 20 * 60:
        key, pool = "just_now", OPENERS["just_now"]
    elif first_today and special and slot != "night":
        key, pool = "special", [special]
    elif first_today and event and event[1] in EVENT_OPENERS:
        word, days = event
        key, pool = f"event{days}", EVENT_OPENERS[days]
    elif last and (now.date() - last.date()).days >= 3:
        key, pool = "away", OPENERS["away"]
    elif slot in slots:
        key, pool = "back", OPENERS["back"]
    else:
        key, pool = slot, OPENERS[slot]
    used = list(seen.get("used") or [])
    ids = [f"{key}:{i}" for i in range(len(pool))]
    # The one said longest ago, or any never said.
    age = {i: used.index(i) if i in used else -1 for i in ids}
    pick = rng.choice([i for i in ids if age[i] == min(age.values())])
    used = [u for u in used if u != pick] + [pick]
    name = (name or "").strip()
    fill = lambda line: (line.replace("{n}", f", {name}" if name else "")
                         .replace("{N}", f"{name}! " if name else "").replace("{w}", word))
    one, tone1, two, tone2 = pool[int(pick.rsplit(":", 1)[1])]
    lines = [(fill(one), tone1)]
    if band(class_value) == 0 and key != "just_now":
        lines = [(line, tone) for line, tone in lines if "?" not in line] or [(fill("Hey{n}!"), "excited")]
        lines.append((KG_INVITES.get(key) or rng.choice(KG_INVITE), "warm" if key in KG_INVITES else "excited"))
    elif two:
        lines.append((fill(two), tone2))
    out = dict(book or {})
    out["greet"] = {"at": now.isoformat(timespec="seconds"), "slots": slots + [slot], "used": used[-60:]}
    return out, lines


if __name__ == "__main__":
    for cls in ("KG", "1", "2", "3", "4", "5", "6", "8"):
        for level in range(1, LEVELS + 1):
            for key in ROUNDS:
                r = make_round(key, cls, level, seed=level)
                if key == "pop":
                    assert len(r["questions"]) == POP_QUESTIONS
                    for q in r["questions"]:
                        assert q["answer"] in q["choices"] and len(set(q["choices"])) == len(q["choices"]), q
                elif key == "words":
                    for w in r["words"]:
                        assert sorted(w["word"]) == sorted(w["letters"]) or len(w["letters"]) == len(w["word"]) + 2
                elif key == "pairs":
                    assert len(r["cards"]) == 2 * r["pairs"] and r["pairs"] >= 3
                else:
                    assert len(r["items"]) >= 6
    assert next_level(2, 5, 5) == 3 and next_level(2, 1, 5) == 2 and next_level(5, 5, 5) == 5
    rows = [{"kind": "game", "topic": "pop", "detail": "level 2", "score": 8, "out_of": 8},
            {"kind": "game", "topic": "pop", "detail": "level 1", "score": 4, "out_of": 8}]
    s = summary(rows)
    assert s["games"]["pop"] == {"level": 3, "stars": [1, 3, 0, 0, 0], "best": 100, "plays": 2}, s
    assert s["coins"] == 3 + 1
    # A weak round never closes a level that was open.
    s = summary([{"kind": "game", "topic": "pop", "detail": "level 4", "score": 0, "out_of": 8}])
    assert s["games"]["pop"]["level"] == 4
    # Each level is harder: fewer answers to pick from low down, a clock up top.
    for c, b in (("5", 3), ("KG", 0)):
        low = make_round("capitals" if b else "listen", c, 1, seed=3)
        high = make_round("capitals" if b else "listen", c, 5, seed=3)
        assert max(len(q["options"]) for q in low["questions"]) <= level_plan(1, b)["options"]
        assert max(len(q["options"]) for q in high["questions"]) > level_plan(1, b)["options"]
        assert high.get("clock") and not low.get("clock"), (low.get("clock"), high.get("clock"))
        for q in low["questions"] + high["questions"]:
            assert q["answer"] in q["options"]
    # Level 5 borrows from the class above: some Class 7-8 capitals for a Class 5 child.
    upper = {item_key(q) for q in game_bank.make("capitals", 4, 5, seed=1)["questions"]}
    assert any(item_key(q) in upper for q in _raw_round("capitals", "5", 5, seed=1)["questions"])
    assert len(_near("0", random.Random(1))) == 5
    # Fix my mistakes: only the missed ones, as plain practice.
    r = make_round("tug", "3", 2, seed=4)
    fix = fix_round(r, r["questions"][:3])
    assert fix["engine"] == "choice" and len(fix["questions"]) == 3 and fix["practice"] and "clock" not in fix
    assert fix_round(make_round("pairs", "3", 1, seed=1), [{"a": 1}]) is None
    r = make_round("rescue", "5", 5, seed=2)
    assert r["engine"] == "rescue" and r["lives"] == 4 and all(w["word"].isalpha() for w in r["words"])
    assert make_round("tug", "KG", 1, seed=1)["liza_s"] > make_round("tug", "KG", 5, seed=1)["liza_s"]
    for c in ("KG", "1", "3", "5", "7", "9", "11"):       # the races: enough questions, a theme duel_scene knows
        for key in ("rocket", "boat"):
            r = make_round(key, c, 3, seed=2)
            assert r["engine"] == "tug" and r["theme"] == key and len(r["questions"]) >= 8, (key, c)
    assert band("KG") == 0 and band("2") == 1 and band("4") == 2 and band("6") == 3 and band("12") == 6
    assert len(catalogue("KG")) >= 6 and len(catalogue("9")) >= 10
    assert {g["key"] for g in catalogue("KG")} != {g["key"] for g in catalogue("9")}
    assert greeting("Aryan", 14)[0] == "Good afternoon, Aryan!"
    # A friend's hello: every hour of a fortnight, with and without a name.
    for cls in ("KG", "1", "10"):
        for who in ("Aryan", ""):
            bk, previous = {}, None
            for h in range(0, 14 * 24):
                at = datetime(2026, 12, 12) + timedelta(hours=h)
                bk, said = friend_greeting(who, at, cls, bk)
                text = " ".join(line for line, _ in said)
                assert text and "{" not in text and text != previous, (at, text)
                assert who or (", !" not in text and ",?" not in text and not text.startswith(","))
                assert cls != "KG" or "?" not in text, text
                previous = text
    fresh = lambda at, **more: friend_greeting("Aryan", datetime.fromisoformat(at), "5", more.pop("book", {}), **more)
    key_of = lambda out: out[0]["greet"]["used"][-1].split(":")[0]
    assert key_of(fresh("2026-12-13T09:00")) == "sunday_morning" and key_of(fresh("2026-12-14T10:00")) == "school_hours"
    assert key_of(fresh("2026-12-14T15:00")) == "after_school" and key_of(fresh("2026-12-14T23:30")) == "night"
    assert key_of(fresh("2027-01-26T10:00")) == "special"
    assert key_of(fresh("2026-12-14T10:00", event=("test", -1))) == "event-1"
    once = fresh("2026-12-14T10:00")[0]
    assert key_of(fresh("2026-12-14T10:05", book=once)) == "just_now"
    assert key_of(fresh("2026-12-14T11:00", book=once)) == "back"
    assert key_of(fresh("2026-12-18T10:00", book=once)) == "away"
    assert fresh("2026-12-14T10:00", book={"words": {"cat": 1}})[0]["words"] == {"cat": 1}
    for c in ("KG", "1", "5", "8", "10", "12"):
        for g in catalogue(c):
            assert make_round(g["key"], c, 3, seed=2)["engine"]
    book = remember_tricky({}, "thinker", [{"prompt": "2+2?", "answer": "4", "options": ["4", "5"]},
                                           {"text": "x", "prompt": "Who?", "answer": "A", "wrong": ["B", "C"]}, {"a": 1}],
                           "2026-12-08")
    assert len(book["items"]) == 2 and book["items"][1]["q"]["options"] == ["A", "B", "C"]
    assert tricky_offer(book, "2026-12-08") is None                  # not on the same day
    offer = tricky_offer(book, "2026-12-09")
    assert offer["game"] == "thinker" and len(offer["round"]["questions"]) == 2
    book = tricky_done(book, "2026-12-09", offer["day"], offer["game"], played=True)
    assert tricky_offer(book, "2026-12-09") is None and not book["items"]
    # Say It: scoring, the word book over days, review words first, the parent report.
    sc = game_bank.say_score
    assert sc("apple", "Apple.") == 3 and sc("apple", "apples") == 3 and sc("elephant", "elefant") == 2
    assert sc("tiger", "") == 0 and sc("tiger", "banana") == 0
    for c in ("KG", "1", "5", "11"):
        r = make_round("sayit", c, 3, seed=3)
        assert r["engine"] == "say" and len(r["words"]) == game_bank.SAY_WORDS and all(w["points"] == 3 for w in r["words"])
    wb = word_result({"items": [1]}, "Tiger", 1, "2026-12-10", "T")
    wb = word_result(wb, "apple", 3, "2026-12-10")
    assert wb["items"] == [1] and wb["words"]["tiger"]["due"] == "2026-12-11"
    assert words_due(wb, "2026-12-10") == [] and words_due(wb, "2026-12-11")[0]["word"] == "Tiger"
    r = with_review(make_round("sayit", "KG", 1, seed=1), wb, "2026-12-11")
    assert r["words"][0]["review"] and r["words"][0]["word"] == "Tiger" and len(r["words"]) == game_bank.SAY_WORDS
    for day, gap in zip(("2026-12-11", "2026-12-14", "2026-12-21"), (3, 7, 14)):
        wb = word_result(wb, "Tiger", 3, day)
    assert wb["words"]["tiger"]["box"] == 3
    wb = word_result(wb, "Tiger", 3, "2027-01-04")
    assert "tiger" not in wb["words"] and wb["log"]["2027-01-04"]["mastered"] == ["Tiger"]
    assert "2026-12-10" not in wb["log"]                          # old days fall out of the log
    wb = word_result(wb, "zebra", 0, "2027-01-04")
    text = parent_report("Aarav", [{"kind": "game", "topic": "sayit", "score": 15, "out_of": 18,
                                    "created_at": "2027-01-04T10:00:00"}], wb, "2027-01-04", "Mon 4 Jan")
    assert "Aarav" in text and "zebra" in text and "Tiger" in text and "1 game " in text and "\u2B50" in text
    assert "hasn't played" in parent_report("Aarav", [], {}, "2027-01-05")
    assert whatsapp_link("a b\n").startswith("https://wa.me/?text=a%20b%0A")
    # Liza's Room: buy, wear, take off, eat, full; stickers on the wall.
    rb, out = room_tap({}, "crown", 10, "2026-12-10")
    assert not out["ok"] and "10 more stars" in out["line"]
    assert "a glasses" not in room_tap({}, "specs", 10, "2026-12-10")[1]["line"]
    rb, out = room_tap({"items": [1]}, "cap", 10, "2026-12-10")
    assert out["ok"] and rb["items"] == [1] and room_of(rb)["wear"]["hat"] == "cap" and room_coins(10, room_of(rb)) == 6
    rb, out = room_tap(rb, "cap", 10, "2026-12-10")
    assert "hat" not in room_of(rb)["wear"] and room_of(rb)["spent"] == 4        # taking off is free
    for _ in range(ROOM_FULL):
        rb, out = room_tap(rb, "apple", 10, "2026-12-10")
    rb, out = room_tap(rb, "apple", 10, "2026-12-10")
    assert not out["ok"] and "full" in out["line"] and room_fed(room_of(rb), "2026-12-11") == 0
    rb, _ = room_tap(rb, "teddy", 100, "2026-12-10")
    rb, _ = room_tap(rb, "teddy", 100, "2026-12-10")
    assert room_of(rb)["wear"]["decor"] == []
    for i in range(ROOM_WALL + 1):
        rb = room_stick(rb, str(i))
    assert room_of(rb)["wall"][0] == str(ROOM_WALL) and room_of(room_unstick(rb, 1))["wall"][1] is None
    # The time limit: off, then 20 minutes, used up, ten more from a grown-up.
    tb = {}
    assert time_left(tb, "2026-12-10") is None and time_next_limit(tb) == 20
    tb["limit"] = time_next_limit(tb)
    for _ in range(20):
        tb = time_add(tb, "2026-12-10")
    assert time_left(tb, "2026-12-10") == 0 and time_left(tb, "2026-12-11") == 20
    assert time_left(time_give_extra(tb, "2026-12-10"), "2026-12-10") == TIME_EXTRA
    assert time_next_limit({"limit": 90}) == 0
    # KG play time and lessons: rounds for every level, pictures for every pretend answer.
    for key in ("doctor", "chef", "shop", "habits", "jigsaw", "music", "move", "lesson"):
        for lv in (1, 3, 5):
            r = make_round(key, "KG", lv, seed=lv, name="Aryan")
            if r["engine"] == "choice":
                assert all(set(q["options"]) <= set(q["option_pictures"]) and q["answer"] in q["options"]
                           for q in r["questions"]), key
                assert "Aryan" in r["host"]["intro"][0]
            if key in ("jigsaw", "move"):
                assert len(r.get("puzzles") or r.get("moves")) == (3 if key == "jigsaw" else 6), key
            if key == "lesson":
                assert [st["kind"] for st in r["steps"]].count("learn") == 4 and r["stage"]
            if key == "music":
                assert len(r["songs"]) == 2 and r["songs"][0]["name"] != r["songs"][1]["name"]
                assert all(n in game_bank.MUSIC_KEYS for sg in r["songs"] for n in sg["notes"])
    assert {"doctor", "jigsaw", "move", "lesson"} <= {g["key"] for g in catalogue("KG")}
    assert not {"doctor", "jigsaw", "move", "lesson"} & {g["key"] for g in catalogue("3")}
    print(make_round("pop", "5", 3, seed=1)["questions"][0])
    print(make_round("words", "KG", 1, seed=1)["words"][0])
    print("ok")
