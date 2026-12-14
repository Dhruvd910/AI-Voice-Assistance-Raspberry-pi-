"""Games and the daily quiz: the GameScreens mixin of TutorUI, prefix _game_
(and _choice_, _tf_, _order_ for the question games). Rules and rounds are
games.py's and game_bank.py's; the website draws the same rounds in
web/frontend/js/screens/games.js. The Play and Quiz screens that list them
are ui_shell's.

A round is played on the workbook's paper page and ends on a card with its
stars, any level change, and Play again.
"""
import json
import math
import os
import random
import re
import threading
from datetime import date

import dashboard
import game_bank
import games
import profiles
import pictures
import question_ai
import store
import visual_pi
from kg_workbook import INK, INK_SOFT
from kg_workbook import _say as _say_now

# Lines set aside to go in front of the next thing she says: the round's
# opening line and a twist banner's, which the question read straight after
# them would otherwise cut off (every _say interrupts what she was saying).
_pending = []


def _say(lines):
    """Say these now, cutting off whatever she was still saying -- so a quick
    tap never leaves her reading the last question -- after any lines that
    _say_soon set aside."""
    lines = _pending + [line for line in lines if line and line[0]]
    _pending.clear()
    if lines:
        _say_now(lines)


def _say_soon(screen, lines):
    """Say these with whatever is said next (or on their own in a moment)."""
    _pending.extend(line for line in lines if line and line[0])
    screen.root.after(80, lambda: _pending and _say([]))

TICK_MS = 40


def _profile():
    return profiles.active_profile() or {}


def profile_face(profile, size=40):
    import ui      # (ui imports this module; by the time a screen draws, it is loaded)
    return ui.profile_avatar(profile, size)


def stop_game(screen):
    screen._game = None


def _rows(user_id):
    try:
        return store.recent_activities(user_id, limit=1000)
    except Exception as exc:
        print(f"[GAMES] Could not read progress ({exc}).", flush=True)
        return []


def game_summary(user_id):
    """games.summary for this student, plus their day streak of games and quizzes."""
    rows = _rows(user_id)
    try:
        daily = store.daily_activity(user_id, days=60)
    except Exception:
        daily = {}
    out = games.summary(rows)
    out["streak"] = dashboard.streak({d for d, kinds in daily.items()
                                      if kinds.get("game") or kinds.get("quiz")}, date.today())
    return out


def quiz_done(user_id, today):
    return games.quiz_today(_rows(user_id), today)


# ----- what each child has seen (games.fresh_round), one small file each -----
SEEN_KEEP = 400


def _seen_path(user_id):
    return os.path.join(store.PROGRESS_DIR, f"{user_id}.seen.json")


def seen_keys(user_id, game):
    try:
        with open(_seen_path(user_id)) as handle:
            return json.load(handle).get(game, [])
    except (OSError, ValueError):
        return []


# ----- yesterday's tricky ones (games.remember_tricky), one small file each -----
def _tricky_path(user_id):
    return os.path.join(store.PROGRESS_DIR, f"{user_id}.tricky.json")


def tricky_book(user_id):
    try:
        with open(_tricky_path(user_id)) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def save_tricky(user_id, book):
    if not user_id:
        return
    tmp = _tricky_path(user_id) + ".tmp"
    with open(tmp, "w") as handle:
        json.dump(book, handle, ensure_ascii=False)
    os.replace(tmp, _tricky_path(user_id))


def remember_seen(user_id, game, keys):
    if not user_id or not keys:
        return
    try:
        with open(_seen_path(user_id)) as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    data[game] = (data.get(game, []) + list(keys))[-SEEN_KEEP:]
    tmp = _seen_path(user_id) + ".tmp"
    with open(tmp, "w") as out:
        json.dump(data, out)
    os.replace(tmp, _seen_path(user_id))


# ----- the pools of questions Liza writes (question_ai), shared on this device -----
POOL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_pool")


def pool_load(kind, band):
    try:
        with open(os.path.join(POOL_DIR, f"{kind}-{band}.json")) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return []


def pool_save(kind, band, items):
    os.makedirs(POOL_DIR, exist_ok=True)
    path = os.path.join(POOL_DIR, f"{kind}-{band}.json")
    with open(path + ".tmp", "w") as out:
        json.dump(items, out, ensure_ascii=False)
    os.replace(path + ".tmp", path)


game_bank.AI_POOL = pool_load


def complete(messages, max_tokens):
    """One unstreamed answer from her model, thinking kept to the minimum."""
    import assistant
    from config import LLM_PROVIDER, REASONING_OFF
    reply = assistant.openrouter_client.with_options(max_retries=1).chat.completions.create(
        model=assistant.LLM_MODEL, messages=messages, max_tokens=max_tokens,
        extra_body={"reasoning": REASONING_OFF, **LLM_PROVIDER})
    return reply.choices[0].message.content or ""


def top_up_pools(user_id, band, kinds=None):
    """Ask for more of her own questions where this child is running low."""
    import netcheck
    if not netcheck.online():
        return
    for kind in kinds or game_bank.AI_KINDS:
        if band not in game_bank.EXTRA[kind][4]:      # this class does not play it
            continue
        have = len(pool_load(kind, band))
        unseen = max(0, have - len(seen_keys(user_id, kind)))
        question_ai.refill_later(kind, band, pool_load, pool_save, complete, unseen)


def _title(key):
    if key == "quiz":
        return "Daily quiz", "\U0001F4DD", "#0EA5E9"
    for key2, title, _sub, picture, colour in games.GAMES:
        if key2 == key:
            return title, picture, colour
    title, _sub, picture, category, *_ = game_bank.EXTRA[key]
    colour = next(c for k, _n, _p, c in game_bank.CATEGORIES if k == category)
    return title, picture, colour


def _mix_white(colour, t):
    """`colour` a share t of the way to white."""
    rgb = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * t):02X}" for c in rgb)


_FACE = "Baloo 2"
_SMALL_LIZA = {}        # clip -> [PIL frames] at the game page's size, made once in the background
_SMALL_LIZA_TK = {}
_SMALL_LIZA_H = 118


def _load_small_liza():
    if _SMALL_LIZA or getattr(_load_small_liza, "started", False):
        return
    _load_small_liza.started = True

    def work():
        import glob
        from PIL import Image
        import ui
        for clip in ("idle", "speaking", "thinking", "listening"):
            frames = []
            for path in sorted(glob.glob(os.path.join(ui.MASCOT_CACHE_DIR, clip, "*.png"))):
                im = Image.open(path).convert("RGBA")
                frames.append(im.resize((round(im.width * _SMALL_LIZA_H / im.height), _SMALL_LIZA_H), Image.LANCZOS))
            _SMALL_LIZA[clip] = frames
    threading.Thread(target=work, daemon=True).start()


_DUEL_LIZA = {}         # clip -> [full-size PIL frames] for the race games' scene


def _load_duel_liza():
    """Liza's idle frames, every third one, for duel_scene (loaded once, in the background)."""
    if _DUEL_LIZA or getattr(_load_duel_liza, "started", False):
        return
    _load_duel_liza.started = True

    def work():
        import glob
        from PIL import Image
        import ui
        paths = sorted(glob.glob(os.path.join(ui.MASCOT_CACHE_DIR, "idle", "*.png")))[::3]
        _DUEL_LIZA["idle"] = [Image.open(path).convert("RGBA") for path in paths]
    threading.Thread(target=work, daemon=True).start()


def warm_story_pictures(band):
    """Draw this class's pooled stories before anyone opens them (pictures.py
    makes them one at a time in the background)."""
    for story in (game_bank.ai_items("story", band) or [])[:2]:      # 20 pictures an hour: the next two only
        for scene in story.get("scenes") or []:
            pictures.wanted("scene", game_bank.scene_prompt(story, scene.get("text", ""), band))


def _too_long(options):
    """Answers too long to sit three or two across beside a picture: one per row."""
    longest = max(map(len, options))
    return longest > (10 if len(options) >= 3 else 16)


def _liza_still(height):
    """One idle frame of Liza at `height` (for a card that is not a game page)."""
    import glob
    from PIL import Image
    import ui
    paths = sorted(glob.glob(os.path.join(ui.MASCOT_CACHE_DIR, "idle", "*.png")))
    if not paths:
        return None
    im = Image.open(paths[0]).convert("RGBA")
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def _shade_hex(colour, t):
    from kg_workbook import _shade
    return _shade(colour, t)


def _is_picture(text):
    """An emoji, not a word or a number ("\u20B99" is a number)."""
    return len(text) <= 2 and not any(ch.isalnum() for ch in text)


class GameScreens:
    def show_games(self):
        """The old Games button: the Play tab now."""
        self.show_play()

    # ----- starting and finishing a round -----
    def show_game(self, key):
        profile = _profile()
        user_id = profile.get("user_id")
        band = games.band(profile.get("class"))
        if key == "chats":
            self._chats_game(profile)
            return
        if key == "make":
            self.show_make()
            return
        self.start_game(key, game_summary(user_id)["games"][key]["level"])

    def start_game(self, key, level):
        """Play one level of a game (ui_shell.show_levels picks which)."""
        profile = _profile()
        user_id = profile.get("user_id")
        band = games.band(profile.get("class"))
        open_level = game_summary(user_id)["games"][key]["level"]
        level = max(1, min(level, open_level))       # a locked level cannot be played
        data = games.make_round(key, profile.get("class"), level, seen=seen_keys(user_id, key),
                                name=profile.get("name", ""))
        remember_seen(user_id, key, data.get("keys"))
        if key == "sayit":
            data = games.with_review(data, tricky_book(user_id), date.today().isoformat())
        if key in game_bank.AI_KINDS:
            top_up_pools(user_id, band, [key])
        self._start_round(key, data, level, open_level)

    def start_quiz(self):
        profile = _profile()
        data = game_bank.daily_quiz(games.band(profile.get("class")), profile.get("user_id") or "guest")
        data["host"] = game_bank.host_lines(profile.get("name", ""), random.Random())
        self._start_round("quiz", data, 1)

    def _start_round(self, key, data, level, open_level=None):
        field = next((f for f in games.ITEM_LISTS if isinstance(data.get(f), list)), None)
        out_of = sum(i.get("points", 1) for i in data[field]) if field and data["engine"] not in ("guess", "story") else None
        self._game = {"key": key, "round": data, "level": level, "open": open_level or level,
                      "index": 0, "score": 0,
                      "missed": False, "token": random.random(), "out_of": out_of, "streak": 0,
                      "best_streak": 0, "missed_items": []}
        host = data.get("host") or {}
        if data.get("clock"):
            import time
            self._game["ends"] = time.time() + data["clock"]
        intro = (host.get("clock") or [""])[0] if data.get("clock") else (host.get("intro") or [""])[0]
        if intro:
            _say_soon(self, [(intro, "excited")])
        {"pop": self._pop_start, "words": self._words_draw, "pairs": self._pairs_start,
         "sort": self._sort_next, "choice": self._choice_next, "truefalse": self._tf_start,
         "order": self._order_draw, "bee": self._bee_draw, "guess": self._guess_start,
         "story": self._story_start, "tug": self._tug_start, "rescue": self._rescue_draw,
         "board": self._board_start, "simon": self._simon_start, "guessnum": self._hc_start,
         "say": self._say_draw, "jigsaw": self._jig_draw, "music": self._music_draw,
         "move": self._move_draw, "lesson": self._lesson_draw}[data["engine"]]()

    # ----- shared by every game: points, streaks, her lines, twists -----
    def _host(self, kind):
        lines = (self._game["round"].get("host") or {}).get(kind) or []
        return random.choice(lines) if lines else ""

    def _game_point(self, item, right, got_there=False):
        """Score one answer: its points (a lucky or boss one is worth two; a
        riddle loses one for each extra clue), and keep the streak going.
        `got_there`: they tapped the right one in the end after a wrong try --
        no point, but it IS right now, so she must not say "oops" to it."""
        state = self._game
        if not right:
            # Kept for "Fix my mistakes" (games.fix_round), once each.
            if isinstance(item, dict) and item and all(item is not m for m in state.setdefault("missed_items", [])):
                state["missed_items"].append(item)
            if got_there:
                state["streak"] = 0
                self._react("happy")
                _say([(random.choice(["Yes, that's the one!", "There it is!", "You got it!"]), "warm")])
            else:
                self._game_oops()
            return
        self._react("happy")
        points = item.get("points", 1) if isinstance(item, dict) else 1
        if isinstance(item, dict) and item.get("clues"):
            points = max(1, points - (state.get("clues_shown", 1) - 1))
        state["score"] += points
        state["streak"] += 1
        state["best_streak"] = max(state["best_streak"], state["streak"])
        if state["streak"] >= 2:
            self._round_rect(660, 82, 770, 112, 15, fill="#FEE2E2", outline="#E11D48", width=2,
                             tags=self.OVERLAY_TAG)
            self._overlay_text(715, 97, f"\U0001F525 {state['streak']} in a row", 9, bold=True, fill="#E11D48")
        line = self._host("streak") if state["streak"] in (3, 5, 8) else (
            self._host("praise") if random.random() < 0.6 else "")
        if line:
            _say([(line, "excited")])

    def _game_oops(self):
        state = self._game
        state["streak"] = 0
        self._react("oops")
        if random.random() < 0.5:
            _say([(self._host("oops"), "gentle")])

    # Liza's face for the moment (Miko-style), as games.js react: a word in a
    # bubble beside her, and a hop when right or a shuffle when not.
    MOODS = {"happy": [("Yay!", "\U0001F389"), ("Brilliant!", "\U0001F31F"), ("You got it!", "\U0001F44F"),
                       ("Super!", "\U0001F604")],
             "oops": [("Try again!", "\U0001F4AA"), ("Almost!", "\U0001F642"), ("You can do it!", "\U0001F4AA"),
                      ("Keep going!", "\U0001F308")],
             "think": [("Hmm, let me think...", "\U0001F914")],
             "nudge": [("I'm here to help!", "\U0001F917"), ("Take your time", "\u23F3")]}

    def _react(self, mood, words=None):
        if not (self.overlay or "").startswith("game_"):
            return
        self.canvas.delete("liza_bubble")
        text, icon = (words, self.MOODS[mood][0][1]) if words else random.choice(self.MOODS[mood])
        tags = (self.OVERLAY_TAG, "liza_bubble")
        edge = {"happy": "#22C55E", "oops": "#F59E0B", "think": "#60A5FA"}.get(mood, "#A78BFA")
        self._round_rect(62, 334, 272, 374, 18, fill="#FFFFFF", outline=edge, width=3, tags=tags)
        pic = self._place_emoji(icon, 84, 354, 22)
        if pic:
            self.canvas.addtag_withtag("liza_bubble", pic)
        self._overlay_text(102, 354, text, 11, bold=True, fill=INK, anchor="w", tags=tags, family=_FACE)
        self.root.after(6000 if mood == "think" else 2400, lambda: self.canvas.delete("liza_bubble"))
        item = getattr(self, "_game_liza_item", None)
        if item and mood in ("happy", "oops"):
            moves = [(0, -10), (0, -8), (0, 4), (0, 8), (0, 6)] if mood == "happy" else \
                [(-5, 0), (10, 0), (-10, 0), (8, 0), (-3, 0)]
            for i, (dx, dy) in enumerate(moves):
                self.root.after(70 * (i + 1), lambda dx=dx, dy=dy: self.canvas.move(item, dx, dy))

    def _arm_nudge(self, q, token):
        """No tap for a while: Liza speaks first -- a kind word, then (still
        stuck) one guiding question. Not on a clock."""
        state = self._game
        if state.get("ends"):
            return
        index = state["index"]
        still = lambda: self._game is state and state.get("token") == token and state["index"] == index \
            and self._game_live(token) and not state.get("reading")

        def first():
            if not still() or self.current_state == "speaking":
                return
            self._react("nudge")
            _say([("Look at the pictures. Which one do you think it is?" if games.band(_profile().get("class")) == 0
                   else "Take your time. Read it once more -- you can do this!", "gentle")])
            self.root.after(16000, lambda: still() and not state.get("guided") and self._choice_guide(q, token))
        self.root.after(15000, first)

    def _choice_guide(self, q, token):
        """One guiding question, spoken (Khanmigo / LearnLM): after two wrong
        taps or a long wait. Never the answer (game_bank.GUIDE_SYSTEM)."""
        state = self._game
        state["guided"] = True
        self._react("think")
        self._round_rect(90, 356, 780, 392, 14, fill="#EFF6FF", outline="#60A5FA", width=2, tags=self.OVERLAY_TAG)
        self._overlay_text(435, 374, "Liza is thinking of a question for you...", 9, bold=True, fill=INK_SOFT)
        messages = game_bank.hint_messages(q["prompt"], q["options"], _profile().get("class"), q.get("picture"),
                                           guide=True, tried=state.get("tries") or [])

        def work():
            try:
                text = complete(messages, 800).strip()
            except Exception as exc:
                print(f"[GAMES] Could not guide ({exc}).", flush=True)
                text = ""
            text = text or "Let's look again together. What is the question really asking?"
            self.root.after(0, lambda: self._guide_show(text, token))
        threading.Thread(target=work, daemon=True).start()

    def _guide_show(self, text, token):
        state = getattr(self, "_game", None)
        if not state or state.get("token") != token:
            return
        print(f"[GAMES] Guide: {text}", flush=True)
        self._round_rect(90, 356, 780, 392, 14, fill="#EFF6FF", outline="#60A5FA", width=2, tags=self.OVERLAY_TAG)
        self._overlay_text(435, 374, "\U0001F4AD " + text, 9, bold=True, fill=INK, width=670, max_lines=2)
        _say([(text, "gentle")])

    def _twist_banner(self, item):
        """A ribbon over a lucky or boss question, and her line for it."""
        bonus = item.get("bonus") if isinstance(item, dict) else None
        if not bonus:
            return
        colour, text = (("#F59E0B", "\u2B50 LUCKY QUESTION \u2022 double points") if bonus == "lucky"
                        else ("#7C3AED", "\U0001F451 BOSS QUESTION \u2022 double points"))
        self._round_rect(240, 50, 560, 74, 12, fill=colour, outline="", tags=self.OVERLAY_TAG)
        self._overlay_text(400, 62, text, 10, bold=True, fill="#FFFFFF")
        _say_soon(self, [(self._host(bonus), "excited")])

    def _clock_bar(self, token):
        """Beat-the-clock rounds: a bar that empties; at zero the round ends."""
        import time
        state = self._game
        if not state.get("ends"):
            return
        total = state["round"]["clock"]
        self.canvas.create_rectangle(80, 386, 720, 392, fill="#E2E8F0", outline="", tags=self.OVERLAY_TAG)
        bar = self.canvas.create_rectangle(80, 386, 80, 392, fill="#F59E0B", outline="", tags=self.OVERLAY_TAG)

        def tick():
            if not self._game_live(token) or state.get("token") != token:
                return
            left = state["ends"] - time.time()
            if left <= 0:
                state["token"] = None
                _say([("Time's up!", "excited")])
                self._game_finish(state["score"], state.get("out_of") or 1)
                return
            self.canvas.coords(bar, 80, 386, 80 + 640 * left / total, 392)
            self.root.after(250, tick)
        tick()

    def _game_finish(self, score, out_of):
        state = self._game
        key, level = state["key"], state["level"]
        quiz = key == "quiz"
        practice = bool(state["round"].get("practice"))
        levelled = key not in games.NO_LEVELS and not practice
        earned = games.stars(score, out_of)
        if not quiz and not practice and state.get("missed_items"):
            uid = _profile().get("user_id")
            try:
                save_tricky(uid, games.remember_tricky(tricky_book(uid), key, state["missed_items"][:10],
                                                       date.today().isoformat()))
            except Exception as exc:
                print(f"[GAMES] Could not keep the tricky ones ({exc}).", flush=True)
        # A new level opens when this was the top open one and it got two stars.
        opened = (levelled and level == state.get("open", level) and level < games.LEVELS
                  and earned >= games.PASS_STARS)
        if quiz:
            self._kg_note("quiz", date.today().isoformat(), detail="daily quiz", score=score,
                          out_of=out_of, once=False)
        elif not practice:      # practice opens no level and wins no sticker
            self._kg_note("game", key, detail=f"level {level}", score=score, out_of=out_of, once=False)
        sticker = None if practice else game_bank.draw_sticker(random.Random(), earned)
        if sticker:
            self._kg_note("sticker", sticker["sticker"], detail=sticker["rarity"], once=False)
        state["token"] = None
        colour = self._game_page("")
        self._round_rect(170, 84, 630, 380, 26, fill="#FFFFFF", outline=colour, width=4,
                         tags=self.OVERLAY_TAG)
        tug = state.get("tug")
        heading = state.get("result_text") or (f"{'You won!' if tug['you'] > tug['liza'] else 'Liza won!' if tug['liza'] > tug['you'] else 'A draw!'}"
                   f"   {tug['you']} \u2013 {tug['liza']}" if tug else f"{score} out of {out_of} points")
        self._overlay_text(400, 118, heading, 20, bold=True, fill=INK)
        for i in range(3):
            self._overlay_text(330 + i * 70, 172, "\u2605" if i < earned else "\u2606", 38,
                               bold=True, fill="#F59E0B" if i < earned else "#CBD5E1")
        news = ("See you tomorrow for a new quiz!" if quiz else
                f"Practice done: {score} of {out_of} fixed!" if practice else
                f"Level {level + 1} unlocked! \U0001F389" if opened else
                "Champion level done! \U0001F3C6" if levelled and level == games.LEVELS and earned >= games.PASS_STARS else
                f"Get {games.PASS_STARS} stars to open level {level + 1}" if levelled and level == state.get("open", level)
                and level < games.LEVELS else "Nice playing!")
        self._overlay_text(400, 222, news, 14, bold=True, fill="#059669" if opened or earned >= 2 else INK_SOFT)
        if state.get("best_streak", 0) >= 3:
            self._overlay_text(400, 248, f"\U0001F525 Best streak: {state['best_streak']} in a row", 10,
                               bold=True, fill="#E11D48")
        # The surprise: a sticker for the book (Me > Stickers).
        rare = sticker and {"rare": "#7C3AED", "legendary": "#F59E0B"}.get(sticker["rarity"])
        if sticker:
            self._round_rect(300, 268, 500, 370, 20, fill="#FFF7E6", outline=rare or "#FDE68A", width=3,
                             tags=self.OVERLAY_TAG)
            self._place_emoji(sticker["sticker"], 400, 306, 48)
            self._overlay_text(400, 352, "New sticker!" if not rare else f"{sticker['rarity'].upper()} sticker!",
                               10, bold=True, fill=rare or "#B45309")
        # The buttons: back, then "Fix my mistakes" when there were any, then
        # the next level or another go.
        missed = state.get("missed_items") or []
        fix = None if quiz else games.fix_round(state["round"], missed)
        again = (lambda: self.show_make()) if key == "make" else (lambda: self.show_game("chats")) \
            if key == "chats" else (lambda: self.start_game(key, level))
        if fix:
            self._kg_class_button(self.KG_ROW_3[1], f"Fix {len(missed)} mistake{'s' if len(missed) > 1 else ''}",
                                  lambda: self._start_round(key, games.fix_round(state["round"], missed), level,
                                                            state.get("open")))
        if opened:
            if not fix:
                self._kg_class_button(self.KG_ROW_3[1], "Play again", again)
            self._kg_class_button(self.KG_ROW_3[2], f"Level {level + 1}", lambda: self.start_game(key, level + 1),
                                  primary=True, arrow="right")
        elif not quiz:
            self._kg_class_button(self.KG_ROW_3[2], "New game" if key in ("make", "chats") else "Play again",
                                  again, primary=True, arrow="right")
        if earned:
            self._wbk_cheer(400, 200, count=24, reach=200)
        _say(([(f"Yay, you fixed {score} of them!", "excited")] if practice else
              [("Wow, three stars!" if earned == 3 else "Well played!" if earned else
                "Good try! Let's play again.", "excited" if earned else "gentle")])
             + ([(f"Level {level + 1} is open!", "excited")] if opened else [])
             + ([("Want to fix the ones you missed?", "warm")] if fix and not practice else [])
             + ([("And a rare sticker!" if rare else "Here's a sticker for you!", "excited")] if sticker else []))

    def _game_page(self, subtitle, progress=None):
        key = self._game["key"]
        title, picture, colour = _title(key)
        rnd = self._game.get("round") or {}
        if key == "make" and rnd.get("topic"):
            title = f"Game: {rnd['topic']}"
        heading = (title if key in games.NO_LEVELS else f"{title}  \u00B7  Practice" if rnd.get("practice")
                   else f"{title}  \u00B7  Level {self._game['level']}")
        self._wbk_page(f"game_{key}", heading, subtitle, accent=colour, badge=picture, progress=progress, plain=True)
        # Liza stands beside the board (bottom left) and plays her own clip: a
        # teacher, not a worksheet. ui._animate moves her with the big mascot.
        self._game_liza_item = self.canvas.create_image(46, 474, anchor="s", tags=self.OVERLAY_TAG)
        _load_small_liza()
        back_at = (96, 236)
        if key == "quiz":
            self._kg_class_button(back_at, "Quiz", self.show_quiz, arrow="left")
        else:
            back = (lambda: self.show_play(getattr(self, "_play_category", None) or "liza")) if key in games.NO_LEVELS \
                else (lambda: self.show_levels(key))
            self._kg_class_button(back_at, "Games" if key in games.NO_LEVELS else "Levels", back,
                                  arrow="left")
        return colour

    def tricky_offer(self):
        """"Welcome back! Last time this one was tricky -- one more go?" over
        the Play page, once a day (games.tricky_offer; hubs.trickyOffer)."""
        uid = _profile().get("user_id")
        today = date.today().isoformat()
        book = tricky_book(uid)
        offer = games.tricky_offer(book, today)
        if not offer or offer["game"] not in games.ALL_KEYS:
            return
        title = _title(offer["game"])[0]
        name = _profile().get("name", "")
        n = len(offer["round"]["questions"])
        tags = (self.OVERLAY_TAG, "tricky")

        def answer(played):
            save_tricky(uid, games.tricky_done(tricky_book(uid), today, offer["day"], offer["game"], played))
            self.canvas.delete("tricky")
            if played:
                rnd = dict(offer["round"], host={"intro": ["Let's try these again. You can do it!"]})
                self._start_round(offer["game"], rnd, 1)
        self._round_rect(250, 78, 788, 410, 28, fill="#B45309", outline="", tags=tags)
        self._round_rect(244, 70, 782, 402, 28, fill="#FFFFFF", outline="#F59E0B", width=4, tags=tags)
        liza = _liza_still(230)
        if liza is not None:
            from PIL import ImageTk
            photo = ImageTk.PhotoImage(liza)
            self._overlay_photos.append(photo)
            self.canvas.create_image(120, 476, image=photo, anchor="s", tags=tags)
        self._overlay_text(270, 104, f"Welcome back, {name}! \U0001F44B", 18, bold=True, fill="#B45309", anchor="w",
                           tags=tags, family=_FACE)
        self._overlay_text(270, 142, f"Last time in {title}, " + ("this one was" if n == 1 else f"{n} questions were")
                           + " a bit tricky:", 11, fill=INK_SOFT, anchor="w", tags=tags, width=520, justify="left")
        self._round_rect(266, 166, 760, 318, 18, fill="#FFFBEB", outline="#FCD34D", width=2, tags=tags)
        self._overlay_text(513, 242, offer["round"]["questions"][0]["prompt"], 13, bold=True, fill=INK, width=490,
                           tags=tags, max_lines=4, family=_FACE)
        for box, label, fill, ink, played in [((450, 334, 570, 384), "Later", "#FFFFFF", INK, False),
                                              ((582, 334, 760, 384), "Let's try again!", "#16A34A", "#FFFFFF", True)]:
            tag = self._wbk_box(*box, fill=fill, outline="#16A34A" if played else "#CBD5E1", radius=18,
                                command=lambda p=played: answer(p))
            self.canvas.addtag_withtag("tricky", tag)
            self._wbk_tagged(self._overlay_text((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, label, 13, bold=True,
                                                fill=ink, tags=tags, family=_FACE), tag)
        _say([(f"Welcome back, {name}! Last time in {title}, " + ("one question was" if n == 1 else
               "some questions were") + " a bit tricky. Shall we try " + ("it" if n == 1 else "them")
              + " again together?", "warm")])

    def _game_liza_tick(self, bucket, index):
        """One frame of the small Liza, from ui._animate (the same clip and frame)."""
        item = getattr(self, "_game_liza_item", None)
        if not item or not (self.overlay or "").startswith("game_"):
            self._game_liza_item = None
            return
        frames = _SMALL_LIZA.get(bucket) or _SMALL_LIZA.get("idle")
        if not frames:
            return
        i = index % len(frames)
        photo = _SMALL_LIZA_TK.get((bucket, i))
        if photo is None:
            from PIL import ImageTk
            photo = _SMALL_LIZA_TK[(bucket, i)] = ImageTk.PhotoImage(frames[i])
        self.canvas.itemconfig(item, image=photo)

    def _visual_card(self, v, colour, token, box=(24, 78, 372, 354), alive=None):
        """The question's picture in a card on the left (game_bank.illustrate /
        the CT makers). Returns redraw(step) for a puzzle that acts its answer
        out, else None. A photo or a story scene shows its emoji until
        pictures.py has it, then swaps in."""
        from PIL import ImageTk
        x0, y0, x1, y1 = box
        w, h = int(x1 - x0 - 18), int(y1 - y0 - 18)
        alive = alive or (lambda: self._game_live(token) and self._game.get("token") == token)
        self._round_rect(x0, y0 + 6, x1, y1 + 6, 22, fill=_shade_hex(colour, -.88), outline="", tags=self.OVERLAY_TAG)
        self._round_rect(x0, y0, x1, y1, 22, fill="#FFFFFF", outline=_shade_hex(colour, -.6), width=3,
                         tags=self.OVERLAY_TAG)
        item = [None]

        def show(img):
            photo = ImageTk.PhotoImage(img)
            self._overlay_photos.append(photo)
            if item[0] is None:
                item[0] = self.canvas.create_image((x0 + x1) / 2, (y0 + y1) / 2, image=photo, tags=self.OVERLAY_TAG)
            else:
                self.canvas.itemconfig(item[0], image=photo)

        kind, query = v.get("kind"), v.get("query")
        if kind in ("photo", "scene"):
            data = pictures.get(kind, query) if query else None
            show(visual_pi.photo(data, w + 2, h + 2) if data else visual_pi.render(v, w, h, colour))
            if query and not data:
                pictures.wanted(kind, query, now=True)

                def poll(n=0):
                    if not alive():
                        return
                    got = pictures.get(kind, query)
                    if got:
                        show(visual_pi.photo(got, w + 2, h + 2))
                    elif n < 15:
                        self.root.after(6000, lambda: poll(n + 1))
                self.root.after(6000, poll)
            return None
        show(visual_pi.render(v, w, h, colour))
        return lambda step: show(visual_pi.render(v, w, h, colour, step=step))

    def _side_slots(self, n, rows, box=(388, 178, 772, 354)):
        """Where n answers go in the column beside a picture (games.js slots)."""
        x, y, x1, y1 = box
        w, h = x1 - x, y1 - y
        if rows:
            rh = min(60, (h - (n - 1) * 8) / n)
            return [(x, y + i * (rh + 8), x + w, y + i * (rh + 8) + rh) for i in range(n)]
        cols = 3 if n == 3 else min(n, 2)
        lines = math.ceil(n / cols)
        cw, ch = (w - (cols - 1) * 10) / cols, min(84, (h - (lines - 1) * 10) / lines)
        return [(x + (i % cols) * (cw + 10), y + (i // cols) * (ch + 10),
                 x + (i % cols) * (cw + 10) + cw, y + (i // cols) * (ch + 10) + ch) for i in range(n)]

    def _answer_box(self, box, option, colour, command, pics=None, rows=False):
        """One answer: its picture over the word when the round has one."""
        x0, y0, x1, y1 = box
        tag = self._wbk_box(x0, y0, x1, y1, fill="#FFFFFF", outline=colour, radius=18, command=command)
        pic = (pics or {}).get(option)
        h = y1 - y0
        if _is_picture(option):
            self._wbk_tagged(self._place_emoji(option, (x0 + x1) / 2, (y0 + y1) / 2, int(min(50, h - 20))), tag)
        elif pic and rows:
            self._wbk_tagged(self._place_emoji(pic, x0 + 24, (y0 + y1) / 2, int(min(28, h - 12))), tag)
            self._wbk_tagged(self._overlay_text(x0 + 44, (y0 + y1) / 2, option, 10, bold=True, fill=INK, anchor="w",
                                                width=x1 - x0 - 56, justify="left"), tag)
        elif pic:
            self._wbk_tagged(self._place_emoji(pic, (x0 + x1) / 2, y0 + h * 0.38, int(min(34, h * 0.45))), tag)
            self._wbk_text((x0 + x1) / 2, y0 + h * 0.76, option, 11, tag)
        elif rows:
            self._wbk_tagged(self._overlay_text(x0 + 16, (y0 + y1) / 2, option, 10, bold=True, fill=INK, anchor="w",
                                                width=x1 - x0 - 28, justify="left"), tag)
        else:
            self._wbk_text((x0 + x1) / 2, (y0 + y1) / 2, option,
                           18 if len(option) <= 3 else 13 if len(option) < 14 else 10, tag)

    def _game_live(self, token):
        return getattr(self, "_game", None) and self._game["token"] == token and \
            self.overlay == f"game_{self._game['key']}"

    # ----- choice: a question and 2-4 answers to tap -----
    def _choice_next(self):
        state = self._game
        questions = state["round"]["questions"]
        if state["index"] >= len(questions):
            self._game_finish(state["score"], state.get("out_of") or len(questions))
            return
        q = questions[state["index"]]
        if state.get("drawn") != state["index"]:      # a new question, not a redraw for a clue
            state["drawn"], state["missed"], state["clues_shown"] = state["index"], False, 1
            state["tries"], state["guided"] = [], False
        colour = self._game_page(q.get("subject") or "Tap the right answer",
                                 progress=(state["index"], state["index"], len(questions)))
        picture = q.get("picture")
        token = state["token"] = random.random()
        v = None if q.get("clues") or picture else q.get("visual")
        if v:
            # Picture on the left, question and answers in the column beside it.
            state["redraw"] = self._visual_card(v, colour, token)
            self._overlay_text(580, 126, q["prompt"], 14 if len(q["prompt"]) < 45 else 12 if len(q["prompt"]) < 90 else 10,
                               bold=True, fill=INK, width=370, family=_FACE)
            rows = bool(q.get("stack")) or _too_long(q["options"])
            boxes = {}
            for option, box in zip(q["options"], self._side_slots(len(q["options"]), rows)):
                self._answer_box(box, option, colour, lambda o=option: self._choice_tap(o, token),
                                 q.get("option_pictures"), rows)
                boxes[option] = box
            state["boxes"] = boxes
            if games.band(_profile().get("class")) > 0:
                self._kg_class_button(self.KG_ROW_3[1], "Hint", lambda: self._choice_hint(q, token))
            self._twist_banner(q)
            _say([(q["prompt"].replace("___", "blank").replace("  ?  ", " or "), "curious")])
            self._clock_bar(token)
            self._arm_nudge(q, token)
            return
        state["redraw"] = None
        if q.get("clues"):
            # A riddle: the clues so far, one per line, hardest first.
            shown = q["clues"][:state["clues_shown"]]
            picture = None
            self._overlay_text(400, 96, q["prompt"], 15, bold=True, fill=INK)
            for i, clue in enumerate(shown):
                self._overlay_text(400, 124 + i * 30, f"{i + 1}. {clue}", 9, bold=i == len(shown) - 1,
                                   fill=INK if i == len(shown) - 1 else INK_SOFT, width=730, max_lines=2)
        if not q.get("clues"):
            self._overlay_text(400, 98 if picture else 118, q["prompt"],
                               15 if picture else 18 if len(q["prompt"]) < 40 else 14, bold=True,
                               fill=INK, width=700)
        if picture:
            self._choice_picture(picture, 140)
        options = q["options"]
        cols = 3 if len(options) == 3 else 2
        w = 220 if cols == 3 else 330
        boxes = {}
        top = 200 if q.get("clues") else 178 if picture else 168
        if q.get("stack"):          # whole sentences (Spot the Fib): one per row
            h = 64 if len(options) <= 3 else 52
            for i, option in enumerate(options):
                y0 = 146 + i * (h + 6)
                tag = self._wbk_box(60, y0, 740, y0 + h, fill="#FFFFFF", outline=colour, radius=16,
                                    command=lambda o=option: self._choice_tap(o, token))
                self._wbk_tagged(self._overlay_text(84, y0 + h / 2, option, 12, bold=True, fill=INK, anchor="w",
                                                    width=640, justify="left"), tag)
                boxes[option] = (60, y0, 740, y0 + h)
            options = []
        for i, option in enumerate(options):
            col, row = i % cols, i // cols
            x0 = 400 - cols * (w + 12) / 2 + col * (w + 12)
            y0 = top + 32 if len(options) <= cols else top + row * (92 if picture or q.get("clues") else 98)
            tag = self._wbk_box(x0, y0, x0 + w, y0 + 84, fill="#FFFFFF", outline=colour, radius=20,
                                command=lambda o=option: self._choice_tap(o, token))
            pic = (q.get("option_pictures") or {}).get(option)
            if _is_picture(option):
                self._wbk_tagged(self._place_emoji(option, x0 + w / 2, y0 + 42, 50), tag)
            elif pic:
                self._wbk_tagged(self._place_emoji(pic, x0 + w / 2, y0 + 32, 36), tag)
                self._wbk_text(x0 + w / 2, y0 + 66, option, 12, tag)
            else:
                size = 22 if len(option) <= 3 else 15 if len(option) < 18 else 11
                self._wbk_text(x0 + w / 2, y0 + 42, option, size, tag)
            boxes[option] = (x0, y0, x0 + w, y0 + 84)
        state["boxes"] = boxes
        if q.get("clues"):
            if state["clues_shown"] < len(q["clues"]):
                self._kg_class_button(self.KG_ROW_3[1], "Next clue", lambda: self._riddle_more(token),
                                      primary=True)
            _say([(q["clues"][state["clues_shown"] - 1], "curious")])
        else:
            if games.band(_profile().get("class")) > 0:
                self._kg_class_button(self.KG_ROW_3[1], "Hint", lambda: self._choice_hint(q, token))
            self._twist_banner(q)
            # She reads every question out: the game is a conversation with her,
            # not a worksheet (and the youngest cannot read the words).
            _say([(q["prompt"].replace("___", "blank").replace("  ?  ", " or "), "curious")])
            self._arm_nudge(q, token)
        self._clock_bar(token)

    def _riddle_more(self, token):
        state = self._game
        if not self._game_live(token) or state.get("token") != token:
            return
        state["clues_shown"] += 1
        self._choice_next()

    def _choice_hint(self, q, token):
        """A clue from her, never the answer (game_bank.HINT_SYSTEM)."""
        self._overlay_text(400, 374, "Liza is thinking of a hint...", 10, bold=True, fill=INK_SOFT)
        messages = game_bank.hint_messages(q["prompt"], q["options"], _profile().get("class"), q.get("picture"))

        def work():
            try:
                text = complete(messages, 400).strip()
            except Exception as exc:
                print(f"[GAMES] Could not hint ({exc}).", flush=True)
                text = "Read the question once more, slowly. Which choices can you rule out?"
            self.root.after(0, lambda: self._choice_why_show(text, token))
        threading.Thread(target=work, daemon=True).start()

    def _choice_picture(self, picture, cy, cx=400, room=640):
        """What the question is about: one picture, a row of them, or a line of text."""
        pictures = [ch for ch in picture if not ch.isspace()]
        if picture.isascii() or any(ch.isalnum() or ch in "+\u20B9" for ch in picture):
            self._overlay_text(cx, cy, picture, 18, bold=True, fill="#B45309")
        elif len(pictures) == 1:
            self._place_emoji(picture, cx, cy, 52)
        else:
            step = min(40, room // len(pictures))
            x = cx - step * (len(pictures) - 1) / 2
            for ch in pictures:
                self._place_emoji(ch, x, cy, step - 6)
                x += step

    def _choice_tap(self, option, token):
        state = self._game
        if not self._game_live(token) or state["token"] != token:
            return
        q = state["round"]["questions"][state["index"]]
        x0, y0, x1, y1 = state["boxes"][option]
        if option != q["answer"]:
            state["missed"] = True
            self._wbk_oops((x0 + x1) / 2, (y0 + y1) / 2)
            tries = state.setdefault("tries", [])
            if option not in tries:
                tries.append(option)
            if len(tries) == 2 and not state.get("guided") and not q.get("clues") and len(q["options"]) > 2:
                self._react("oops")
                self._choice_guide(q, token)
                return
            self._game_oops()
            if games.band(_profile().get("class")) > 0 and not state.get("why_shown"):
                # Liza can say why: the thing a worksheet cannot do.
                state["why_shown"] = True
                self._kg_class_button(self.KG_ROW_3[2], "Why?", lambda o=option: self._choice_why(q, o, token),
                                      primary=True)
            return
        state["token"] = None
        state["why_shown"] = False
        self._game_point(q, not state["missed"], got_there=True)
        self._round_rect(x0, y0, x1, y1, 20, fill="", outline="#22C55E", width=6, tags=self.OVERLAY_TAG)
        self._wbk_cheer((x0 + x1) / 2, (y0 + y1) / 2, count=12, reach=90)
        if q.get("why"):
            self._overlay_text(430, 370, q["why"], 11, bold=True, fill="#059669", width=680)
        state["index"] += 1
        live = state
        # A puzzle with a drawing acts its answer out: the robot walks, the frog hops.
        redraw, n = state.get("redraw"), visual_pi.steps(q.get("visual") or {})
        if redraw and n:
            for k in range(1, n + 1):
                self.root.after(650 * k - 400, lambda k=k: self._game is live and redraw(k))
        self.root.after(900 + 650 * n if redraw and n else 1100 if q.get("why") else 700,
                        lambda: self._game is live and (self.overlay or "").startswith("game_")
                        and self._choice_next())

    def _choice_why(self, q, chosen, token):
        """Ask her to explain the right answer, off the Tk thread."""
        import threading
        self._overlay_text(400, 374, "Liza is thinking...", 10, bold=True, fill=INK_SOFT)
        profile = _profile()
        messages = game_bank.explain_messages(q["prompt"], q["answer"], chosen, profile.get("class"),
                                              q.get("picture"))

        def work():
            try:
                import assistant
                text = assistant.memory_completion(messages).strip()
            except Exception as exc:
                print(f"[GAMES] Could not explain ({exc}).", flush=True)
                text = f"The right answer is {q['answer']}."
            self.root.after(0, lambda: self._choice_why_show(text, token))
        threading.Thread(target=work, daemon=True).start()

    def _choice_why_show(self, text, token):
        state = getattr(self, "_game", None)
        if not state or state.get("token") != token:
            return
        print(f"[GAMES] Why: {text}", flush=True)
        self._round_rect(30, 356, 770, 392, 14, fill="#FEF3C7", outline="#F59E0B", width=2,
                         tags=self.OVERLAY_TAG)
        self._overlay_text(400, 374, text, 9, bold=True, fill=INK, width=720, max_lines=2)
        _say([(text, "gentle")])

    # ----- truefalse: statements against the clock -----
    def _tf_start(self):
        state = self._game
        state["ends"] = None
        self._tf_next()

    def _tf_next(self):
        import time
        state = self._game
        items = state["round"]["statements"]
        if state["ends"] is None:
            state["ends"] = time.time() + state["round"]["seconds"]
        left = state["ends"] - time.time()
        if state["index"] >= len(items) or left <= 0:
            self._game_finish(state["score"], state.get("out_of") or len(items))
            return
        item = items[state["index"]]
        colour = self._game_page("True or false? Beat the clock!",
                                 progress=(state["index"], state["index"], len(items)))
        token = state["token"] = random.random()
        self._round_rect(80, 96, 720, 228, 24, fill="#FFFFFF", outline=colour, width=4, tags=self.OVERLAY_TAG)
        self._overlay_text(400, 162, item["text"], 18 if len(item["text"]) < 36 else 14, bold=True,
                           fill=INK, width=600)
        for side, (label, fill) in enumerate((("\u2714 TRUE", "#16A34A"), ("\u2716 FALSE", "#DC2626"))):
            x0 = 120 if side == 0 else 420
            tag = self._wbk_box(x0, 250, x0 + 260, 330, fill=fill, outline="#FFFFFF", radius=24,
                                command=lambda v=side == 0: self._tf_tap(v, token))
            self._wbk_text(x0 + 130, 290, label, 18, tag, fill="#FFFFFF")
        # The clock: a bar that empties.
        total = state["round"]["seconds"]
        bar = self.canvas.create_rectangle(80, 346, 720, 360, fill="#E2E8F0", outline="", tags=self.OVERLAY_TAG)
        fill = self.canvas.create_rectangle(80, 346, 80 + 640 * left / total, 360, fill="#F59E0B",
                                            outline="", tags=self.OVERLAY_TAG)

        def tick():
            if not self._game_live(token) or state["token"] != token:
                return
            remaining = state["ends"] - time.time()
            if remaining <= 0:
                state["token"] = None
                self._game_finish(state["score"], state.get("out_of") or len(items))
                return
            self.canvas.coords(fill, 80, 346, 80 + 640 * remaining / total, 360)
            self.root.after(250, tick)
        self.root.after(250, tick)
        bar  # (drawn under the fill)
        if state["index"] == 0:
            _say([("True or false? Quick!", "excited")])

    def _tf_tap(self, value, token):
        state = self._game
        if not self._game_live(token) or state["token"] != token:
            return
        state["token"] = None
        item = state["round"]["statements"][state["index"]]
        x = 250 if value else 550
        self._game_point(item, value == item["true"])
        if value == item["true"]:
            self._wbk_cheer(x, 290, count=10, reach=80)
        else:
            self._wbk_oops(x, 290)
        state["index"] += 1
        live = state
        self.root.after(450, lambda: self._game is live and (self.overlay or "").startswith("game_")
                        and self._tf_next())

    # ----- order: tap them in the right order -----
    def _order_draw(self):
        state = self._game
        rounds = state["round"]["rounds"]
        if state["index"] >= len(rounds):
            self._game_finish(state["score"], state.get("out_of") or len(rounds))
            return
        rnd = rounds[state["index"]]
        done = state.setdefault("placed", [])
        colour = self._game_page(rnd["prompt"], progress=(state["index"], state["index"], len(rounds)))
        self._overlay_text(400, 106, rnd["prompt"], 17, bold=True, fill=INK)
        n = len(rnd["answer"])
        w = min(170, 720 // n)
        # The row they are building, then what is left to tap.
        for i in range(n):
            x0 = 400 - n * w / 2 + i * w
            filled = i < len(done)
            self._round_rect(x0 + 5, 136, x0 + w - 5, 210, 16, fill="#DCFCE7" if filled else "#FFFFFF",
                             outline="#94A3B8", width=2, tags=self.OVERLAY_TAG)
            self._overlay_text(x0 + 22, 150, str(i + 1), 9, bold=True, fill=INK_SOFT)
            if filled:
                self._order_face(rnd["answer"][i], x0 + w / 2, 175, w)
        x = 400 - n * w / 2
        for item in rnd["items"]:
            if item not in done:
                tag = self._wbk_box(x + 5, 250, x + w - 5, 330, fill=colour, outline="#FFFFFF", radius=18,
                                    command=lambda it=item: self._order_tap(it))
                self._wbk_tagged(self._order_face(item, x + w / 2, 290, w, "#FFFFFF"), tag)
            x += w
        if not done:
            _say([(rnd["prompt"], "curious")])

    def _order_face(self, item, cx, cy, w, fill=INK):
        if _is_picture(item):
            return self._place_emoji(item, cx, cy, 44)
        return self._overlay_text(cx, cy, item, 14 if len(item) < 10 else 10, bold=True, fill=fill,
                                  width=w - 16)

    def _order_tap(self, item):
        state = self._game
        if not state or state["index"] >= len(state["round"]["rounds"]):
            return
        rounds = state["round"]["rounds"]
        rnd = rounds[state["index"]]
        done = state.setdefault("placed", [])
        if item != rnd["answer"][len(done)]:
            state["missed"] = True
            self._wbk_oops(400, 290)
            return
        done.append(item)
        if len(done) < len(rnd["answer"]):
            self._order_draw()
            return
        self._game_point(rnd, not state["missed"], got_there=True)
        state["index"] += 1
        state["placed"], state["missed"] = [], False
        self._order_draw_last(rnd)

    def _order_draw_last(self, rnd):
        state = self._game
        state["index"] -= 1
        state["placed"] = list(rnd["answer"])
        self._order_draw()
        state["index"] += 1
        state["placed"] = []
        self._wbk_cheer(400, 175, count=16, reach=160)
        live = state
        self.root.after(1000, lambda: self._game is live and (self.overlay or "").startswith("game_")
                        and self._order_draw())

    # ----- Number Pop -----
    def _pop_start(self):
        state = self._game
        q = state["round"]["questions"][state["index"]]
        state["missed"] = False
        colour = self._game_page("Pop the bubble with the answer",
                                 progress=(state["index"], state["index"], len(state["round"]["questions"])))
        self._overlay_text(400, 108, q["question"], 22, bold=True, fill=INK)
        token = state["token"]
        rng = random.Random()
        bubbles = []
        for i, choice in enumerate(q["choices"]):
            x = 90 + i * 124
            y = rng.randint(196, 336)
            tag = f"bubble{i}{rng.random():.6f}"
            oval = self.canvas.create_oval(x - 46, y - 46, x + 46, y + 46, fill="#FFFFFF",
                                           outline=colour, width=5, tags=(self.OVERLAY_TAG, tag))
            text = self.canvas.create_text(x, y, text=choice, font=self._font(18, True), fill=INK,
                                           tags=(self.OVERLAY_TAG, tag))
            self.canvas.tag_bind(tag, "<Button-1>", lambda e, c=choice, t=tag: self._pop_tap(c, t, token))
            bubbles.append({"tag": tag, "oval": oval, "text": text, "x": x, "y": y,
                            "phase": rng.random() * 6.28})
        state["bubbles"] = bubbles
        speed = 0.6 + 0.25 * state["level"]

        def float_up():
            if not self._game_live(token) or state["bubbles"] is not bubbles:
                return
            for b in bubbles:
                b["y"] -= speed
                if b["y"] < 190:       # under the question, never over it
                    b["y"] = 336
                b["phase"] += 0.08
                x = b["x"] + 6 * math.sin(b["phase"])
                self.canvas.coords(b["oval"], x - 46, b["y"] - 46, x + 46, b["y"] + 46)
                self.canvas.coords(b["text"], x, b["y"])
            self.root.after(TICK_MS, float_up)
        self.root.after(TICK_MS, float_up)
        if state["index"] == 0:
            _say([("Pop the bubble with the right answer!", "excited")])

    def _pop_tap(self, choice, tag, token):
        state = self._game
        if not self._game_live(token) or state["index"] >= len(state["round"]["questions"]):
            return
        q = state["round"]["questions"][state["index"]]
        x0, y0, x1, y1 = self.canvas.bbox(tag) or (400, 240, 400, 240)
        if choice != q["answer"]:
            state["missed"] = True
            self._wbk_oops((x0 + x1) / 2, (y0 + y1) / 2)
            for item in self.canvas.find_withtag(tag):
                if self.canvas.type(item) == "oval":
                    self.canvas.itemconfigure(item, outline="#CBD5E1")
            return
        self._game_point(q, not state["missed"], got_there=True)
        state["bubbles"] = []
        self.canvas.delete(tag)
        self._wbk_cheer((x0 + x1) / 2, (y0 + y1) / 2, count=12, reach=80)
        state["index"] += 1
        done = state["index"] >= len(state["round"]["questions"])
        self.root.after(500, lambda: self._game_live(token) and (
            self._game_finish(state["score"], state.get("out_of") or len(state["round"]["questions"])) if done
            else self._pop_start()))

    # ----- Word Builder -----
    def _words_draw(self):
        state = self._game
        words = state["round"]["words"]
        word = words[state["index"]]
        state.setdefault("typed", "")
        self._game_page("Tap the letters in order", progress=(state["index"], state["index"], len(words)))
        clue = word["clue"]
        if len(clue) <= 3:          # a picture
            self._place_emoji(clue, 400, 128, 64)
        else:
            self._overlay_text(400, 120, clue, 15, bold=True, fill=INK, width=640)
        # The slots, filled as far as they have got.
        n = len(word["word"])
        size = min(64, 640 // n)
        x = 400 - (n * size) / 2
        for i, letter in enumerate(word["word"]):
            filled = i < len(state["typed"])
            self._round_rect(x + 4, 178, x + size - 4, 178 + size - 8, 12,
                             fill="#DCFCE7" if filled else "#FFFFFF", outline="#94A3B8", width=2,
                             tags=self.OVERLAY_TAG)
            if filled:
                self.canvas.create_text(x + size / 2, 178 + (size - 8) / 2, text=letter,
                                        font=self._font(20, True), fill=INK, tags=self.OVERLAY_TAG)
            x += size
        # The letter tiles; one used is gone.
        used = list(state.get("used", []))
        tiles = word["letters"]
        width = min(72, 700 // len(tiles))
        x = 400 - len(tiles) * width / 2
        for i, letter in enumerate(tiles):
            if i not in used:
                tag = self._wbk_box(x + 4, 290, x + width - 4, 290 + width - 8, fill="#FEF3C7",
                                    outline="#F59E0B", radius=12,
                                    command=lambda i=i: self._words_tap(i))
                self._wbk_text(x + width / 2, 290 + (width - 8) / 2, letter, 20, tag)
            x += width
        if not state["typed"]:
            _say([(clue if len(clue) > 3 else "What is this?", "curious")])

    def _words_tap(self, i):
        state = self._game
        if not state or state["index"] >= len(state["round"]["words"]):
            return       # the round is over; the end card is on its way
        word = state["round"]["words"][state["index"]]
        letter = word["letters"][i]
        need = word["word"][len(state["typed"])]
        if letter != need:
            state["missed"] = True
            self._wbk_oops(400, 320)
            return
        state["typed"] += letter
        state.setdefault("used", []).append(i)
        if state["typed"] != word["word"]:
            self._words_draw()
            return
        self._game_point(word, not state["missed"], got_there=True)
        state["index"] += 1
        state["typed"], state["used"], state["missed"] = "", [], False
        self._words_draw_done(word["word"])

    def _words_draw_done(self, word):
        state = self._game
        token = state["token"]
        self._wbk_cheer(400, 210, count=16, reach=140)
        _say([(word.lower(), "excited")])
        words = state["round"]["words"]
        done = state["index"] >= len(words)
        self.root.after(1100, lambda: self._game_live(token) and (
            self._game_finish(state["score"], state.get("out_of") or len(words)) if done else self._words_draw()))

    # ----- Memory Match -----
    def _pairs_start(self):
        state = self._game
        state.update(up=[], matched=set(), misses=0)
        self._pairs_draw()
        _say([("Find the pairs that go together!", "excited")])

    def _pairs_draw(self):
        state = self._game
        cards = state["round"]["cards"]
        self._game_page("Turn over two cards. Do they go together?")
        cols = 4 if len(cards) <= 8 else 6 if len(cards) <= 12 else 8
        rows = math.ceil(len(cards) / cols)
        w = min(130, 700 // cols)
        h = min(96, 270 // rows)
        x_start = 400 - cols * w / 2
        for i, card in enumerate(cards):
            x0 = x_start + (i % cols) * w + 4
            y0 = 90 + (i // cols) * h + 4
            shown = i in state["up"] or card["pair"] in state["matched"]
            tag = self._wbk_box(x0, y0, x0 + w - 8, y0 + h - 8,
                                fill="#DCFCE7" if card["pair"] in state["matched"] else
                                "#FFFFFF" if shown else "#7C3AED",
                                outline="#7C3AED", radius=14, command=lambda i=i: self._pairs_tap(i))
            cx, cy = x0 + (w - 8) / 2, y0 + (h - 8) / 2
            if shown:
                face = card["face"]
                item = (self._place_emoji(face, cx, cy, 40) if len(face) <= 2 and not face.isalnum()
                        else None)
                if item is None:
                    item = self._overlay_text(cx, cy, face, 14 if len(face) < 8 else 10, bold=True,
                                              fill=INK, width=w - 16)
                self._wbk_tagged(item, tag)
            else:
                self._wbk_text(cx, cy, "?", 22, tag, fill="#FFFFFF")

    def _pairs_tap(self, i):
        state = self._game
        cards = state["round"]["cards"]
        if i in state["up"] or cards[i]["pair"] in state["matched"] or len(state["up"]) >= 2:
            return
        state["up"].append(i)
        self._pairs_draw()
        if len(state["up"]) < 2:
            return
        a, b = (cards[j] for j in state["up"])
        token = state["token"]
        if a["pair"] == b["pair"]:
            state["matched"].add(a["pair"])
            state["up"] = []
            self._pairs_draw()
            self._wbk_cheer(400, 230, count=12, reach=120)
            pairs = state["round"]["pairs"]
            if len(state["matched"]) == pairs:
                # Every pair, less one for each two wrong turns past a free few.
                score = max(0, pairs - max(0, state["misses"] - pairs) // 2)
                self.root.after(900, lambda: self._game_live(token) and self._game_finish(score, pairs))
            return
        state["misses"] += 1

        def turn_back():
            if self._game_live(token):
                state["up"] = []
                self._pairs_draw()
        self.root.after(900, turn_back)

    # ----- Sort It -----
    def _sort_next(self):
        state = self._game
        data = state["round"]
        items = data["items"]
        if state["index"] >= len(items):
            self._game_finish(state["score"], state.get("out_of") or len(items))
            return
        item = items[state["index"]]
        colour = self._game_page("Which basket does it go in? Tap it!",
                                 progress=(state["index"], state["index"], len(items)))
        token = state["token"] = random.random()
        for side, name in enumerate(data["baskets"]):
            x0 = 60 if side == 0 else 440
            self._wbk_box(x0, 290, x0 + 300, 372, fill=colour if side == 0 else "#F59E0B",
                          outline="#FFFFFF", radius=20, command=lambda s=side: self._sort_tap(s, token))
            self._overlay_text(x0 + 150, 331, f"\U0001F9FA  {name}", 16, bold=True, fill="#FFFFFF")
        thing = item["thing"]
        picture = len(thing) <= 2 and not thing.isalnum()
        falling = (self._place_emoji(thing, 400, 100, 60) if picture else
                   self.canvas.create_text(400, 100, text=thing, font=self._font(22, True), fill=INK,
                                           tags=self.OVERLAY_TAG))
        state["falling"] = falling
        steps = max(1, data["fall_ms"] // TICK_MS)
        if state["index"] == 0:
            _say([(f"{data['baskets'][0]} or {data['baskets'][1]}?", "curious")])
        elif not picture:
            _say([(thing, "curious")])

        def fall(n=0):
            if not self._game_live(token) or state["token"] != token:
                return
            if n >= steps:
                self._sort_tap(None, token)       # it reached the floor: a miss
                return
            self.canvas.coords(falling, 400, 100 + 160 * n / steps)
            self.root.after(TICK_MS, lambda: fall(n + 1))
        self.root.after(TICK_MS, fall)

    def _sort_tap(self, side, token):
        state = self._game
        if not self._game_live(token) or state["token"] != token:
            return
        state["token"] = random.random()       # one answer per thing
        right = state["round"]["items"][state["index"]]["side"]
        self._game_point({}, side == right)
        if side == right:
            self._wbk_cheer(210 if side == 0 else 590, 300, count=12, reach=90)
        else:
            self._wbk_oops(210 if right == 0 else 590, 330)
            name = state["round"]["baskets"][right]
            self._overlay_text(400, 250, f"That one is {name}", 13, bold=True, fill="#B45309")
        state["index"] += 1
        live = state["token"]
        self.root.after(900 if side == right else 1500,
                        lambda: state["token"] == live and (self.overlay or "").startswith("game_")
                        and self._sort_next())

    # ----- Spelling Bee: she says the word, they spell it on the keyboard -----
    def _bee_draw(self):
        state = self._game
        words = state["round"]["words"]
        if state["index"] >= len(words):
            self._game_finish(state["score"], state.get("out_of") or len(words))
            return
        word = words[state["index"]]
        state.setdefault("typed", "")
        fresh = not state["typed"] and state.get("drawn") != state["index"]
        if fresh:
            state["drawn"], state["missed"] = state["index"], False
        self._game_page("Listen, then spell the word", progress=(state["index"], state["index"], len(words)))
        self._twist_banner(word) if fresh else None
        n = len(word["word"])
        size = min(52, 640 // n)
        x = 400 - n * size / 2
        for i in range(n):
            filled = i < len(state["typed"])
            self._round_rect(x + 3, 90, x + size - 3, 90 + size - 6, 10, fill="#DCFCE7" if filled else "#FFFFFF",
                             outline="#94A3B8", width=2, tags=self.OVERLAY_TAG)
            if filled:
                self.canvas.create_text(x + size / 2, 90 + (size - 6) / 2, text=state["typed"][i],
                                        font=self._font(18, True), fill=INK, tags=self.OVERLAY_TAG)
            x += size
        # The keyboard: three rows, like a real one.
        for r, row in enumerate(("QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")):
            kw = 64
            x = 400 - len(row) * (kw + 6) / 2
            for letter in row:
                key = self._wbk_box(x, 170 + r * 64, x + kw, 226 + r * 64, fill="#FEF3C7", outline="#F59E0B",
                                    radius=10, shadow=False, command=lambda c=letter: self._bee_key(c))
                self._wbk_text(x + kw / 2, 198 + r * 64, letter, 16, key)
                x += kw + 6
        self._kg_class_button(self.KG_ROW_3[1], "Say it again",
                              lambda: _say([(word["say"], "curious")]), primary=True)
        self._kg_class_button(self.KG_ROW_3[2], "Rub out", self._bee_back)
        if fresh:
            _say([("Spell...", "curious"), (word["say"], "curious")])

    def _bee_key(self, letter):
        state = self._game
        words = state["round"]["words"]
        if state["index"] >= len(words):
            return
        word = words[state["index"]]
        state["typed"] += letter
        if len(state["typed"]) < len(word["word"]):
            self._bee_draw()
            return
        right = state["typed"] == word["word"]
        self._game_point(word, right and not state["missed"])
        if not right:
            state["missed"] = True
            self._bee_draw()
            self._overlay_text(400, 160, f"Not quite! It's {word['word']}.  Let's try the next one.", 11,
                               bold=True, fill="#B45309")
            _say([(f"It's spelled {' '.join(word['word'])}.", "gentle")])
        else:
            self._wbk_cheer(400, 118, count=16, reach=140)
        state["index"] += 1
        state["typed"] = ""
        live = state
        self.root.after(1000 if right else 2600, lambda: self._game is live and (self.overlay or "").startswith("game_")
                        and self._bee_draw())

    def _bee_back(self):
        state = self._game
        state["typed"] = state.get("typed", "")[:-1]
        self._bee_draw()

    # ----- Say It: a picture and a word; the child says it, Liza listens -----
    # (game_bank.say_score / say_line; games.word_result keeps the word book.)
    def _say_draw(self, status=None):
        state = self._game
        words = state["round"]["words"]
        if state["index"] >= len(words):
            self._game_finish(state["score"], state.get("out_of") or 3 * len(words))
            return
        word = words[state["index"]]
        fresh = state.get("drawn") != state["index"]
        if fresh:
            state.update(drawn=state["index"], go=0, best=0, last=None, listening=False)
        colour = self._game_page("Listen, then say it!", progress=(state["index"], state["index"], len(words)))
        x0, y0, x1, y1 = 60, 78, 372, 330
        self._round_rect(x0, y0 + 6, x1, y1 + 6, 22, fill=_shade_hex(colour, -.88), outline="", tags=self.OVERLAY_TAG)
        self._round_rect(x0, y0, x1, y1, 22, fill="#FFFFFF", outline=_shade_hex(colour, -.6), width=3,
                         tags=self.OVERLAY_TAG)
        if word.get("picture"):
            self._place_emoji(word["picture"], (x0 + x1) / 2, (y0 + y1) / 2, 150)
        else:
            self._overlay_text((x0 + x1) / 2, (y0 + y1) / 2, "\U0001F5E3\uFE0F", 72, tags=self.OVERLAY_TAG)
        if word.get("review"):
            self._round_rect(x0 + 10, y0 + 10, x0 + 170, y0 + 40, 14, fill="#FEF3C7", outline="#F59E0B", width=2,
                             tags=self.OVERLAY_TAG)
            self._overlay_text(x0 + 90, y0 + 25, "\U0001F501 Practice word", 10, bold=True, fill="#B45309")
        size = 40 if len(word["word"]) <= 9 else 30 if len(word["word"]) <= 13 else 24
        self._overlay_text(580, 140, word["word"], size, bold=True, fill=INK, family=_FACE)
        stars = state.get("last")
        for i in range(3):
            lit = stars is not None and i < stars
            self._overlay_text(510 + i * 70, 220, "\u2605" if lit else "\u2606", 34, bold=True,
                               fill="#F59E0B" if lit else "#CBD5E1")
        listening = state.get("listening")
        self._overlay_text(580, 286, status or ("\U0001F3A4 I'm listening..." if listening else
                                                "Tap \u201cSay it\u201d and say the word"),
                           13, bold=True, fill="#059669" if listening else INK_SOFT)
        self._kg_class_button(self.KG_ROW_3[1], "Hear it", lambda: _say([(word["word"], "curious")]))
        self._kg_class_button(self.KG_ROW_3[2], "Say it", self._say_listen, primary=True)
        if fresh:
            _say([("Let's practise this one again!" if word.get("review") else "Say...", "curious"),
                  (f"{word['word']}.", "curious")])
            self._say_listen()

    def _say_listen(self):
        state = self._game
        if state.get("listening") or state["index"] >= len(state["round"]["words"]):
            return
        index = state["index"]
        word = state["round"]["words"][index]
        here = lambda: self._game is state and state["index"] == index and (self.overlay or "").startswith("game_")
        state["listening"] = True

        def start():
            if not here():
                state["listening"] = False
                return
            self._say_draw()
            self._react("nudge", "I'm listening...")
            self._kg_begin_listen(6, phrase_limit=5, end_silence=1.0)
            poll()

        def poll():
            heard = self._kg_take_listen_result()
            if heard is None:
                self.root.after(150, poll)
                return
            state["listening"] = False
            if not here():
                return
            print(f"[GAMES] Say It {word['word']!r}: heard {heard!r}", flush=True)
            self._say_heard(word, heard)
        self._kg_after_speaking(start)

    def _say_heard(self, word, heard):
        state = self._game
        stars = game_bank.say_score(word["word"], heard)
        if heard:
            state["go"] += 1
        state["best"], state["last"] = max(state["best"], stars), stars
        done = stars == 3 or state["go"] >= 2
        name = _profile().get("name", "") if stars == 3 and random.random() < 0.4 else ""
        lines = game_bank.say_line(word["word"], stars, heard, done, name)
        self._say_draw(status=f"I heard: \u201c{heard.strip()[:30]}\u201d" if heard else "I couldn't hear you")
        if stars == 3:
            self._react("happy")
            self._wbk_cheer(580, 140, count=16, reach=140)
        elif heard:
            self._react("oops" if done else "nudge")
        _say(lines)
        if not heard:
            return                      # they tap Say it again
        if not done:
            self._say_listen()          # one more go, after her example
            return
        state["score"] += state["best"]
        uid = _profile().get("user_id")
        try:
            save_tricky(uid, games.word_result(tricky_book(uid), word["word"], state["best"], date.today().isoformat(),
                                               word.get("picture", "")))
        except Exception as exc:
            print(f"[GAMES] Could not keep the word ({exc}).", flush=True)
        state["index"] += 1
        live = state
        self._kg_after_speaking(lambda: self.root.after(700, lambda: self._game is live and
                                                        (self.overlay or "").startswith("game_") and self._say_draw()))

    # ----- shared by the KG play-time screens -----
    def _game_here(self):
        """A test that this round, at this step, is still the one on screen."""
        state, index = self._game, self._game["index"]
        return lambda: self._game is state and state["index"] == index and (self.overlay or "").startswith("game_")

    def _game_listen(self, done, seconds=6, phrase=5, end=1.0):
        """Once Liza has finished talking, listen; then done(heard) if the step is still on."""
        here = self._game_here()

        def start():
            if not here():
                return
            self._react("nudge", "I'm listening...")
            self._kg_begin_listen(seconds, phrase_limit=phrase, end_silence=end)
            poll()

        def poll():
            heard = self._kg_take_listen_result()
            if heard is None:
                self.root.after(150, poll)
            elif here():
                done((heard or "").strip())
        self._kg_after_speaking(start)

    def _game_next(self, draw, delay=900):
        """On to the next step once she has finished her line."""
        state = self._game
        state["index"] += 1
        self._kg_after_speaking(lambda: self.root.after(delay, lambda: self._game is state and
                                                        (self.overlay or "").startswith("game_") and draw()))

    # ----- Picture Puzzle: tap two pieces to swap them (game_bank.jigsaw_round) -----
    JIG_BOX = (220, 88, 700, 388)

    def _jig_draw(self):
        from PIL import Image, ImageTk
        state = self._game
        puzzles = state["round"]["puzzles"]
        if state["index"] >= len(puzzles):
            self._game_finish(state["score"], state.get("out_of") or len(puzzles))
            return
        puzzle = puzzles[state["index"]]
        g = puzzle["grid"]
        x0, y0, x1, y1 = self.JIG_BOX
        w, h = (x1 - x0) // g, (y1 - y0) // g
        if state.get("jig_for") != state["index"]:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "UI", "jigsaw", f"{puzzle['picture']}.jpg")
            whole = Image.open(path).convert("RGB").resize((w * g, h * g), Image.LANCZOS)
            pieces = [whole.crop((c * w, r * h, c * w + w, r * h + h)) for r in range(g) for c in range(g)]
            order = list(range(g * g))
            while order == sorted(order):
                random.shuffle(order)
            state.update(jig_for=state["index"], jig_done=False, jig_whole=ImageTk.PhotoImage(whole),
                         jig_pieces=[ImageTk.PhotoImage(pc) for pc in pieces], jig_order=order, jig_pick=None)
            _say([("Swap the pieces to fix the picture! Tap one piece, then another.", "excited")])
        self._game_page("Tap two pieces to swap them", progress=(state["index"], state["index"], len(puzzles)))
        self._round_rect(x0 - 8, y0 - 8, x1 + 8, y1 + 8, 14, fill="#FED7AA", outline="#F97316", width=3,
                         tags=self.OVERLAY_TAG)
        for slot, piece in enumerate(state["jig_order"]):
            r, c = divmod(slot, g)
            px, py = x0 + c * w, y0 + r * h
            item = self.canvas.create_image(px, py, image=state["jig_pieces"][piece], anchor="nw", tags=self.OVERLAY_TAG)
            picked = state["jig_pick"] == slot
            edge = self.canvas.create_rectangle(px + 1, py + 1, px + w - 1, py + h - 1, outline="#F59E0B" if picked
                                                else "#FFFFFF", width=6 if picked else 2, tags=self.OVERLAY_TAG)
            for it in (item, edge):
                self.canvas.tag_bind(it, "<Button-1>", lambda e, sl=slot: self._overlay_press(e, lambda: self._jig_tap(sl)))
        self._kg_class_button(self.KG_ROW_3[2], "Peek", self._jig_peek, primary=True)

    def _jig_peek(self):
        state = self._game
        x0, y0, _x1, _y1 = self.JIG_BOX
        self.canvas.create_image(x0, y0, image=state["jig_whole"], anchor="nw", tags=(self.OVERLAY_TAG, "jig_peek"))
        self.root.after(1800, lambda: self.canvas.delete("jig_peek"))

    def _jig_tap(self, slot):
        state = self._game
        if state.get("jig_done"):
            return
        pick = state["jig_pick"]
        if pick is None:
            state["jig_pick"] = slot
        elif pick == slot:
            state["jig_pick"] = None
        else:
            order = state["jig_order"]
            order[pick], order[slot] = order[slot], order[pick]
            state["jig_pick"] = None
        self._jig_draw()
        if state["jig_order"] == sorted(state["jig_order"]):
            state["jig_done"] = True
            self._wbk_cheer(460, 238, count=24, reach=200)
            self._react("happy")
            state["score"] += 1
            _say([(random.choice(["You fixed it! What a lovely picture!", "Yay, all done! Brilliant!",
                                  "Perfect! You're a puzzle star!"]), "excited")])
            self._game_next(self._jig_draw, 1400)

    # ----- Music Time: tap the glowing key (game_bank.music_round) -----
    MUSIC_COLOURS = ["#EF4444", "#F97316", "#EAB308", "#22C55E", "#06B6D4", "#3B82F6", "#8B5CF6", "#EC4899"]
    NOTE_HZ = {"C": 261.63, "D": 293.66, "E": 329.63, "F": 349.23, "G": 392.0, "A": 440.0, "B": 493.88, "C2": 523.25}
    _NOTE_SOUND = {}

    def _play_note(self, note, instrument):
        """One note, made here (numpy) and played next to her voice (the speaker's dmix)."""
        import subprocess
        import numpy as np
        import config
        data = self._NOTE_SOUND.get((note, instrument))
        if data is None:
            rate, f = 24000, self.NOTE_HZ[note]
            t = np.arange(int(rate * 0.8)) / rate
            if instrument == "piano":
                wave = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t) + 0.2 * np.sin(6 * np.pi * f * t)) * np.exp(-3 * t)
            else:       # xylophone: a bright strike that dies away quickly
                wave = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 3.9 * f * t) * np.exp(-25 * t)) * np.exp(-5 * t)
            wave *= np.minimum(1, t / 0.004)
            data = (wave / np.max(np.abs(wave)) * 0.7 * 32767).astype(np.int16).tobytes()
            self._NOTE_SOUND[(note, instrument)] = data
        try:
            proc = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", "24000", "-c", "1",
                                     "-D", config.AUDIO_OUTPUT_DEVICE], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threading.Thread(target=proc.communicate, args=(data,), daemon=True).start()
        except OSError as exc:
            print(f"[GAMES] Could not play the note ({exc}).", flush=True)

    def _music_draw(self, lit=None):
        state = self._game
        rnd = state["round"]
        songs = rnd["songs"]
        if state["index"] >= len(songs):
            self._game_finish(state["score"], state.get("out_of") or len(songs))
            return
        song = songs[state["index"]]
        if state.get("music_for") != state["index"]:
            state.update(music_for=state["index"], music_at=0, music_done=False)
            _say([(f"Let's play {song['name']}! Tap the key that glows.", "excited")])
        keys = game_bank.MUSIC_KEYS
        want = song["notes"][state["music_at"]] if state["music_at"] < len(song["notes"]) else None
        self._game_page(f"\u266A {song['name']}  \u00B7  {state['music_at']} of {len(song['notes'])} notes",
                        progress=(state["index"], state["index"], len(songs)))
        piano = rnd["instrument"] == "piano"
        n = len(keys)
        kw = 72
        x = 400 - n * (kw + 8) / 2 + 40
        for i, key in enumerate(keys):
            top = 100 if piano else 96 + i * 12
            bottom = 372 if piano else 360 - i * 8
            glow = key == want
            fill = ("#FFFFFF" if piano else self.MUSIC_COLOURS[i])
            if lit == key:
                fill = "#FDE68A"
            tag = self._wbk_box(x, top, x + kw, bottom, fill=fill, outline="#F59E0B" if glow else "#94A3B8",
                                width=6 if glow else 2, radius=12, shadow=not piano,
                                command=lambda k=key: self._music_tap(k))
            self._wbk_tagged(self._overlay_text(x + kw / 2, bottom - 26, key.replace("2", ""), 16, bold=True,
                                                fill=INK if piano else "#FFFFFF"), tag)
            if glow:
                self._overlay_text(x + kw / 2, top - 4, "\u25BC", 14, bold=True, fill="#F59E0B")
            x += kw + 8
        self._kg_class_button(self.KG_ROW_3[1], "Hear it", self._music_demo)

    def _music_tap(self, key):
        state = self._game
        song = state["round"]["songs"][state["index"]]
        self._play_note(key, state["round"]["instrument"])
        if state.get("music_demo") or state.get("music_done"):
            return
        if state["music_at"] < len(song["notes"]) and key == song["notes"][state["music_at"]]:
            state["music_at"] += 1
        self._music_draw(lit=key)
        self.root.after(180, lambda: self._game is state and state.get("music_for") == state["index"] and self._music_draw())
        if state["music_at"] >= len(song["notes"]):
            state["music_done"] = True
            state["score"] += 1
            self._wbk_cheer(400, 200, count=24, reach=200)
            self._react("happy")
            _say([(random.choice(["Beautiful music!", "You played the whole song!", "What a lovely song!"]), "excited")])
            self._game_next(self._music_draw, 1200)

    def _music_demo(self):
        """Liza plays the song once, lighting each key, then hands it back."""
        state = self._game
        song = state["round"]["songs"][state["index"]]
        if state.get("music_demo"):
            return
        state["music_demo"] = True
        here = self._game_here()

        def step(i):
            if not here():
                state["music_demo"] = False
                return
            if i >= len(song["notes"]):
                state["music_demo"] = False
                self._music_draw()
                return
            self._play_note(song["notes"][i], state["round"]["instrument"])
            self._music_draw(lit=song["notes"][i])
            self.root.after(480, lambda: step(i + 1))
        step(0)

    # ----- Move with Liza: she says a move, the camera checks it (game_bank.move_round) -----
    def _move_draw(self, status=None):
        state = self._game
        moves = state["round"]["moves"]
        if state["index"] >= len(moves):
            try:
                import camera
                camera.stop_live("game over")
            except Exception:
                pass
            self._game_finish(state["score"], state.get("out_of") or len(moves))
            return
        move = moves[state["index"]]
        fresh = state.get("move_for") != state["index"]
        if fresh:
            state.update(move_for=state["index"], move_tries=0, move_busy=False)
        if "move_cam" not in state:         # asked once a round: no camera means the child's honest tap
            state["move_cam"] = None

            def probe():
                try:
                    import camera
                    state["move_cam"] = bool(camera.sensor())
                except Exception:
                    state["move_cam"] = False
            threading.Thread(target=probe, daemon=True).start()
        self._game_page("Copy Liza's move!", progress=(state["index"], state["index"], len(moves)))
        self._round_rect(80, 96, 440, 372, 24, fill="#FFF7ED", outline="#F97316", width=3, tags=self.OVERLAY_TAG)
        self._place_emoji(move["picture"], 260, 190, 110)
        self._overlay_text(260, 290, move["say"], 16, bold=True, fill=INK, width=330, family=_FACE)
        self._overlay_text(260, 340, status or "", 12, bold=True, fill="#059669")
        self._overlay_text(618, 140, "\U0001F4F7 Liza is watching" if state["move_cam"] is not False else
                           "Do the move, then tap \u201cI did it!\u201d", 11, bold=True, fill=INK_SOFT, width=280)
        self._kg_class_button(self.KG_ROW_3[2], "I did it!", lambda: self._move_result(True, honest=True), primary=True)
        self.canvas.tag_raise("camview")
        if fresh:
            _say([(move["say"], "excited")])
            self._kg_after_speaking(self._move_count)

    def _move_count(self, n=3):
        state = self._game
        if state.get("move_busy") or state["index"] >= len(state["round"]["moves"]):
            return
        here = self._game_here()
        if not here():
            return
        if state.get("move_cam") is None and n == 3:      # still finding out: wait for the probe
            self.root.after(300, lambda: here() and self._move_count(3))
            return
        if state.get("move_cam") is False:
            self._move_draw()
            return
        if n:
            self._move_draw(status=f"{n}...")
            self.root.after(800, lambda: here() and self._move_count(n - 1))
            return
        state["move_busy"] = True
        self._move_draw(status="Hold it! \U0001F4F8")
        move = state["round"]["moves"][state["index"]]

        def look():
            try:
                import io
                import camera
                from PIL import Image
                photo, why = camera.look("move game")
                ok = None if photo is None else pictures.ask_yes(Image.open(io.BytesIO(photo.jpeg)),
                                                                game_bank.MOVE_CHECK.format(what=move["check"]))
            except Exception as exc:
                print(f"[GAMES] Move check failed ({exc}).", flush=True)
                ok = None
            print(f"[GAMES] Move {move['say']!r}: {ok}", flush=True)
            self.root.after(0, lambda: here() and self._move_result(ok))
        threading.Thread(target=look, daemon=True).start()

    def _move_result(self, ok, honest=False):
        state = self._game
        if state["index"] >= len(state["round"]["moves"]):
            return
        state["move_busy"] = False
        if ok:
            state["score"] += 1
            self._react("happy")
            self._wbk_cheer(260, 190, count=18, reach=140)
            _say([(random.choice(["Great job!" if honest else "I saw that! Great moves!", "Super! You did it!",
                                  "Wow, perfect!"]), "excited")])
            self._game_next(self._move_draw, 900)
        elif ok is None:
            self._move_draw(status="I can't see you. Did you do it? Tap \u201cI did it!\u201d")
            _say([("I can't see you right now. Did you do it? Tap I did it!", "gentle")])
        elif state["move_tries"] == 0:
            state["move_tries"] = 1
            self._move_draw(status="Let's try once more!")
            _say([("Hmm, I didn't see it. Let's try once more!", "gentle")])
            self._kg_after_speaking(self._move_count)
        else:
            self._react("oops")
            _say([("Good try! Next move!", "gentle")])
            self._game_next(self._move_draw, 900)

    # ----- English Lessons: warm-up, learn four words, practise, use them (game_bank.lesson_round) -----
    def _lesson_draw(self, status=None):
        state = self._game
        rnd = state["round"]
        steps = rnd["steps"]
        if state["index"] >= len(steps):
            self._game_finish(state["score"], state.get("out_of") or len(steps))
            return
        step = steps[state["index"]]
        fresh = state.get("lesson_for") != state["index"]
        if fresh:
            state.update(lesson_for=state["index"], lesson_go=0, lesson_best=0)
        names = {"warmup": "1  Let's talk", "learn": "2  New words", "tap": "3  Practise", "use": "4  Use it"}
        colour = self._game_page(f"{rnd['topic']}  \u00B7  {rnd['stage']}  \u00B7  {names[step['kind']]}")
        kind = step["kind"]
        if kind == "warmup":
            self._place_emoji("\U0001F4AC", 400, 170, 90)
            self._overlay_text(400, 270, rnd["warmup"], 16, bold=True, fill=INK, width=560, family=_FACE)
            self._overlay_text(400, 330, status or "", 12, bold=True, fill="#059669")
            if fresh:
                _say([(f"Today we will learn about {rnd['topic'].lower()}!", "excited"), (rnd["warmup"], "curious")])
                self._game_listen(self._lesson_warm_heard, seconds=7, phrase=8, end=1.4)
            self._kg_class_button(self.KG_ROW_3[2], "Next", lambda: self._game_next(self._lesson_draw, 100), primary=True)
            return
        if kind == "tap":
            self._overlay_text(400, 120, step["prompt"], 20, bold=True, fill=INK, family=_FACE)
            for i, option in enumerate(step["options"]):
                cx = 400 + (i - (len(step["options"]) - 1) / 2) * 190
                box = self._wbk_box(cx - 80, 160, cx + 80, 320, fill="#FFFFFF", outline=_shade_hex(colour, -.6), radius=22,
                                    command=lambda o=option: self._lesson_tap(o))
                self._wbk_tagged(self._place_emoji(option, cx, 240, 90), box)
            if fresh:
                _say([(step["prompt"], "curious")])
            return
        # learn / use: the picture, the word, the stars
        self._round_rect(60, 84, 372, 330, 22, fill="#FFFFFF", outline=_shade_hex(colour, -.6), width=3,
                         tags=self.OVERLAY_TAG)
        self._place_emoji(step["picture"], 216, 207, 140)
        if kind == "learn":
            self._overlay_text(580, 140, step["word"], 40, bold=True, fill=INK, family=_FACE)
        else:
            self._overlay_text(580, 130, step["ask"], 18, bold=True, fill=INK, width=360, family=_FACE)
            self._overlay_text(580, 190, f"Say: \u201c{step['model']}\u201d", 14, fill=INK_SOFT, width=360)
        self._overlay_text(580, 286, status or "\U0001F3A4 Say it when the microphone is on", 12, bold=True,
                           fill="#059669" if status else INK_SOFT, width=360)
        self._kg_class_button(self.KG_ROW_3[1], "Hear it",
                              lambda: _say([(step["word"] if kind == "learn" else step["model"], "curious")]))
        self._kg_class_button(self.KG_ROW_3[2], "Say it", self._lesson_listen, primary=True)
        if fresh:
            _say([(f"{step['word'].capitalize()}! Can you say {step['word']}?", "curious")] if kind == "learn"
                 else [(step["ask"], "curious")])
            self._lesson_listen()

    def _lesson_listen(self):
        state = self._game
        if state.get("lesson_listening"):
            return
        state["lesson_listening"] = True

        def heard(text):
            state["lesson_listening"] = False
            self._lesson_heard(text)
        self._game_listen(heard, seconds=6, phrase=6, end=1.2)

    def _lesson_warm_heard(self, heard):
        name = _profile().get("name", "")
        _say([(random.choice([f"Lovely, {name}!", "Oh, how nice!", "I like that too!"]) if heard else
               "That's okay! Let's learn some new words.", "warm")])
        self._game_next(self._lesson_draw, 300)

    def _lesson_tap(self, option):
        state = self._game
        step = state["round"]["steps"][state["index"]]
        if option == step["answer"]:
            state["score"] += step.get("points", 1) if not state.get("lesson_missed") else 0
            state["lesson_missed"] = False
            self._react("happy")
            self._wbk_cheer(400, 240, count=16, reach=140)
            _say([(random.choice(["Yes!", "That's right!", "Well done!"]), "excited")])
            self._game_next(self._lesson_draw, 500)
        else:
            state["lesson_missed"] = True
            self._react("oops")
            _say([("Try again!", "gentle")])

    def _lesson_heard(self, heard):
        state = self._game
        step = state["round"]["steps"][state["index"]]
        stars = game_bank.say_score(step["word"], heard)
        if heard:
            state["lesson_go"] += 1
        state["lesson_best"] = max(state["lesson_best"], stars)
        done = stars >= 2 or state["lesson_go"] >= 2
        self._lesson_draw(status=f"I heard: \u201c{heard[:40]}\u201d" if heard else "I couldn't hear you")
        if not heard:
            _say([("I couldn't hear you. Tap Say it and try!", "gentle")])
            return
        if stars >= 2:
            self._react("happy")
            self._wbk_cheer(580, 140, count=14, reach=120)
            _say([(random.choice(["Perfect!", "Great speaking!", "Yes! Well said!"]), "excited")])
        elif not done:
            self._react("nudge")
            _say([("Almost! Listen:", "gentle"), (step["word"] if step["kind"] == "learn" else step["model"], "gentle"),
                  ("Your turn!", "warm")])
            self._lesson_listen()
            return
        else:
            self._react("oops")
            _say([(f"Good try! It's: {step['word'] if step['kind'] == 'learn' else step['model']}.", "gentle")])
        if step["kind"] == "learn":
            uid = _profile().get("user_id")
            try:
                save_tricky(uid, games.word_result(tricky_book(uid), step["word"], 3 if stars >= 2 else 1,
                                                   date.today().isoformat(), step.get("picture", "")))
            except Exception as exc:
                print(f"[GAMES] Could not keep the word ({exc}).", flush=True)
        state["score"] += 1 if state["lesson_best"] >= 2 else 0
        self._game_next(self._lesson_draw, 700)

    # ----- Guess My Secret: ask yes/no, then guess -----
    def _guess_start(self):
        state = self._game
        state.update(asked=[], out_of=3 * len(state["round"]["puzzles"]))
        _say([("I'm thinking of something. Ask me questions, then guess!", "excited")])
        self._guess_draw()

    def _guess_draw(self, said=None):
        state = self._game
        puzzles = state["round"]["puzzles"]
        if state["index"] >= len(puzzles):
            self._game_finish(state["score"], state["out_of"])
            return
        pz = puzzles[state["index"]]
        secret = pz["cards"][pz["secret"]]
        self._game_page("Ask yes/no questions, then tap your guess",
                        progress=(state["index"], state["index"], len(puzzles)))
        # Questions down the left; asked ones show her answer.
        for i, q in enumerate(pz["questions"]):
            y0 = 86 + i * 50
            asked = q["trait"] in state["asked"]
            yes = bool(secret["traits"][q["trait"]])
            tag = self._wbk_box(30, y0, 330, y0 + 44, fill=("#DCFCE7" if yes else "#FEE2E2") if asked else "#FFFFFF",
                                outline="#7C3AED", radius=14, shadow=False,
                                command=lambda t=q["trait"]: self._guess_ask(t))
            self._wbk_tagged(self._overlay_text(44, y0 + 22, q["text"], 10, bold=True, fill=INK, anchor="w"), tag)
            if asked:
                self._wbk_tagged(self._overlay_text(318, y0 + 22, "YES" if yes else "NO", 10, bold=True,
                                                    fill="#16A34A" if yes else "#DC2626", anchor="e"), tag)
        # The cards: the ones her answers rule out are greyed.
        cols = 3 if len(pz["cards"]) <= 6 else 4
        w = (430 - 8 * (cols - 1)) // cols
        for i, card in enumerate(pz["cards"]):
            out = any(bool(card["traits"][t]) != bool(secret["traits"][t]) for t in state["asked"])
            col, row = i % cols, i // cols
            x0, y0 = 346 + col * (w + 8), 86 + row * 100
            tag = self._wbk_box(x0, y0, x0 + w, y0 + 92, fill="#F1F5F9" if out else "#FFFFFF",
                                outline="#CBD5E1" if out else "#7C3AED", radius=16,
                                command=lambda n=i: self._guess_pick(n))
            if len(card["picture"]) <= 2 and not card["picture"].isalpha():
                item = self._place_emoji(card["picture"], x0 + w / 2, y0 + 38, 44 if not out else 30)
            else:
                item = self._overlay_text(x0 + w / 2, y0 + 38, card["picture"], 22, bold=True,
                                          fill="#CBD5E1" if out else INK)
            self._wbk_tagged(item, tag)
            self._wbk_tagged(self._overlay_text(x0 + w / 2, y0 + 76, card["name"].title(), 9, bold=True,
                                                fill="#CBD5E1" if out else INK), tag)

    def _guess_ask(self, trait):
        state = self._game
        pz = state["round"]["puzzles"][state["index"]]
        if trait in state["asked"]:
            return
        state["asked"].append(trait)
        yes = bool(pz["cards"][pz["secret"]]["traits"][trait])
        answer = random.choice(["Yes!", "Yes, it does!", "Yep!"]) if yes else random.choice(["No.", "Nope!", "No, it doesn't."])
        _say([(answer, "excited")])
        self._guess_draw(answer)

    def _guess_pick(self, n):
        state = self._game
        pz = state["round"]["puzzles"][state["index"]]
        name = pz["cards"][pz["secret"]]["name"]
        if n != pz["secret"]:
            state["streak"] = 0
            state.setdefault("wrong_guesses", 0)
            state["wrong_guesses"] += 1
            _say([(f"Not the {pz['cards'][n]['name']}! Ask me another question.", "gentle")])
            return
        asked = len(state["asked"]) + 2 * state.get("wrong_guesses", 0)
        points = 3 if asked <= 2 else 2 if asked <= 4 else 1
        state["score"] += points
        _say([(f"Yes! It was the {name}! {'Brilliant detective work!' if points == 3 else 'Well done!'}", "excited")])
        self._wbk_cheer(560, 200, count=20, reach=160)
        state["index"] += 1
        state["asked"], state["wrong_guesses"] = [], 0
        live = state
        self.root.after(1600, lambda: self._game is live and (self.overlay or "").startswith("game_") and self._guess_draw())

    # ----- Story Quest: scenes, each with a question to go on -----
    def _story_start(self):
        state = self._game
        story = state["round"]["stories"][0]
        state["out_of"] = len(story["scenes"])
        for scene in story["scenes"]:           # drawn in order while the child reads the first
            if (scene.get("visual") or {}).get("query"):
                pictures.wanted("scene", scene["visual"]["query"], now=True)
        _say([(f"Story time! {story['title']}.", "excited")])
        self._story_draw()

    def _story_draw(self):
        state = self._game
        story = state["round"]["stories"][0]
        if state["index"] >= len(story["scenes"]):
            self._game_page(story["title"])
            self._round_rect(80, 100, 720, 300, 24, fill="#FFF7E6", outline="#EC4899", width=3, tags=self.OVERLAY_TAG)
            self._overlay_text(400, 200, story["ending"], 14, bold=True, fill=INK, width=600)
            _say([(story["ending"], "warm")])
            live = state
            self.root.after(4500, lambda: self._game is live and (self.overlay or "").startswith("game_")
                            and self._game_finish(state["score"], state["out_of"]))
            return
        scene = story["scenes"][state["index"]]
        if state.get("drawn") != state["index"]:
            state["drawn"], state["missed"], state["tries"], state["guided"] = state["index"], False, [], False
            state["show_words"], state["read_missed"] = False, []
            _say([(scene["text"], "warm"), (scene["prompt"], "curious")])
        colour = self._game_page(story["title"], progress=(state["index"], state["index"], len(story["scenes"])))
        token = state["token"] = random.random()
        # A picture-book page: the drawing on the left, the words beside it.
        self._visual_card(scene.get("visual") or {"kind": "emoji", "items": ["\U0001F4D6"]}, colour, token)
        if games.band(_profile().get("class")) == 0 and not state.get("show_words"):
            # Little ones cannot read it yet: the picture and her voice carry
            # the story; the words are a tap away for the grown-up beside them.
            tag = self._wbk_box(388, 92, 638, 156, fill="#FFFFFF", outline=colour, radius=18,
                                command=lambda: _say([(scene["text"], "warm")]))
            self._wbk_tagged(self._place_emoji("\U0001F50A", 420, 124, 30), tag)
            self._wbk_text(530, 124, "Hear it again", 13, tag)
            tag = self._wbk_box(650, 92, 772, 156, fill="#FFFFFF", outline=colour, radius=18,
                                command=lambda: (state.update(show_words=True), self._story_draw()))
            self._wbk_text(711, 124, "Aa  Words", 12, tag, fill=INK_SOFT)
        elif games.band(_profile().get("class")) in (1, 2):
            # Classes 1-4 read the page to her (Ello-style): she waits for the
            # whole page, then praises and practises at most two words.
            self._round_rect(388, 78, 716, 176, 16, fill="#FFF7E6", outline="#FDE68A", width=2, tags=self.OVERLAY_TAG)
            self._overlay_text(552, 127, scene["text"], 9, fill=INK, width=310, max_lines=5)
            reading = state.get("reading")
            tag = self._wbk_box(722, 78, 772, 176, fill="#FEE2E2" if reading else "#FFFBEB",
                                outline="#EF4444" if reading else "#F59E0B", radius=16,
                                command=lambda: self._story_read(scene, token))
            self._wbk_tagged(self._place_emoji("\U0001F3A4", 747, 116, 26), tag)
            self._wbk_text(747, 150, "Listening" if reading else "Read", 8, tag, fill="#B45309")
            if state.get("read_missed"):
                self._overlay_text(552, 168, "Practise: " + "  \u00B7  ".join(state["read_missed"]), 9, bold=True,
                                   fill="#B45309")
        else:
            self._round_rect(388, 78, 772, 176, 16, fill="#FFF7E6", outline="#FDE68A", width=2, tags=self.OVERLAY_TAG)
            self._overlay_text(580, 127, scene["text"], 9, fill=INK, width=360, max_lines=5)
        self._overlay_text(580, 199, scene["prompt"], 12, bold=True, fill=INK, width=376, family=_FACE)
        rows = _too_long(scene["options"])
        state["boxes"] = {}
        for option, box in zip(scene["options"], self._side_slots(len(scene["options"]), rows, (388, 224, 772, 360))):
            self._answer_box(box, option, colour, lambda o=option: self._story_tap(o, token),
                             scene.get("option_pictures"), rows)
            state["boxes"][option] = box
        self._arm_nudge({"prompt": f"{scene['text']} {scene['prompt']}", "options": scene["options"]}, token)

    def _story_read(self, scene, token):
        """The child reads the scene aloud; Liza listens to the end, then answers
        kindly (game_bank.reading_feedback). Same listen as the KG spelling page."""
        state = self._game
        if state.get("reading") or not self._game_live(token):
            return
        state["reading"] = True
        self._react("nudge", "I'm listening...")
        _say([("Go ahead, read it to me!", "warm")])
        names = " ".join(dict.fromkeys(re.findall(r"\b[A-Z][a-z]+\b", scene["text"])))
        index = state["index"]
        # The page is redrawn (new token) to show "Listening", so this follows
        # the scene, not the token.
        here = lambda: self._game is state and state["index"] == index and (self.overlay or "").startswith("game_")

        def start():
            if not here():
                state["reading"] = False
                return
            self._kg_begin_listen(8, seed=names, phrase_limit=45, end_silence=2.6)
            poll()

        def poll():
            heard = self._kg_take_listen_result()
            if heard is None:
                self.root.after(200, poll)
                return
            state["reading"] = False
            if not here():
                return
            print(f"[GAMES] Read aloud: {heard!r}", flush=True)
            out = game_bank.reading_feedback(scene["text"], heard, _profile().get("name", ""))
            state["read_missed"] = out["missed"]
            self._story_draw()
            self._react("happy" if out["score"] >= 0.55 else "oops")
            lines = [(out["line"], "warm")]
            if out["missed"] and out["score"] >= 0.55:
                lines += [(f"{w}.", "gentle") for w in out["missed"]]
            if heard and out["score"] < 0.55:
                lines.append((scene["text"], "warm"))
            _say(lines)
        self._story_draw()
        self._kg_after_speaking(start)

    def _story_tap(self, option, token):
        state = self._game
        if not self._game_live(token) or state["token"] != token:
            return
        scene = state["round"]["stories"][0]["scenes"][state["index"]]
        x0, y0, x1, y1 = state["boxes"][option]
        if option != scene["answer"]:
            state["missed"] = True
            self._wbk_oops((x0 + x1) / 2, (y0 + y1) / 2)
            tries = state.setdefault("tries", [])
            if option not in tries:
                tries.append(option)
            if len(tries) == 2 and not state.get("guided") and len(scene["options"]) > 2:
                self._react("oops")
                self._choice_guide({"prompt": f"{scene['text']} {scene['prompt']}", "options": scene["options"]}, token)
                return
            self._game_oops()
            return
        state["token"] = None
        self._game_point(scene, not state["missed"], got_there=True)
        self._round_rect(x0, y0, x1, y1, 18, fill="", outline="#22C55E", width=6, tags=self.OVERLAY_TAG)
        self._wbk_cheer((x0 + x1) / 2, (y0 + y1) / 2, count=14, reach=120)
        state["index"] += 1
        live = state
        self.root.after(900, lambda: self._game is live and (self.overlay or "").startswith("game_") and self._story_draw())

    # ----- Tug of War, Rocket Race, Boat Race: race Liza (duel_scene.py draws the scene) -----
    DUEL_INTRO = {"tug": "Tug of war! Answer before I do, and the rope comes your way!",
                  "rocket": "Rocket race to the Moon! Answer before I do and your rocket zooms ahead!",
                  "boat": "Boat race! Every right answer rows your boat forward. Ready, row!"}
    DUEL_WON = {"tug": "You won the tug of war!", "rocket": "You reached the Moon first!",
                "boat": "Your boat won the race!"}

    def _tug_start(self):
        state = self._game
        state["tug"] = {"you": 0, "liza": 0, "pos": 0}
        state["shown"] = dict(state["tug"])
        state["scene_t0"] = __import__("time").time()
        _load_duel_liza()
        theme = state["round"].get("theme", "tug")
        _say([(self.DUEL_INTRO.get(theme, self.DUEL_INTRO["tug"]), "excited")])
        self._tug_next()

    def _tug_over(self):
        rnd, tug = self._game["round"], self._game["tug"]
        win = rnd.get("win", 5)
        if rnd.get("theme", "tug") == "tug":
            return abs(tug["pos"]) >= win
        return max(tug["you"], tug["liza"]) >= win

    def _tug_next(self):
        import time
        state = self._game
        rnd, tug = state["round"], state["tug"]
        theme = rnd.get("theme", "tug")
        questions = rnd["questions"]
        import duel_scene
        if self._tug_over() or state["index"] >= len(questions):
            state["out_of"] = max(1, state["index"])
            _say([(self.DUEL_WON.get(theme, self.DUEL_WON["tug"]) if tug["you"] > tug["liza"] else
                   "I won this time! Rematch?" if tug["liza"] > tug["you"] else "It's a draw!", "excited")])
            self._game_finish(state["score"], state["out_of"])
            return
        q = questions[state["index"]]
        state["missed"], state["wrong_taps"] = False, set()
        token = state["token"] = random.random()
        colour = self._game_page("Answer before Liza does!")
        state["scene_item"] = None
        state["shown"] = dict(tug)
        self._tug_scene()
        # The scores: bottom corners under the rope; in a race they label the two lanes.
        chips = (((34, 200), (680, 200)) if theme == "tug" else
                 ((32, 78 + duel_scene.LANES[0] - 11), (32, 78 + duel_scene.LANES[1] - 11)))
        for (x, y), text, fill in zip(chips, (f"You  {tug['you']}", f"Liza  {tug['liza']}"), ("#2563EB", "#7C3AED")):
            self._round_rect(x, y, x + 86, y + 22, 11, fill="#FFFFFF", outline=fill, width=2, tags=self.OVERLAY_TAG)
            self._overlay_text(x + 43, y + 11, text, 11, bold=True, fill=fill)
        self._overlay_text(400, 250, q["prompt"], 18 if len(q["prompt"]) < 34 else 14 if len(q["prompt"]) < 60 else 12,
                           bold=True, fill=INK, width=700)
        options = q["options"]
        n = len(options)
        grid = n > 2 and max(len(str(o)) for o in options) > 12          # long answers: two by two
        cols = 2 if grid else n
        w = min(340 if grid else 170, (700 - 12 * (cols - 1)) // cols)
        h = 32 if grid else 60
        state["boxes"] = {}
        for i, option in enumerate(options):
            col, row = i % cols, i // cols
            in_row = min(cols, n - row * cols)           # a lone last answer sits in the middle
            x = 400 - (in_row * w + 12 * (in_row - 1)) / 2 + col * (w + 12)
            y = 272 + row * (h + 6)
            tag = self._wbk_box(x, y, x + w, y + h, fill="#FFFFFF", outline=colour, radius=16 if grid else 20,
                                command=lambda o=option: self._tug_tap(o, token))
            if _is_picture(option):
                self._wbk_tagged(self._place_emoji(option, x + w / 2, y + h / 2, 40), tag)
            else:
                size = 12 if grid else 20 if len(option) <= 4 else 14 if len(option) < 12 else 11
                self._wbk_text(x + w / 2, y + h / 2, option, size, tag)
            state["boxes"][option] = (x, y, x + w, y + h)
        # Liza's thinking bar: when it fills, she answers and moves.
        self._round_rect(230, 348, 570, 364, 8, fill="#EDE9FE", outline="", tags=self.OVERLAY_TAG)
        state["tug_bar"] = self._round_rect(230, 348, 246, 364, 8, fill="#7C3AED", outline="",
                                            tags=self.OVERLAY_TAG)
        self._overlay_text(400, 374, "Liza is thinking...", 9, bold=True, fill="#7C3AED")
        _say([(q["prompt"].replace("= ?", "is what?").replace("−", "minus").replace("×", "times")
               .replace("÷", "divided by"), "curious")])
        state["tug_from"], state["tug_due"] = time.time(), time.time() + rnd["liza_s"]
        self.root.after(100, lambda: self._tug_tick(token))

    def _tug_scene(self, pull=None):
        """One frame of the scene, swapped into the same canvas item."""
        import time
        from PIL import ImageTk
        import duel_scene
        state = self._game
        if "scene_face" not in state:
            state["scene_face"] = profile_face(_profile(), 96)
        t = time.time() - state.get("scene_t0", 0)
        frames = _DUEL_LIZA.get("idle")
        liza = frames[int(t / 0.18) % len(frames)] if frames else None      # every third frame, 60 ms each
        shown = dict(state["shown"], win=state["round"].get("win", 5), pull=pull)
        image = duel_scene.frame(state["round"].get("theme", "tug"), shown, t, state["scene_face"], liza)
        photo = state["scene_photo"] = ImageTk.PhotoImage(image)
        if state.get("scene_item"):
            self.canvas.itemconfig(state["scene_item"], image=photo)
        else:
            state["scene_item"] = self.canvas.create_image(24, 78, image=photo, anchor="nw", tags=self.OVERLAY_TAG)

    def _tug_tick(self, token):
        import time
        state = self._game
        if not self._game_live(token) or state.get("token") != token:
            return
        share = min(1.0, (time.time() - state["tug_from"]) / (state["tug_due"] - state["tug_from"]))
        self.canvas.coords(state["tug_bar"], *self._round_rect_points(230, 348, 230 + max(16, 340 * share), 364, 8))
        self._tug_scene()
        if share >= 1:
            self._tug_resolve(None, token)
            return
        self.root.after(100, lambda: self._tug_tick(token))

    def _tug_tap(self, option, token):
        state = self._game
        if not self._game_live(token) or state.get("token") != token or option in state["wrong_taps"]:
            return
        q = state["round"]["questions"][state["index"]]
        if option != q["answer"]:
            state["missed"] = True
            state["wrong_taps"].add(option)
            x0, y0, x1, y1 = state["boxes"][option]
            self._round_rect(x0, y0, x1, y1, 16, fill="#F1F5F9", outline="#CBD5E1", width=3, tags=self.OVERLAY_TAG)
            if not _is_picture(option):
                self._overlay_text((x0 + x1) / 2, (y0 + y1) / 2, option, 12, bold=True, fill="#94A3B8")
            self._game_oops()
            return
        self._tug_resolve(option, token)

    def _tug_resolve(self, option, token):
        """The child answered right (option), or Liza got there first (None):
        the rope (or their rocket, or boat) moves, over about a second."""
        state = self._game
        state["token"] = None
        q = state["round"]["questions"][state["index"]]
        tug = state["tug"]
        before = dict(tug)
        x0, y0, x1, y1 = state["boxes"][q["answer"]]
        self._round_rect(x0, y0, x1, y1, 16, fill="", outline="#22C55E", width=6, tags=self.OVERLAY_TAG)
        if option is not None:
            if state["missed"]:     # right in the end, after a wrong tap: still one to fix
                state["missed_items"].append(q)
            self._game_point(q, True)
            tug["you"] += 1
            tug["pos"] += 1
            self._wbk_cheer((x0 + x1) / 2, (y0 + y1) / 2, count=12, reach=90)
        else:
            self._game_point(q, False)
            tug["liza"] += 1
            tug["pos"] -= 1
            _say([(f"Got it! It's {q['answer']}.", "excited")])
        state["index"] += 1
        who = "you" if option is not None else "liza"
        live = state

        def move(i=1):
            if self._game is not live or not (self.overlay or "").startswith("game_"):
                return
            p = i / 10
            ease = 1 - (1 - p) ** 3
            state["shown"] = {k: before[k] + (tug[k] - before[k]) * ease for k in tug}
            self._tug_scene(pull=(who, p))
            if i < 10:
                self.root.after(70, lambda: move(i + 1))
            else:
                self.root.after(500 if option is not None else 1100,
                                lambda: self._game is live and (self.overlay or "").startswith("game_")
                                and self._tug_next())
        move()

    # ----- Word Rescue: a clue, a word, and balloons for lives -----
    def _rescue_draw(self):
        state = self._game
        rnd = state["round"]
        words = rnd["words"]
        if state["index"] >= len(words):
            self._game_finish(state["score"], state.get("out_of") or len(words))
            return
        item = words[state["index"]]
        word = item["word"]
        fresh = state.get("drawn") != state["index"]
        if fresh:
            shown = set([word[0], word[-1]][:rnd.get("reveal", 0)])     # a start on the easy levels
            state.update(drawn=state["index"], guessed=shown, wrong=set(), done=None)
        colour = self._game_page("Guess the word, letter by letter",
                                 progress=(state["index"], state["index"], len(words)))
        if fresh:
            self._twist_banner(item)
        tag = self.OVERLAY_TAG
        # The clue, always on show, with its subject.
        cat = item.get("category", "Word")
        width = self._font(9, True).measure(cat.upper()) + 24
        self._round_rect(400 - width / 2, 84, 400 + width / 2, 104, 10, fill=colour, outline="", tags=tag)
        self._overlay_text(400, 94, cat.upper(), 9, bold=True, fill="#FFFFFF")
        self._overlay_text(400, 126, item["clue"], 13, bold=True, fill=INK, width=720, max_lines=2)
        self._rescue_scene(rnd["lives"], len(state["wrong"]), state["done"])
        # The word.
        n = len(word)
        size = min(40, 470 // n)
        x = 520 - n * size / 2
        for ch in word:
            show = ch in state["guessed"] or state["done"] == "landed"
            self._round_rect(x + 2, 152, x + size - 2, 152 + size, 8, tags=tag,
                             fill="#DCFCE7" if show and ch in state["guessed"] else "#FEF3C7" if show else "#FFFFFF",
                             outline="#94A3B8", width=2)
            if show:
                self.canvas.create_text(x + size / 2, 152 + size / 2, text=ch, font=self._font(15, True),
                                        fill=INK, tags=tag)
            x += size
        # The keyboard: used letters coloured, so the child sees what is left.
        for r, row in enumerate(("QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")):
            kw = 44
            x = 520 - len(row) * (kw + 5) / 2
            for letter in row:
                good, bad = letter in state["guessed"], letter in state["wrong"]
                key = self._wbk_box(x, 210 + r * 52, x + kw, 254 + r * 52, radius=10, shadow=False,
                                    fill="#DCFCE7" if good else "#F1F5F9" if bad else "#FEF3C7",
                                    outline="#22C55E" if good else "#CBD5E1" if bad else "#F59E0B",
                                    command=lambda c=letter: self._rescue_key(c))
                self._wbk_text(x + kw / 2, 232 + r * 52, letter, 14, key, fill="#94A3B8" if bad else INK)
                x += kw + 5
        if fresh:
            _say([(item["clue"], "curious")])

    def _rescue_scene(self, lives, lost, done):
        """Balloons holding a basket with a kitten. A wrong letter pops one
        and the basket sinks a little; saved, it rises; out of balloons, it
        lands softly on the grass."""
        tag = self.OVERLAY_TAG
        self._round_rect(40, 352, 240, 380, 12, fill="#86EFAC", outline="", tags=tag)
        left = 0 if done == "landed" else lives - lost
        drop = -24 if done == "saved" else 96 if done == "landed" else 70 * lost / lives
        cx, by = 140, 262 + drop
        for i in range(left):
            spread = (i - (left - 1) / 2) * min(26, 150 / max(1, left))
            bx, b_y = cx + spread, by - 86 - (12 if i % 2 else 0)
            self.canvas.create_line(bx, b_y + 14, cx, by - 22, fill="#94A3B8", width=1, tags=tag)
            self._place_emoji("\U0001F388", bx, b_y, 30)
        self._place_emoji("\U0001F431", cx, by - 18, 30)
        self._place_emoji("\U0001F9FA", cx, by + 8, 52)
        if done:
            self._overlay_text(cx, 196 if done == "saved" else 220, "Saved!" if done == "saved" else "Soft landing!",
                               13, bold=True, fill="#059669" if done == "saved" else "#B45309")
        else:
            self._overlay_text(cx, 366, f"{left} balloon{'s' if left != 1 else ''} left", 9, bold=True, fill="#166534")

    def _rescue_key(self, letter):
        state = self._game
        words = state["round"]["words"]
        if state.get("done") or state["index"] >= len(words) or letter in state["guessed"] | state["wrong"]:
            return
        item = words[state["index"]]
        word = item["word"]
        if letter in word:
            state["guessed"].add(letter)
            if set(word) <= state["guessed"]:
                state["done"] = "saved"
                self._game_point(item, True)
                _say([("You saved it!", "excited")])
        else:
            state["wrong"].add(letter)
            if len(state["wrong"]) >= state["round"]["lives"]:
                state["done"] = "landed"
                self._game_point(item, False)
                _say([(f"Soft landing! The word was {word}.", "gentle")])
        self._rescue_draw()
        if state["done"]:
            if state["done"] == "saved":
                self._wbk_cheer(140, 200, count=16, reach=110)
            state["index"] += 1
            live = state
            self.root.after(1400 if state["done"] == "saved" else 2600,
                            lambda: self._game is live and (self.overlay or "").startswith("game_")
                            and self._rescue_draw())

    # ----- Snakes & Ladders against Liza: answer right to roll -----
    BOARD_X, BOARD_Y, CELL = 34, 90, 54

    def _board_xy(self, n):
        """Centre of square n (1 bottom left, 30 top left, rows snake back and forth)."""
        n = max(1, n)
        row, col = (n - 1) // 6, (n - 1) % 6
        if row % 2:
            col = 5 - col
        return (self.BOARD_X + col * self.CELL + self.CELL / 2, self.BOARD_Y + (4 - row) * self.CELL + self.CELL / 2)

    def _board_start(self):
        state = self._game
        state["board"] = {"you": 0, "liza": 0, "msg": "Answer right to roll the dice!", "dice": None, "asked": 0}
        _say_soon(self, [("Snakes and ladders! Answer right to roll the dice. First to thirty wins!", "excited")])
        self._board_ask()

    def _board_draw(self, ask=None):
        state = self._game
        bd, rnd = state["board"], state["round"]
        colour = self._game_page("Answer to roll -- first to 30 wins!")
        tag = self.OVERLAY_TAG
        for n in range(1, rnd["size"] + 1):
            cx, cy = self._board_xy(n)
            h = self.CELL / 2
            fill = "#FEF3C7" if n % 2 else "#E0F2FE"
            if n == rnd["size"]:
                fill = "#FDE68A"
            self.canvas.create_rectangle(cx - h, cy - h, cx + h, cy + h, fill=fill, outline="#CBD5E1", tags=tag)
            self.canvas.create_text(cx - h + 9, cy - h + 9, text=str(n), font=self._font(7, True), fill=INK_SOFT, tags=tag)
        for a, b in rnd["ladders"]:
            (x1, y1), (x2, y2) = self._board_xy(a), self._board_xy(b)
            dx, dy = x2 - x1, y2 - y1
            length = max(1.0, (dx * dx + dy * dy) ** 0.5)
            ox, oy = -dy / length * 7, dx / length * 7
            for sx in (1, -1):
                self.canvas.create_line(x1 + sx * ox, y1 + sx * oy, x2 + sx * ox, y2 + sx * oy, fill="#B45309", width=3, tags=tag)
            for k in range(1, int(length // 14)):
                f = k * 14 / length
                self.canvas.create_line(x1 + dx * f + ox, y1 + dy * f + oy, x1 + dx * f - ox, y1 + dy * f - oy,
                                        fill="#B45309", width=2, tags=tag)
        for a, b in rnd["snakes"]:
            (x1, y1), (x2, y2) = self._board_xy(a), self._board_xy(b)
            pts = []
            for k in range(9):
                f = k / 8
                wave = 10 * (1 if k % 2 else -1) * (1 if 0 < k < 8 else 0)
                dx, dy = x2 - x1, y2 - y1
                length = max(1.0, (dx * dx + dy * dy) ** 0.5)
                pts += [x1 + dx * f - dy / length * wave, y1 + dy * f + dx / length * wave]
            self.canvas.create_line(*pts, fill="#16A34A", width=7, smooth=True, capstyle="round", tags=tag)
            self.canvas.create_oval(x1 - 8, y1 - 8, x1 + 8, y1 + 8, fill="#15803D", outline="", tags=tag)
            for ex in (-3, 3):
                self.canvas.create_oval(x1 + ex - 2, y1 - 4, x1 + ex + 1, y1 - 1, fill="#FFFFFF", outline="", tags=tag)
        # The two players.
        for who, off in (("you", -11), ("liza", 11)):
            cx, cy = self._board_xy(bd[who])
            if who == "you":
                face = profile_face(_profile(), 28)
                if face is not None:
                    self._place_overlay_asset(face, cx + off - 14, cy - 6)
                else:
                    self.canvas.create_oval(cx + off - 11, cy - 3, cx + off + 11, cy + 19, fill="#2563EB", outline="", tags=tag)
            else:
                self._place_emoji("\U0001F430", cx + off, cy + 8, 28)
        # The side panel: where each of you is, the dice, and the question.
        self._overlay_text(575, 94, f"You: {bd['you']}      Liza: {bd['liza']}", 12, bold=True, fill=INK)
        self._overlay_text(575, 116, bd["msg"], 10, bold=True, fill="#7C3AED", width=380, max_lines=2)
        if bd["dice"]:
            self._round_rect(545, 300, 605, 360, 12, fill="#FFFFFF", outline=INK, width=3, tags=tag)
            pips = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
                    5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], 6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}
            for px, py in pips[bd["dice"]]:
                self.canvas.create_oval(575 + px * 15 - 5, 330 + py * 15 - 5, 575 + px * 15 + 5, 330 + py * 15 + 5,
                                        fill=INK, outline="", tags=tag)
        if ask is not None:
            q = ask
            token = state["token"]
            picture = q.get("picture")
            self._overlay_text(575, 150, q["prompt"], 12 if len(q["prompt"]) < 60 else 10, bold=True, fill=INK,
                               width=380, max_lines=3)
            if picture:
                self._choice_picture(picture, 196, cx=575, room=360)
            n = len(q["options"])
            top = 222 if picture else 190
            h = 44 if n > 2 else 56
            state["boxes"] = {}
            for i, option in enumerate(q["options"]):
                col, row = i % 2, i // 2
                x0, y0 = 386 + col * 194, top + row * (h + 8)
                box = self._wbk_box(x0, y0, x0 + 184, y0 + h, fill="#FFFFFF", outline=colour, radius=14,
                                    command=lambda o=option: self._board_tap(o, token))
                if _is_picture(option):
                    self._wbk_tagged(self._place_emoji(option, x0 + 92, y0 + h / 2, h - 12), box)
                else:
                    self._wbk_text(x0 + 92, y0 + h / 2, option, 12 if len(option) < 16 else 9, box)
                state["boxes"][option] = (x0, y0, x0 + 184, y0 + h)

    def _board_ask(self):
        state = self._game
        bd, questions = state["board"], state["round"]["questions"]
        if bd["you"] >= state["round"]["size"] or bd["liza"] >= state["round"]["size"] or bd["asked"] >= len(questions):
            self._board_end()
            return
        q = questions[bd["asked"]]
        state["missed"] = False
        state["token"] = random.random()
        bd["dice"], bd["msg"] = None, "Your turn: answer right to roll!"
        self._board_draw(ask=q)
        _say([(q["prompt"].replace("___", "blank"), "curious")])

    def _board_tap(self, option, token):
        state = self._game
        if not self._game_live(token) or state.get("token") != token:
            return
        state["token"] = None
        bd = state["board"]
        q = state["round"]["questions"][bd["asked"]]
        bd["asked"] += 1
        x0, y0, x1, y1 = state["boxes"][q["answer"]]
        self._round_rect(x0, y0, x1, y1, 14, fill="", outline="#22C55E", width=5, tags=self.OVERLAY_TAG)
        live = state
        if option == q["answer"]:
            self._game_point(q, True)
            self.root.after(700, lambda: self._game is live and self._board_roll("you"))
        else:
            self._game_point(q, False)
            bx0, by0, bx1, by1 = state["boxes"][option]
            self._round_rect(bx0, by0, bx1, by1, 14, fill="", outline="#EF4444", width=5, tags=self.OVERLAY_TAG)
            self._overlay_text(575, 380, f"It's {q['answer']}. No roll this time!", 10, bold=True, fill="#B45309",
                               width=380, max_lines=1)
            self.root.after(1800, lambda: self._game is live and self._board_liza())

    def _board_liza(self):
        state = self._game
        bd = state["board"]
        bd["msg"], bd["dice"] = "Liza is answering her question...", None
        self._board_draw()
        live = state

        def answer():
            if self._game is not live or not (self.overlay or "").startswith("game_"):
                return
            if random.random() < state["round"]["liza_right"]:
                bd["msg"] = "Liza got hers right -- she rolls!"
                _say([(random.choice(["I got it! My turn to roll.", "Yes! Rolling now.", "Got it right!"]), "excited")])
                self._board_draw()
                self.root.after(700, lambda: self._game is live and self._board_roll("liza"))
            else:
                bd["msg"] = "Liza got hers wrong -- no roll for her!"
                _say([(random.choice(["Oops, I got mine wrong!", "Oh no, wrong answer for me!", "Hmm, I missed that one!"]),
                       "gentle")])
                self._board_draw()
                self.root.after(1300, lambda: self._game is live and self._board_ask())
        self.root.after(1300, answer)

    def _board_roll(self, who):
        """Shake the dice, walk the counter square by square, then the ladder or snake."""
        state = self._game
        bd, rnd = state["board"], state["round"]
        value = random.randint(1, 6)
        live = state

        def shake(i=0):
            if self._game is not live or not (self.overlay or "").startswith("game_"):
                return
            bd["dice"] = random.randint(1, 6) if i < 7 else value
            bd["msg"] = f"{'You' if who == 'you' else 'Liza'} rolled..." if i < 7 else \
                f"{'You' if who == 'you' else 'Liza'} rolled a {value}!"
            self._board_draw()
            if i < 7:
                self.root.after(80, lambda: shake(i + 1))
            else:
                self.root.after(400, lambda: walk(value))

        def walk(left):
            if self._game is not live or not (self.overlay or "").startswith("game_"):
                return
            if left and bd[who] < rnd["size"]:
                bd[who] += 1
                self._board_draw()
                self.root.after(220, lambda: walk(left - 1))
                return
            jump = dict(map(tuple, rnd["ladders"])).get(bd[who])
            bite = dict(map(tuple, rnd["snakes"])).get(bd[who])
            if jump or bite:
                bd[who] = jump or bite
                mine = who == "you"
                bd["msg"] = (("A ladder! Up you go!" if mine else "Liza found a ladder!") if jump else
                             ("Oh no, a snake! Down you slide." if mine else "A snake got Liza!"))
                _say([(bd["msg"], "excited" if (jump and mine) or (bite and not mine) else "gentle")])
                self.root.after(500, lambda: self._game is live and (self._board_draw(), self.root.after(900, after)))
                return
            after()

        def after():
            if self._game is not live or not (self.overlay or "").startswith("game_"):
                return
            if bd[who] >= rnd["size"]:
                self._board_end()
            elif who == "you":
                self._board_liza()
            else:
                self._board_ask()
        shake()

    def _board_end(self):
        state = self._game
        bd = state["board"]
        state["out_of"] = max(1, bd["asked"])
        you_won = bd["you"] >= bd["liza"] if max(bd["you"], bd["liza"]) < state["round"]["size"] else bd["you"] >= state["round"]["size"]
        state["result_text"] = f"{'You won the race!' if you_won else 'Liza won this time!'}  ({bd['you']} – {bd['liza']})"
        _say_soon(self, [("You reached the top first! You win!" if you_won else "I reached the top first! Rematch?", "excited")])
        self._game_finish(state["score"], state["out_of"])

    # ----- Liza Says: watch the pads, then tap them back in order -----
    PAD_BOXES = [(214, 92, 394, 226), (406, 92, 586, 226), (214, 236, 394, 370), (406, 236, 586, 370)]

    def _simon_start(self):
        state = self._game
        state.update(simon_len=state["round"]["start"], simon_round=0, out_of=state["round"]["rounds"])
        _say_soon(self, [("Watch the colours light up, then tap them in the same order!", "excited")])
        self.root.after(1500, self._simon_next)

    def _simon_draw(self, lit=None, note=""):
        import game_bank as gb
        state = self._game
        self._game_page("Watch, remember, repeat!", progress=(state["simon_round"], state["simon_round"],
                                                              state["round"]["rounds"]))
        state["pad_items"] = []
        for i, ((name, colour, picture), box) in enumerate(zip(gb.SIMON_PADS, self.PAD_BOXES)):
            on = i == lit
            x0, y0, x1, y1 = box
            item = self._wbk_box(x0, y0, x1, y1, radius=24, shadow=False, width=4 if on else 3,
                                 fill=colour if on else _mix_white(colour, 0.6), outline="#FFFFFF" if on else colour,
                                 command=lambda k=i: self._simon_tap(k))
            self._wbk_tagged(self._place_emoji(picture, (x0 + x1) / 2, (y0 + y1) / 2 - 8, 56 if on else 44), item)
            self._wbk_text((x0 + x1) / 2, y1 - 18, name, 12, item, fill="#FFFFFF" if on else colour)
        self._overlay_text(110, 150, f"Round {state['simon_round'] + 1}\nof {state['round']['rounds']}", 13, bold=True,
                           fill=INK)
        self._overlay_text(110, 214, f"{state['simon_len']} colours", 11, bold=True, fill="#7C3AED")
        self._overlay_text(690, 200, note or ("Your turn!" if state.get("simon_phase") == "repeat" else "Watch..."),
                           14, bold=True, fill="#059669" if state.get("simon_phase") == "repeat" else "#B45309", width=180)

    def _simon_next(self):
        state = self._game
        if state["simon_round"] >= state["round"]["rounds"]:
            self._game_finish(state["score"], state["round"]["rounds"])
            return
        state.update(simon_phase="watch", simon_typed=[], token=random.random())
        seq = state["round"]["seq"][:state["simon_len"]]
        flash, token, live = state["round"]["flash_ms"], state["token"], state

        def show(i):
            if self._game is not live or state.get("token") != token or not (self.overlay or "").startswith("game_"):
                return
            if i >= len(seq):
                state["simon_phase"] = "repeat"
                self._simon_draw()
                _say([("Your turn!", "excited")])
                return
            self._simon_draw(lit=seq[i])
            self.root.after(flash, lambda: (self._simon_draw(), self.root.after(max(150, flash // 3), lambda: show(i + 1))))
        self._simon_draw()
        _say([("Watch!", "curious")])
        self.root.after(900, lambda: show(0))

    def _simon_tap(self, k):
        state = self._game
        if state.get("simon_phase") != "repeat":
            return
        import game_bank as gb
        seq = state["round"]["seq"][:state["simon_len"]]
        typed = state["simon_typed"]
        typed.append(k)
        live = state
        if typed[-1] != seq[len(typed) - 1]:
            state["simon_phase"] = "done"
            self._game_point({}, False)
            right = ", ".join(gb.SIMON_PADS[i][0] for i in seq)
            self._simon_draw(note=f"Oops! It was {right}")
            _say([(f"Oops! It was {right}.", "gentle")])
        elif len(typed) == len(seq):
            state["simon_phase"] = "done"
            self._game_point({"points": 1}, True)
            state["simon_len"] += 1
            self._simon_draw(note="Perfect!")
            self._wbk_cheer(400, 230, count=18, reach=160)
        else:
            self._simon_draw(lit=k)
            self.root.after(180, lambda: self._game is live and state.get("simon_phase") == "repeat" and self._simon_draw())
            return
        state["simon_round"] += 1
        self.root.after(2200 if typed[-1] != seq[len(typed) - 1] else 1400,
                        lambda: self._game is live and (self.overlay or "").startswith("game_") and self._simon_next())

    # ----- Hot or Cold: guess her secret number -----
    def _hc_start(self):
        state = self._game
        rnd = state["round"]
        state.update(hc_index=0, out_of=3 * len(rnd["secrets"]))
        self._hc_new()

    def _hc_new(self):
        state = self._game
        rnd = state["round"]
        if state["hc_index"] >= len(rnd["secrets"]):
            self._game_finish(state["score"], state["out_of"])
            return
        state.update(hc_lo=rnd["low"], hc_hi=rnd["high"], hc_guesses=[], hc_typed="", hc_note="", hc_done=False)
        self._hc_draw()
        _say([(f"I'm thinking of a number from {rnd['low']} to {rnd['high']}. Can you guess it?", "excited")])

    def _hc_draw(self):
        import game_bank as gb
        state = self._game
        rnd = state["round"]
        tag = self.OVERLAY_TAG
        self._game_page(f"Number {state['hc_index'] + 1} of {len(rnd['secrets'])}  ·  "
                        f"{len(state['hc_guesses'])} of {rnd['most']} guesses")
        self._overlay_text(400, 96, f"I'm thinking of a number from {rnd['low']} to {rnd['high']}", 14, bold=True, fill=INK)
        # The number line: what is still possible, and every guess so far.
        span = rnd["high"] - rnd["low"]
        X = lambda v: 70 + 660 * (v - rnd["low"]) / max(1, span)
        self.canvas.create_line(70, 140, 730, 140, fill="#CBD5E1", width=10, capstyle="round", tags=tag)
        if state["hc_lo"] <= state["hc_hi"]:
            self.canvas.create_line(X(state["hc_lo"]), 140, X(state["hc_hi"]) + 0.1, 140, fill="#86EFAC", width=10,
                                    capstyle="round", tags=tag)
        for v in (rnd["low"], rnd["high"]):
            self._overlay_text(X(v), 160, str(v), 9, bold=True, fill=INK_SOFT)
        heat = {"Very hot": "#DC2626", "Warm": "#F97316", "Cool": "#38BDF8", "Cold": "#2563EB"}
        for g in state["hc_guesses"]:
            _d, warmth = gb.hotness(g, state["round"]["secrets"][state["hc_index"]], rnd["high"])
            colour = "#22C55E" if g == state["round"]["secrets"][state["hc_index"]] else heat[warmth]
            self.canvas.create_oval(X(g) - 7, 133, X(g) + 7, 147, fill=colour, outline="#FFFFFF", width=2, tags=tag)
            self._overlay_text(X(g), 122, str(g), 8, bold=True, fill=colour)
        self._overlay_text(400, 186, state["hc_note"], 16, bold=True, fill="#B45309")
        if rnd["high"] <= 20:
            # Few enough to tap: every number, the impossible ones faded.
            n = rnd["high"] - rnd["low"] + 1
            per = 10 if n > 10 else n
            for i, v in enumerate(range(rnd["low"], rnd["high"] + 1)):
                col, row = i % per, i // per
                x0, y0 = 400 - per * 66 / 2 + col * 66, 214 + row * 70
                ok = state["hc_lo"] <= v <= state["hc_hi"] and not state["hc_done"]
                tile = self._wbk_box(x0, y0, x0 + 58, y0 + 60, radius=14, shadow=False,
                                     fill="#FEF3C7" if ok else "#F1F5F9", outline="#F59E0B" if ok else "#CBD5E1",
                                     command=(lambda g=v: self._hc_guess(g)) if ok else None)
                self._wbk_text(x0 + 29, y0 + 30, str(v), 16, tile, fill=INK if ok else "#94A3B8")
        else:
            self._round_rect(310, 206, 490, 252, 16, fill="#FFFFFF", outline="#F59E0B", width=3, tags=tag)
            self._overlay_text(400, 229, state["hc_typed"] or "?", 20, bold=True,
                               fill=INK if state["hc_typed"] else "#CBD5E1")
            for r, row in enumerate(("12345", "67890")):
                for i, d in enumerate(row):
                    x0, y0 = 235 + i * 66, 264 + r * 62
                    key = self._wbk_box(x0, y0, x0 + 58, y0 + 54, radius=12, shadow=False, fill="#FEF3C7",
                                        outline="#F59E0B", command=lambda c=d: self._hc_key(c))
                    self._wbk_text(x0 + 29, y0 + 27, d, 16, key)
            back = self._wbk_box(575, 264, 655, 318, radius=12, shadow=False, fill="#F1F5F9", outline="#94A3B8",
                                 command=lambda: self._hc_key("<"))
            self._wbk_text(615, 291, "⌫", 16, back)
            go = self._wbk_box(575, 326, 655, 380, radius=12, shadow=False, fill="#22C55E", outline="#15803D",
                               command=lambda: self._hc_key("go"))
            self._wbk_text(615, 353, "Guess", 12, go, fill="#FFFFFF")

    def _hc_key(self, key):
        state = self._game
        if state.get("hc_done"):
            return
        if key == "<":
            state["hc_typed"] = state["hc_typed"][:-1]
        elif key == "go":
            if state["hc_typed"]:
                self._hc_guess(int(state["hc_typed"]))
                return
        elif len(state["hc_typed"]) < len(str(state["round"]["high"])):
            state["hc_typed"] = (state["hc_typed"] + key).lstrip("0")
        self._hc_draw()

    def _hc_guess(self, g):
        import game_bank as gb
        state = self._game
        rnd = state["round"]
        if state.get("hc_done") or not rnd["low"] <= g <= rnd["high"]:
            state["hc_typed"] = ""
            state["hc_note"] = f"Pick a number from {rnd['low']} to {rnd['high']}!"
            self._hc_draw()
            return
        secret = rnd["secrets"][state["hc_index"]]
        state["hc_guesses"].append(g)
        state["hc_typed"] = ""
        tries = len(state["hc_guesses"])
        live = state
        if g == secret:
            points = 3 if tries <= rnd["best"] else 2 if tries <= rnd["best"] + 2 else 1
            state["hc_done"] = True
            state["hc_note"] = f"Yes! It was {secret}! ({tries} guess{'es' if tries > 1 else ''})"
            self._game_point({"points": points}, True)
            self._hc_draw()
            self._wbk_cheer(400, 186, count=18, reach=150)
            _say([(f"Yes! It was {secret}! You found it in {tries} guess{'es' if tries > 1 else ''}.", "excited")])
        else:
            direction, warmth = gb.hotness(g, secret, rnd["high"])
            if g < secret:
                state["hc_lo"] = max(state["hc_lo"], g + 1)
            else:
                state["hc_hi"] = min(state["hc_hi"], g - 1)
            if tries >= rnd["most"]:
                state["hc_done"] = True
                state["hc_note"] = f"It was {secret}! Next one..."
                self._game_point({"points": 1}, False)
                self._hc_draw()
                _say([(f"Out of guesses! It was {secret}.", "gentle")])
            else:
                state["hc_note"] = f"{direction}!  {warmth} {'\U0001F525' if warmth in ('Very hot', 'Warm') else '❄️'}"
                self._hc_draw()
                _say([(f"{direction}! {warmth}.", "excited")])
                return
        state["hc_index"] += 1
        self.root.after(2400, lambda: self._game is live and (self.overlay or "").startswith("game_") and self._hc_new())

    # ----- Make a Game: any topic the child names (or says out loud) -----
    def show_make(self):
        profile = _profile()
        b = max(1, games.band(profile.get("class")))
        self._make = {"chips": random.sample(game_bank.MAKE_TOPICS[b], 6), "typed": ""}
        self._make_draw()
        _say([("What should our game be about? Tap one, type one, or just tell me!", "excited")])

    def _make_draw(self):
        import ui_shell
        mk = self._make
        self._shell("make", "play", "Make a game")
        colour = "#F97316"
        face = ui_shell.FACE
        self._clay(14, 74, 786, 404, ui_shell._mix(colour, 0.9), ui_shell._mix(colour, 0.6), radius=28, lift=0)
        back = self._clay(26, 84, 126, 120, "#FFFFFF", colour, radius=18, lift=3,
                          command=lambda: self.show_play(getattr(self, "_play_category", None) or "liza"))
        self._wbk_tagged(self._overlay_text(76, 102, "‹ Games", 11, bold=True, family=face,
                                            fill=ui_shell._ink(colour)), back)
        self._overlay_text(420, 96, "What should our game be about?", 17, bold=True, family=face,
                           fill=ui_shell._ink(colour))
        self._overlay_text(420, 119, "Tap a topic, type your own, or say “Liza, make a game about volcanoes”",
                           9, fill=INK_SOFT)
        x = 34
        for topic in mk["chips"]:
            w = self._font(11, True, face).measure(topic) + 30
            if x + w > 770:
                break
            chip = self._clay(x, 134, x + w, 170, "#FFFFFF", colour, radius=18, lift=4,
                              command=lambda t=topic: self.make_game(t))
            self._wbk_tagged(self._overlay_text(x + w / 2, 152, topic, 11, bold=True, family=face,
                                                fill=ui_shell._ink(colour)), chip)
            x += w + 10
        # What they are typing, and Go.
        self._round_rect(110, 182, 556, 222, 18, fill="#FFFFFF", outline=colour, width=3, tags=self.OVERLAY_TAG)
        self._overlay_text(128, 202, (mk["typed"] or "Type a topic...") + ("|" if mk["typed"] else ""), 14,
                           bold=bool(mk["typed"]), anchor="w", fill=INK if mk["typed"] else "#94A3B8")
        ready = len(mk["typed"].strip()) >= 2
        go = self._clay(568, 182, 690, 222, colour if ready else "#CBD5E1", ui_shell._mix(colour if ready else "#94A3B8", 0.3, "#000000"),
                        radius=18, lift=4 if ready else 0,
                        command=(lambda: self.make_game(mk["typed"])) if ready else None)
        self._wbk_tagged(self._overlay_text(629, 202, "Make it ▶", 12, bold=True, family=face,
                                            fill="#FFFFFF"), go)
        for r, row in enumerate(("QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")):
            kw = 56
            keys = list(row) + (["⌫", "SPACE"] if r == 2 else [])
            widths = [kw if k != "SPACE" else 120 for k in keys]
            x = 400 - (sum(widths) + 6 * (len(keys) - 1)) / 2
            for k, w in zip(keys, widths):
                key = self._wbk_box(x, 234 + r * 56, x + w, 282 + r * 56, fill="#FFFFFF", outline=ui_shell._mix(colour, 0.5),
                                    radius=12, shadow=False, command=lambda c=k: self._make_key(c))
                self._wbk_text(x + w / 2, 258 + r * 56, k, 14 if len(k) == 1 else 10, key)
                x += w + 6

    def _make_key(self, key):
        mk = self._make
        if key == "⌫":
            mk["typed"] = mk["typed"][:-1]
        elif len(mk["typed"]) < 30:
            mk["typed"] += " " if key == "SPACE" else key.lower() if mk["typed"] else key
        self._make_draw()

    def make_game(self, topic):
        """Liza writes a round about `topic` (game_bank.clean_topic first);
        also how "Liza, make a game about X" lands here (assistant.py)."""
        topic = game_bank.clean_topic(topic)
        if not topic:
            self.show_make()
            _say([("Let's pick a different topic for our game!", "gentle")])
            return
        stop_game(self)
        profile = _profile()
        band = max(1, games.band(profile.get("class")))
        self._game = {"key": "make", "level": 1, "index": 0, "score": 0, "token": random.random(),
                      "round": {"engine": "choice", "questions": [], "host": {}, "topic": topic}}
        token = self._game["token"]
        self._game_page(f"Liza is making your game about {topic}")
        self._place_emoji("\U0001FA84", 400, 170, 72)
        dots = self._overlay_text(400, 250, "Writing your questions", 15, bold=True, fill=INK)
        self._overlay_text(400, 290, "This takes about ten seconds", 10, fill=INK_SOFT)
        _say([(f"Ooh, {topic}! Give me a few seconds to make your game.", "excited")])

        def tick(n=0):
            if getattr(self, "_game", None) is None or self._game.get("token") != token or self.overlay != "game_make":
                return
            self.canvas.itemconfigure(dots, text="Writing your questions" + "." * (n % 4))
            self.root.after(400, lambda: tick(n + 1))
        tick()

        def work():
            items = question_ai.generate("make", band, complete, n=8, topic=topic)
            self.root.after(0, lambda: self._make_ready(items, token, profile, topic))
        threading.Thread(target=work, daemon=True).start()

    def _make_ready(self, items, token, profile, topic):
        state = getattr(self, "_game", None)
        if not state or state.get("token") != token:
            return
        if len(items) < 3:
            self._game_page("")
            self._overlay_text(400, 200, f"I couldn't make a good game about {topic} just now.\nTry another topic!",
                               14, bold=True, fill=INK, width=640)
            self._kg_class_button(self.KG_ROW_3[2], "Pick a topic", self.show_make, primary=True)
            return
        rng = random.Random()
        data = {"engine": "choice", "game": "make", "topic": topic,
                "questions": [game_bank.ai_question(i, rng) for i in items],
                "host": game_bank.host_lines(profile.get("name", ""), rng)}
        data = games.add_twists(data, profile.get("class"), 1, rng)
        self._start_round("make", data, 1)

    # ----- From Our Chats: questions about what they talked to her about -----
    def _chats_game(self, profile):
        user_id = profile.get("user_id")
        band = games.band(profile.get("class"))
        lines = []
        try:
            rows = store.chat_log(user_id, limit=400) or []
            lines = [r["content"].strip()[:120] for r in rows if r.get("role") == "user" and r.get("content")][-30:]
        except Exception as exc:
            print(f"[GAMES] Could not read chats ({exc}).", flush=True)
        self._game = {"key": "chats", "round": {"engine": "choice", "questions": [], "host": {}},
                      "level": 1, "index": 0, "score": 0, "token": random.random()}
        self._game_page("Questions about what we talked about")
        if len(lines) < 3:
            self._overlay_text(400, 200, "Talk to me about a few things first --\nthen I'll make a game out of them!",
                               15, bold=True, fill=INK, width=600)
            _say([("Talk to me about a few things first, then I'll make a game out of them!", "warm")])
            return
        self._overlay_text(400, 200, "Liza is writing questions about our chats...", 15, bold=True, fill=INK)
        _say([("Ooh, let me think about what we talked about!", "excited")])
        token = self._game["token"]

        def work():
            items = question_ai.generate("chats", band, complete, about=lines, n=8)
            self.root.after(0, lambda: self._chats_ready(items, token, profile))
        threading.Thread(target=work, daemon=True).start()

    def _chats_ready(self, items, token, profile):
        state = getattr(self, "_game", None)
        if not state or state.get("token") != token:
            return
        if not items:
            self._game_page("Questions about what we talked about")
            self._overlay_text(400, 200, "I couldn't write them just now. Try again in a moment!", 14,
                               bold=True, fill=INK)
            return
        rng = random.Random()
        data = {"engine": "choice", "game": "chats", "questions": [game_bank.ai_question(i, rng) for i in items],
                "host": game_bank.host_lines(profile.get("name", ""), rng)}
        data = games.add_twists(data, profile.get("class"), 1, rng)
        self._start_round("chats", data, 1)
