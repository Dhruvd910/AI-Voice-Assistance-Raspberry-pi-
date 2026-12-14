"""The new look (Dec 2026): bright and playful, one frame for every hub.

The ShellScreens mixin of TutorUI (prefix _shell_). A screen built on
_shell() gets the garden behind it, a header with the time-of-day greeting,
the child's stars and streak, and a tab bar along the bottom:

    Home   Play   Quiz   Learn   Me

so the buttons that used to crowd every screen (Test, Workbook, Games,
Dashboard, Switch user, Trace, Today...) live in one place each. The
website draws the same frame (web/frontend/js/shell.js).
"""
import random
from datetime import date, datetime

import chapter_pack
import friend_memory
import game_bank
import games
import kg_games
import languages
import profiles
import state
from kg_workbook import INK, INK_SOFT

TABS = [("home", "Home", "\U0001F3E0"), ("play", "Play", "\U0001F3AE"),
        ("quiz", "Quiz", "\U0001F4DD"), ("learn", "Learn", "\U0001F4DA"), ("me", "Me", "\U0001F464")]
TAB_COLOUR = {"home": "#F59E0B", "play": "#7C3AED", "quiz": "#0EA5E9", "learn": "#059669", "me": "#E11D48"}
CATEGORY = {key: (name, picture, colour) for key, name, picture, colour in game_bank.CATEGORIES}
BAR_Y0, BAR_Y1 = 410, 470
TOP = 74             # where a hub's content starts, under the header
FACE = "Baloo 2"     # the rounded face of the game screens (Tk falls back if it is missing)


def _mix(colour, t, base="#FFFFFF"):
    """`colour` moved a share t of the way to `base` (white: a pastel tint)."""
    a = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


# Liza's Picks are all one subject; each gets its own colour so the page is not one pink.
PICK_COLOUR = {"make": "#F97316", "tug": "#E11D48", "chats": "#0EA5E9", "story": "#8B5CF6",
               "riddle": "#10B981", "guess": "#EC4899", "move": "#F97316"}


def _colour(game):
    return PICK_COLOUR.get(game["key"], CATEGORY["liza"][2]) if game["category"] == "liza" else CATEGORY[game["category"]][2]


def _ink(colour):
    """A dark shade of a subject's colour, for words on its pastel tint."""
    return _mix(colour, 0.45, "#1E1B4B")


def _profile():
    return profiles.active_profile() or {}


class ShellScreens:
    # ----- the frame -----
    def _shell(self, name, tab, title=None):
        profile = _profile()
        self._overlay_screen(name, "", tint="#FFF7E6")
        tag = self.OVERLAY_TAG
        # Header: the child, the greeting, and what they have earned.
        self._round_rect(14, 8, 786, 64, 26, fill="#FFFFFF", outline="#FDE68A", width=3, tags=tag)
        face = kg_games.profile_face(profile)
        if face is not None:
            self._place_overlay_asset(face, 22, 12)
        first, _follow = games.greeting(profile.get("name"), datetime.now().hour)
        self._overlay_text(76, 36, title or first, 16, bold=True, fill=INK, anchor="w")
        info = kg_games.game_summary(profile.get("user_id"))
        x = 770
        for picture, value, colour in (("\U0001F525", f"{info['streak']}", "#E11D48"),
                                       ("⭐", f"{info['coins']}", "#B45309")):
            self._round_rect(x - 88, 18, x, 54, 18, fill="#FFF7E6", outline=colour, width=2, tags=tag)
            self._place_emoji(picture, x - 66, 36, 24)
            self._overlay_text(x - 36, 36, value, 14, bold=True, fill=colour)
            x -= 98
        self._shell_tabs(tab)
        return info

    def _shell_tabs(self, active):
        tag = self.OVERLAY_TAG
        self._round_rect(14, BAR_Y0, 786, BAR_Y1, 30, fill="#FFFFFF", outline="#E9D5FF", width=3, tags=tag)
        width = (786 - 14 - 20) / len(TABS)
        for i, (key, label, picture) in enumerate(TABS):
            x0 = 24 + i * width
            on = key == active
            box = self._wbk_box(x0 + 4, BAR_Y0 + 6, x0 + width - 4, BAR_Y1 - 6,
                                fill=TAB_COLOUR[key] if on else "#FFFFFF",
                                outline=TAB_COLOUR[key] if on else "#FFFFFF", radius=22,
                                command=lambda k=key: self.show_tab(k), shadow=False)
            cx = x0 + width / 2
            self._wbk_tagged(self._place_emoji(picture, cx - 26, (BAR_Y0 + BAR_Y1) / 2, 26), box)
            self._wbk_tagged(self._overlay_text(cx + 12, (BAR_Y0 + BAR_Y1) / 2, label, 12, bold=True,
                                                fill="#FFFFFF" if on else INK_SOFT), box)

    def show_tab(self, key):
        kg_games.stop_game(self)
        if key == "home":
            if profiles.is_kindergarten(_profile().get("class")):
                self.show_kg_home()
            else:
                self._clear_overlay()
        else:
            {"play": self.show_play, "quiz": self.show_quiz, "learn": self.show_learn,
             "me": self.show_me}[key]()

    def _shell_card(self, box, picture, title, sub, colour, command, size=40):
        x0, y0, x1, y1 = box
        tag = self._wbk_box(x0, y0, x1, y1, fill=colour, outline="#FFFFFF", radius=20, command=command)
        cx = (x0 + x1) / 2
        # The picture, title and line sit together in the middle of the card
        # (they used to hang from its top and leave the bottom half empty).
        top = y0 + max(8, ((y1 - y0) - (size * 1.5 + 34 + (22 if sub else 0))) / 2)
        disc = self.canvas.create_oval(cx - size * 0.75, top, cx + size * 0.75, top + size * 1.5,
                                       fill="#FFFFFF", outline="", tags=self.OVERLAY_TAG)
        self._wbk_tagged(disc, tag)
        self._wbk_tagged(self._place_emoji(picture, cx, top + size * 0.75, size), tag)
        # Wrapped to the card, smaller when long: "Switch student" was cut at both edges.
        self._wbk_tagged(self._overlay_text(cx, top + size * 1.5 + 20, title, 11 if len(title) <= 11 else 10,
                                            bold=True, fill="#FFFFFF", width=x1 - x0 - 14, family=FACE), tag)
        if sub:
            self._wbk_tagged(self._overlay_text(cx, top + size * 1.5 + 44, sub, 8, fill="#FFFFFF",
                                                width=x1 - x0 - 14), tag)
        return tag

    # ----- Play -----
    def show_play(self, category="liza"):
        """The games list, in the clay style (soft, chunky, toy-like -- the
        UI/UX Pro Max recommendation for children's learning games): subjects
        down the left, the games as puffy cards on the right, each showing its
        level ladder (how far up the five levels the child has climbed)."""
        profile = _profile()
        info = self._shell("play", "play", "Let's play!")
        self._play_category = category
        mine = games.catalogue(profile.get("class"))
        # Subjects: only the ones this class has games in, with how many.
        subjects = [(k, n, p, c, sum(g["category"] == k for g in mine)) for k, n, p, c in game_bank.CATEGORIES]
        # Her own questions: written in the background while they choose.
        kg_games.top_up_pools(profile.get("user_id"), games.band(profile.get("class")),
                              ["mix", "riddle", "story", "rescue"])
        kg_games.warm_story_pictures(games.band(profile.get("class")))
        self.root.after(600, lambda: self.overlay == "play" and self.tricky_offer())
        subjects = [s for s in subjects if s[4]]
        self._clay(14, TOP, 186, 404, "#FFFFFF", "#E9D5FF", radius=26, lift=0)
        step = min(53, 316 // max(1, len(subjects)))       # seven subjects still fit the panel
        ph = step - 9
        for i, (key, name, picture, colour, count) in enumerate(subjects):
            y0 = TOP + 10 + i * step
            on = key == category
            pill = self._clay(24, y0, 176, y0 + ph, colour if on else "#FFFFFF",
                              colour if on else _mix(colour, 0.75), radius=22, lift=4 if on else 0,
                              command=lambda k=key: self.show_play(k))
            self._wbk_tagged(self._place_emoji(picture, 46, y0 + ph / 2, 24), pill)
            self._wbk_tagged(self._overlay_text(64, y0 + ph / 2 + 1, name, 12, bold=True, anchor="w", family=FACE,
                                                fill="#FFFFFF" if on else _ink(colour)), pill)
            dot = self.canvas.create_oval(150, y0 + ph / 2 - 11, 172, y0 + ph / 2 + 11, outline="", tags=self.OVERLAY_TAG,
                                          fill="#FFFFFF" if on else _mix(colour, 0.85))
            self._wbk_tagged(dot, pill)
            self._wbk_tagged(self._overlay_text(161, y0 + ph / 2 + 1, str(count), 10, bold=True, family=FACE,
                                                fill=colour if on else _ink(colour)), pill)
        shown = [g for g in mine if g["category"] == category][:6]
        gap, cols = 12, 3
        w = (586 - gap * (cols - 1)) // cols
        rows = max(1, -(-len(shown) // cols))
        h = min(190, (324 - gap * (rows - 1)) // rows)
        for i, game in enumerate(shown):
            x0, y0 = 200 + (i % cols) * (w + gap), TOP + (i // cols) * (h + gap)
            self._play_card(game, info["games"].get(game["key"]), x0, y0, w, h)
        if not getattr(self, "_play_greeted", False):
            self._play_greeted = True
            kg_games._say([("Pick a game!", "excited")])

    def _clay(self, x0, y0, x1, y1, fill, edge, radius=22, lift=6, command=None, width=3):
        """A clay shape: a chunky border, a darker base under it for depth, and
        a lighter top half so it looks puffed up. Returns its tag (a tap target
        when given a command)."""
        self._overlay_seq += 1
        tag = f"clay{self._overlay_seq}"
        tags = (self.OVERLAY_TAG, tag)
        if lift:
            self._round_rect(x0, y0 + lift, x1, y1 + lift, radius, fill=_mix(edge, 0.25, "#000000"),
                             outline="", tags=tags)
        self._round_rect(x0, y0, x1, y1, radius, fill=fill, outline=edge, width=width, tags=tags)
        if lift and y1 - y0 > 60:
            self._round_rect(x0 + 7, y0 + 7, x1 - 7, y0 + (y1 - y0) * 0.45, radius - 6,
                             fill=_mix(fill, 0.45), outline="", tags=tags)
        if command is not None:
            self.canvas.tag_bind(tag, "<Button-1>", lambda e: self._overlay_press(e, command))
        return tag

    def _ladder(self, x0, y, x1, stars, open_level, colour, tag, height=12):
        """Five little steps: full for a passed level, an outline for the one
        open to play, pale for the ones still closed."""
        step = (x1 - x0 - 4 * 5) / games.LEVELS
        for n in range(games.LEVELS):
            a = x0 + n * (step + 5)
            passed = stars[n] >= games.PASS_STARS
            fill = colour if passed else "#FFFFFF" if n + 1 == open_level else _mix(colour, 0.8)
            item = self._round_rect(a, y, a + step, y + height, height / 2, fill=fill,
                                    outline=colour if n + 1 == open_level and not passed else "",
                                    width=2, tags=self.OVERLAY_TAG)
            self._wbk_tagged(item, tag)

    def _play_card(self, game, stats, x0, y0, w, h):
        stats = stats or {"level": 1, "stars": [0] * games.LEVELS, "plays": 0}
        colour = _colour(game)
        x1, y1 = x0 + w, y0 + h - 6
        card = self._clay(x0, y0, x1, y1, _mix(colour, 0.86), colour, radius=24,
                          command=lambda k=game["key"]: self.show_levels(k))
        r = min(30, (h - 60) // 3)
        cx, cy = x0 + 16 + r, y0 + 14 + r
        for item in (self.canvas.create_oval(cx - r, cy - r + 3, cx + r, cy + r + 3, outline="",
                                             fill=_mix(colour, 0.5), tags=self.OVERLAY_TAG),
                     self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#FFFFFF",
                                             outline=_mix(colour, 0.55), width=3, tags=self.OVERLAY_TAG)):
            self._wbk_tagged(item, card)
        self._wbk_tagged(self._place_emoji(game["picture"], cx, cy, int(r * 1.25)), card)
        # Top right: NEW for a game never played, else the stars won on it.
        total = sum(stats["stars"])
        chip, ink = ("NEW", "#EA580C") if not stats.get("plays") else (f"\u2605 {total}", "#B45309")
        self._wbk_tagged(self._round_rect(x1 - 66, y0 + 12, x1 - 12, y0 + 36, 12, fill="#FFFFFF",
                                          outline=ink, width=2, tags=self.OVERLAY_TAG), card)
        self._wbk_tagged(self._overlay_text(x1 - 39, y0 + 25, chip, 10, bold=True, fill=ink, family=FACE), card)
        ty = cy + r + 18
        self._wbk_tagged(self._overlay_text(x0 + 16, ty, game["title"], 14, bold=True, anchor="w", family=FACE,
                                            fill=_ink(colour), width=w - 28, max_lines=1), card)
        if y1 - ty > 52:
            self._wbk_tagged(self._overlay_text(x0 + 16, ty + 20, game["sub"], 9, anchor="w", fill=INK_SOFT,
                                                width=w - 28, max_lines=1), card)
        if game["key"] in games.NO_LEVELS:      # no ladder: a new round every time
            self._wbk_tagged(self._overlay_text(x0 + 16, y1 - 18, "\u2728 New every time", 9, bold=True,
                                                anchor="w", family=FACE, fill=_ink(colour)), card)
            return
        level = stats["level"]
        self._wbk_tagged(self._overlay_text(x1 - 14, y1 - 18, f"Lv {level}", 11, bold=True, anchor="e",
                                            family=FACE, fill=_ink(colour)), card)
        self._ladder(x0 + 16, y1 - 24, x1 - 58, stats["stars"], level, colour, card)

    # ----- the level map: five levels to climb, one game -----
    def show_levels(self, key):
        """Five stepping stones along a path. Passed levels show their stars;
        the open one bounces; the rest are locked until the one before has
        two stars. Tapping an open stone plays that level."""
        if key in games.NO_LEVELS:     # their own chats, or a topic they choose: no levels
            self.show_game(key)
            return
        profile = _profile()
        info = self._shell("levels", "play", "Pick a level")
        game = next((g for g in games.catalogue(profile.get("class")) if g["key"] == key), None)
        if game is None:
            self.show_play()
            return
        stats = info["games"].get(key) or {"level": 1, "stars": [0] * games.LEVELS}
        b = games.band(profile.get("class"))
        colour = _colour(game)
        timed = games.timed(key, profile.get("class"))
        self._clay(14, TOP, 786, 404, _mix(colour, 0.9), _mix(colour, 0.6), radius=28, lift=0)
        back = self._clay(26, TOP + 12, 126, TOP + 52, "#FFFFFF", colour, radius=20, lift=4,
                          command=lambda: self.show_play(getattr(self, "_play_category", None) or "liza"))
        self._wbk_tagged(self._overlay_text(76, TOP + 32, "\u2039 Games", 12, bold=True, family=FACE,
                                            fill=_ink(colour)), back)
        self.canvas.create_oval(146, TOP + 8, 194, TOP + 56, fill="#FFFFFF", outline=_mix(colour, 0.55),
                                width=3, tags=self.OVERLAY_TAG)
        self._place_emoji(game["picture"], 170, TOP + 32, 30)
        self._overlay_text(206, TOP + 24, game["title"], 18, bold=True, anchor="w", family=FACE, fill=_ink(colour))
        self._overlay_text(206, TOP + 46, game["sub"], 10, anchor="w", fill=INK_SOFT)
        total = sum(stats["stars"])
        self._clay(646, TOP + 14, 772, TOP + 50, "#FFFFFF", "#F59E0B", radius=18, lift=3)
        self._overlay_text(709, TOP + 32, f"\u2605 {total} / {3 * games.LEVELS}", 13, bold=True,
                           family=FACE, fill="#B45309")
        # The path, then the stones on it.
        spots = [(110 + n * 145, TOP + (205 if n % 2 == 0 else 135)) for n in range(games.LEVELS)]
        flat = [v for spot in spots for v in spot]
        self.canvas.create_line(*flat, fill=_mix(colour, 0.65), width=18, smooth=True, capstyle="round",
                                tags=self.OVERLAY_TAG)
        self.canvas.create_line(*flat, fill="#FFFFFF", width=4, smooth=True, dash=(10, 10),
                                tags=self.OVERLAY_TAG)
        open_level = stats["level"]
        for n, (cx, cy) in enumerate(spots, start=1):
            self._level_stone(key, n, cx, cy, stats["stars"][n - 1], open_level, colour, b, timed)
        line = (f"Level {open_level} is next! Tap it to play." if open_level > 1 or stats["stars"][0]
                else "Start with level one!")
        kg_games._say([(line, "excited")])

    def _level_stone(self, key, n, cx, cy, stars, open_level, colour, b, timed):
        locked = n > open_level
        current = n == open_level
        r = 44 if current else 38
        fill = "#CBD5E1" if locked else colour
        command = (lambda: self._level_locked(n)) if locked else (lambda: self.start_game(key, n))
        self._overlay_seq += 1
        tag = f"stone{self._overlay_seq}"
        tags = (self.OVERLAY_TAG, tag)
        edge = _mix(fill, 0.3, "#000000")
        self.canvas.create_oval(cx - r, cy - r + 8, cx + r, cy + r + 8, fill=_mix(edge, 0.2, "#000000"),
                                outline="", tags=tags)
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill, outline=edge, width=3, tags=tags)
        self.canvas.create_oval(cx - r * 0.6, cy - r * 0.8, cx + r * 0.2, cy - r * 0.35, fill=_mix(fill, 0.45),
                                outline="", tags=tags)
        self.canvas.tag_bind(tag, "<Button-1>", lambda e: self._overlay_press(e, command))
        if current:
            ring = self.canvas.create_oval(cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8, outline="#F59E0B",
                                           width=4, tags=self.OVERLAY_TAG)
            self._wbk_tagged(ring, tag)
            self._level_pulse(ring, cx, cy, r, 0)
        if locked:
            self._wbk_tagged(self._place_emoji("\U0001F512", cx, cy, 34), tag)
        else:
            self._wbk_tagged(self._overlay_text(cx, cy + 2, str(n), 28 if current else 24, bold=True,
                                                family=FACE, fill="#FFFFFF"), tag)
        if not locked:
            for i in range(3):
                self._wbk_tagged(self._overlay_text(cx - 24 + i * 24, cy - r - 14, "\u2605" if i < stars else "\u2606",
                                                    15, bold=True, fill="#F59E0B" if i < stars else "#94A3B8"), tag)
        below = cy + r + (34 if current else 24)
        self._wbk_tagged(self._overlay_text(cx, below, games.LEVEL_NAMES[n - 1], 13, bold=True, family=FACE,
                                            fill=INK_SOFT if locked else _ink(colour)), tag)
        self._wbk_tagged(self._overlay_text(cx, below + 22, games.level_line(n, b, timed), 9, fill=INK_SOFT,
                                            width=128), tag)
        if current:
            flag = self._clay(cx - 32, cy + r + 2, cx + 32, cy + r + 22, "#F59E0B", "#B45309", radius=10, lift=0,
                              command=command, width=2)
            self._wbk_tagged(self._overlay_text(cx, cy + r + 12, "\u25B6 PLAY", 9, bold=True, family=FACE,
                                                fill="#FFFFFF"), flag)

    def _level_pulse(self, ring, cx, cy, r, step):
        """The open level's ring breathes in and out, to say 'tap me'."""
        if self.overlay != "levels" or not self.canvas.find_withtag(ring):
            return
        grow = 6 + 6 * abs((step % 20) - 10) / 10
        self.canvas.coords(ring, cx - r - grow, cy - r - grow, cx + r + grow, cy + r + grow)
        self.root.after(70, lambda: self._level_pulse(ring, cx, cy, r, step + 1))

    def _level_locked(self, n):
        kg_games._say([(f"Get two stars on level {n - 1} to open this one!", "gentle")])

    # ----- Quiz -----
    def show_quiz(self):
        profile = _profile()
        self._shell("quiz", "quiz", "Daily quiz")
        today = date.today().isoformat()
        done = kg_games.quiz_done(profile.get("user_id"), today)
        self._round_rect(150, TOP + 10, 650, 396, 30, fill="#FFFFFF", outline="#0EA5E9", width=4,
                         tags=self.OVERLAY_TAG)
        self._place_emoji("\U0001F4DD", 400, TOP + 66, 64)
        if done:
            stars = games.stars(done["score"], done["out_of"])
            self._overlay_text(400, TOP + 136, f"Today: {done['score']} out of {done['out_of']}", 20,
                               bold=True, fill=INK)
            for i in range(3):
                self._overlay_text(330 + i * 70, TOP + 190, "★" if i < stars else "☆", 38,
                                   bold=True, fill="#F59E0B" if i < stars else "#CBD5E1")
            self._overlay_text(400, TOP + 250, "A new quiz comes tomorrow!", 14, fill=INK_SOFT)
            self._overlay_text(400, TOP + 284, "Play a game meanwhile?", 12, fill=INK_SOFT)
            return
        self._overlay_text(400, TOP + 136, "Today's quiz", 22, bold=True, fill=INK)
        self._overlay_text(400, TOP + 172, "5 questions from different subjects", 12, fill=INK_SOFT)
        self._overlay_text(400, TOP + 200, "Double stars today!", 12, bold=True, fill="#B45309")
        self._overlay_button(300, TOP + 236, 500, TOP + 296, "Start", self.start_quiz, fill="#0EA5E9", size=16)
        kg_games._say([("Ready for today's quiz?", "excited")])

    # ----- Learn -----
    def show_learn(self):
        profile = _profile()
        self._shell("learn", "learn", "Learn")
        if profiles.is_kindergarten(profile.get("class")):
            self._trace_return = self.show_learn
            cards = [("✏️", "Trace letters", "With your finger", "#E11D48", self.show_trace),
                     ("⭐", "Today's path", "5 small steps", "#F59E0B", self.show_kg_path),
                     ("\U0001F4D2", "Workbook", "Match, add, colour", "#F97316", self.show_kg_workbook),
                     ("\U0001F3C6", "Test yourself", "What have I learned?", "#0EA5E9", self.show_kg_test_picker)]
        else:
            def mode(i):
                return lambda: (self._clear_overlay(), self.set_mode(i))
            cards = [("\U0001F4AC", "Ask Liza", "Tutor: ask anything", "#7C3AED", mode(0)),
                     ("\U0001F91D", "Talk it through", "Co-tell together", "#14B8A6", mode(1)),
                     ("\U0001F393", "You teach me", "Re-tell what you learned", "#F59E0B", mode(2)),
                     ("✍️", "Whiteboard", "Write and solve", "#2563EB",
                      lambda: (self._clear_overlay(), self.open_whiteboard()))]
        klass = str(profile.get("class") or "")
        if klass.isdigit() and int(klass) >= 6:
            # Book Explorer: a chapter of their own book as a story, a mind map and a quiz.
            cards.append(("\U0001F4DA", "Book Explorer", "Your chapters as stories", "#DB2777",
                          lambda: self.show_chapters()))
        step = 154 if len(cards) > 4 else 192
        for i, (picture, title, sub, colour, command) in enumerate(cards):
            x0 = 22 + i * step
            self._shell_card((x0, TOP + 40, x0 + step - 12, TOP + 300), picture, title, sub, colour, command,
                             size=50 if step > 160 else 44)

    # ----- Book Explorer (chapter_pack; web screens/explore.js) -----
    SUBJECT_ICON = {"Maths": "\U0001F522", "Science": "\U0001F52C", "Social Science": "\U0001F30F",
                    "English": "\U0001F524", "Physics": "\u269B\uFE0F", "Chemistry": "\U0001F9EA",
                    "Biology": "\U0001F9EC", "History": "\U0001F3DB\uFE0F", "Geography": "\U0001F5FA\uFE0F",
                    "Economics": "\U0001F4B0", "Computer Science": "\U0001F4BB"}

    def show_chapters(self, subject=None, page=0):
        klass = _profile().get("class")
        try:
            chs = chapter_pack.chapters(klass)
        except Exception as exc:
            print(f"[CHAPTER] Books unreadable ({exc}).", flush=True)
            chs = []
        self._shell("chapters", "learn", "Book Explorer")
        if not chs:
            self._overlay_text(400, 230, "Liza's books for this class are not here yet.", 14, bold=True, fill=INK)
            return
        subjects = list(dict.fromkeys(c["subject"] for c in chs))
        subject = subject if subject in subjects else subjects[0]
        self._clay(14, TOP, 186, 404, "#FFFFFF", "#E9D5FF", radius=26, lift=0)
        step = min(53, 316 // max(1, len(subjects)))
        for i, sub in enumerate(subjects):
            y0 = TOP + 10 + i * step
            on = sub == subject
            tag = self._wbk_box(24, y0, 176, y0 + step - 9, fill="#DB2777" if on else "#F8FAFC",
                                outline="#DB2777" if on else "#E2E8F0", radius=18,
                                command=lambda s=sub: self.show_chapters(s))
            self._wbk_tagged(self._place_emoji(self.SUBJECT_ICON.get(sub, "\U0001F4D8"), 44, y0 + (step - 9) / 2, 20), tag)
            self._wbk_tagged(self._overlay_text(62, y0 + (step - 9) / 2, sub, 10, bold=True,
                                                fill="#FFFFFF" if on else INK, anchor="w", width=110), tag)
        mine = [c for c in chs if c["subject"] == subject]
        per = 8
        pages = max(1, -(-len(mine) // per))
        page = max(0, min(page, pages - 1))
        for i, c in enumerate(mine[page * per:(page + 1) * per]):
            x0, y0 = 198 + (i % 2) * 296, TOP + (i // 2) * 74
            tag = self._wbk_box(x0, y0, x0 + 284, y0 + 64, fill="#FFFFFF", outline="#F9A8D4", radius=18,
                                command=lambda c=c: self.show_chapter_pack(subject, c["chapter"], c["title"]))
            oval = self.canvas.create_oval(x0 + 12, y0 + 12, x0 + 52, y0 + 52, fill="#FCE7F3", outline="",
                                           tags=self.OVERLAY_TAG)
            self._wbk_tagged(oval, tag)
            self._wbk_text(x0 + 32, y0 + 32, str(c["chapter"]), 13, tag, fill="#9D174D")
            self._wbk_tagged(self._overlay_text(x0 + 62, y0 + 32, c["title"], 11, bold=True, fill=INK, anchor="w",
                                                width=210, max_lines=2, family=FACE), tag)
        if pages > 1:
            for label, to, x0 in (("\u2039 Back", page - 1, 470), ("More \u203A", page + 1, 640)):
                if 0 <= to < pages:
                    tag = self._wbk_box(x0, 372, x0 + 140, 404, fill="#FFFFFF", outline="#F9A8D4", radius=14,
                                        command=lambda t=to: self.show_chapters(subject, t))
                    self._wbk_text(x0 + 70, 388, label, 11, tag)
        if not getattr(self, "_chapters_greeted", False):
            self._chapters_greeted = True
            kg_games._say([("Pick a chapter from your book, and I'll turn it into a story, a picture and a quiz "
                            "for you!", "excited")])

    def _chapter_pack_path(self, klass, subject, chapter):
        import os
        safe = "".join(ch if ch.isalnum() else "_" for ch in f"{klass}-{subject}-{chapter}")
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "chapter_packs", f"{safe}.json")

    def show_chapter_pack(self, subject, chapter, title="", view="story", pack=None):
        import json
        import os
        import threading
        klass = _profile().get("class")
        path = self._chapter_pack_path(klass, subject, chapter)
        if pack is None and os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                pack = json.load(handle)
        icon = self.SUBJECT_ICON.get(subject, "\U0001F4D8")
        self._shell("chapter_pack", "learn", f"{icon}  Chapter {chapter}")
        if pack is None:
            # The first time it is opened she reads it (about 15 s); then it is kept.
            self._clay(250, 150, 740, 320, "#FFFFFF", "#0EA5E9", radius=26)
            self._overlay_text(495, 214, "Liza is reading the chapter...", 18, bold=True, fill="#0369A1", family=FACE)
            self._overlay_text(495, 256, title, 11, fill=INK_SOFT, width=440)
            liza = kg_games._liza_still(230)
            if liza is not None:
                from PIL import ImageTk
                photo = ImageTk.PhotoImage(liza)
                self._overlay_photos.append(photo)
                self.canvas.create_image(130, 400, image=photo, anchor="s", tags=self.OVERLAY_TAG)

            def work():
                text = chapter_pack.chapter_text(klass, subject, chapter)
                # No text, no pack: from the title alone it would be made up, not their book.
                made = chapter_pack.make(klass, subject, title, text, kg_games.complete) if len(text) > 500 else None
                if made:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w", encoding="utf-8") as handle:
                        json.dump(made, handle, ensure_ascii=False)
                self.root.after(0, lambda: self.overlay == "chapter_pack" and (
                    self.show_chapter_pack(subject, chapter, title, view, made) if made else
                    self._overlay_text(495, 290, "I couldn't read it just now. Try again in a minute.", 11,
                                       bold=True, fill="#DC2626")))
            threading.Thread(target=work, daemon=True).start()
            return
        open_view = lambda v: self.show_chapter_pack(subject, chapter, title, v, pack)
        tabs = [("\u2039 Chapters", None), ("\U0001F4D6 Story", "story"), ("\U0001F9E0 Big ideas", "ideas"),
                ("\u2753 Quiz", "quiz")]
        x = 14
        for label, v in tabs:
            w = 160 if v is None else 196
            on = v == view
            tag = self._wbk_box(x, TOP - 2, x + w, TOP + 40, fill="#0EA5E9" if on else "#FFFFFF",
                                outline="#0EA5E9" if on else "#BAE6FD", radius=16,
                                command=(lambda: self.show_chapters(subject)) if v is None else (lambda v=v: open_view(v)))
            self._wbk_text(x + w / 2, TOP + 19, label, 11, tag, fill="#FFFFFF" if on else "#0369A1")
            x += w + 8
        self._overlay_text(400, TOP + 60, pack["title"], 13, bold=True, fill=INK, width=760, max_lines=1, family=FACE)
        {"story": self._chapter_story, "ideas": self._chapter_ideas, "quiz": self._chapter_quiz}[view](
            pack, subject, chapter, open_view)

    def _chapter_story(self, pack, subject, chapter, open_view):
        here = lambda: self.overlay == "chapter_pack"
        self._visual_card({"kind": "scene", "query": pack["picture"],
                           "emoji": "".join(i["emoji"] for i in pack["ideas"][:3])},
                          "#0EA5E9", None, box=(14, 152, 350, 404), alive=here)
        self._round_rect(362, 152, 786, 344, 18, fill="#FFFBEB", outline="#FDE68A", width=3, tags=self.OVERLAY_TAG)
        self._overlay_text(574, 248, pack["story"], 9, fill=INK, width=400, max_lines=12)
        tag = self._wbk_box(362, 356, 562, 402, fill="#16A34A", outline="#16A34A", radius=18,
                            command=lambda: kg_games._say([(pack["story"], "warm")]))
        self._wbk_text(462, 379, "\U0001F50A  Read it to me", 12, tag, fill="#FFFFFF")
        tag = self._wbk_box(576, 356, 786, 402, fill="#FFFFFF", outline="#BAE6FD", radius=18,
                            command=lambda: open_view("ideas"))
        self._wbk_text(681, 379, "Big ideas \u203A", 12, tag, fill="#0369A1")
        kg_games._say([(f"{pack['title']}.", "warm"), (pack["story"], "warm")])

    def _chapter_ideas(self, pack, subject, chapter, open_view):
        import math
        x0, y0, w, h = 14, 152, 772, 200
        self._round_rect(x0, y0, x0 + w, y0 + h, 24, fill="#FFFFFF", outline="#BAE6FD", width=3, tags=self.OVERLAY_TAG)
        cx, cy = x0 + w / 2, y0 + h / 2
        ideas = pack["ideas"]
        spots = []
        for i in range(len(ideas)):
            a = -math.pi / 2 + i * 2 * math.pi / len(ideas)
            spots.append((cx + math.cos(a) * (w / 2 - 110), cy + math.sin(a) * (h / 2 - 30)))
        for x, y in spots:
            self.canvas.create_line(cx, cy, x, y, fill="#7DD3FC", width=4, tags=self.OVERLAY_TAG)
        self._round_rect(cx - 110, cy - 30, cx + 110, cy + 30, 28, fill="#0EA5E9", outline="", tags=self.OVERLAY_TAG)
        self._overlay_text(cx, cy, pack["title"], 10, bold=True, fill="#FFFFFF", width=200, max_lines=2, family=FACE)

        def tell(idea):
            self.canvas.delete("mm_detail")
            self._round_rect(14, 360, 574, 402, 14, fill="#EFF6FF", outline="#60A5FA", width=2,
                             tags=(self.OVERLAY_TAG, "mm_detail"))
            self._overlay_text(294, 381, f"{idea['detail']}", 10, bold=True, fill=INK, width=540, max_lines=2,
                               tags=(self.OVERLAY_TAG, "mm_detail"))
            kg_games._say([(f"{idea['idea']}. {idea['detail']}", "warm")])
        for (x, y), idea in zip(spots, ideas):
            tag = self._wbk_box(x - 95, y - 24, x + 95, y + 24, fill="#F0F9FF", outline="#7DD3FC", radius=22,
                                command=lambda i=idea: tell(i))
            self._wbk_tagged(self._place_emoji(idea["emoji"], x - 74, y, 22), tag)
            self._wbk_tagged(self._overlay_text(x - 56, y, idea["idea"], 9, bold=True, fill="#0C4A6E", anchor="w",
                                                width=146, max_lines=2, family=FACE), tag)
        self._round_rect(14, 360, 574, 402, 14, fill="#EFF6FF", outline="#60A5FA", width=2,
                         tags=(self.OVERLAY_TAG, "mm_detail"))
        self._overlay_text(294, 381, "Tap an idea and I'll explain it.", 10, bold=True, fill=INK_SOFT,
                           tags=(self.OVERLAY_TAG, "mm_detail"))
        tag = self._wbk_box(586, 358, 786, 404, fill="#16A34A", outline="#16A34A", radius=18,
                            command=lambda: open_view("quiz"))
        self._wbk_text(686, 381, "Quiz time \u203A", 12, tag, fill="#FFFFFF")
        kg_games._say([(f"Here are the big ideas of {pack['title']}. Tap one and I'll tell you about it.", "warm")])

    def _chapter_quiz(self, pack, subject, chapter, open_view, index=0, score=0):
        qs = pack["questions"]
        self.canvas.delete("xq")
        tags = (self.OVERLAY_TAG, "xq")
        if index >= len(qs):
            stars = 3 if score >= len(qs) else 2 if score >= len(qs) - 1 else 1 if score >= 2 else 0
            self._kg_note("chapter", f"{subject} {chapter}", detail=pack["title"], score=score, out_of=len(qs),
                          once=False)
            self._clay(190, 156, 610, 400, "#FFFFFF", "#0EA5E9", radius=28)
            self._place_emoji("\U0001F3C6" if stars == 3 else "\U0001F4D8", 400, 206, 50)
            self._overlay_text(400, 262, f"{score} out of {len(qs)}", 20, bold=True, fill=INK, family=FACE)
            self._overlay_text(400, 302, "\u2605" * stars + "\u2606" * (3 - stars), 24, fill="#F59E0B")
            self._overlay_text(400, 346, "You know this chapter!" if stars == 3 else
                               "Read the story again, then try once more.", 11, fill=INK_SOFT)
            kg_games._say([(f"Amazing! You know {pack['title']}!" if stars == 3 else
                            f"Well done! {score} out of {len(qs)}. Shall we read the story once more?", "excited")])
            return
        q = qs[index]
        self._round_rect(14, 152, 786, 214, 18, fill="#FFFFFF", outline="#BAE6FD", width=3, tags=tags)
        self._overlay_text(400, 183, f"{index + 1}/{len(qs)}   {q['prompt']}", 12, bold=True, fill=INK, width=740,
                           max_lines=2, tags=tags, family=FACE)
        tried = []

        def tap(option, box):
            if option in tried:
                return
            if option != q["answer"]:
                tried.append(option)
                self._round_rect(*box, 18, fill="", outline="#F59E0B", width=5, tags=tags)
                if len(tried) >= 2:
                    kg_games._say([(f"It's {q['answer']}. {q.get('why', '')}", "gentle")])
                    self.root.after(3200, lambda: self.overlay == "chapter_pack" and
                                    self._chapter_quiz(pack, subject, chapter, open_view, index + 1, score))
                else:
                    kg_games._say([("Not quite. Have another look!", "gentle")])
                return
            tried.append(option)
            self._round_rect(*box, 18, fill="", outline="#22C55E", width=6, tags=tags)
            if q.get("why"):
                self._overlay_text(400, 384, q["why"], 10, bold=True, fill="#059669", width=760, tags=tags)
            kg_games._say([(["Yes!", "Correct!", "Well done!"][index % 3] + " " + q.get("why", ""), "excited")])
            self.root.after(2400, lambda: self.overlay == "chapter_pack" and self._chapter_quiz(
                pack, subject, chapter, open_view, index + 1, score + (0 if len(tried) > 1 else 1)))
        for i, option in enumerate(q["options"]):
            x0, y0 = 14 + (i % 2) * 392, 224 + (i // 2) * 66
            box = (x0, y0, x0 + 380, y0 + 56)
            tag = self._wbk_box(*box, fill="#FFFFFF", outline="#0EA5E9", radius=18,
                                command=lambda o=option, b=box: tap(o, b))
            self.canvas.addtag_withtag("xq", tag)
            self._wbk_tagged(self._overlay_text(x0 + 190, y0 + 28, option, 10, bold=True, fill=INK, width=356,
                                                max_lines=2, tags=tags), tag)
        kg_games._say([(q["prompt"], "curious")])

    # ----- Me -----
    def show_me(self):
        profile = _profile()
        info = self._shell("me", "me", "Me")
        tag = self.OVERLAY_TAG
        self._round_rect(22, TOP + 6, 300, 400, 26, fill="#FFFFFF", outline="#FBCFE8", width=3, tags=tag)
        face = kg_games.profile_face(profile, 96)
        if face is not None:
            self._place_overlay_asset(face, 113, TOP + 24)
        self._overlay_text(161, TOP + 148, profile.get("name", "Student"), 18, bold=True, fill=INK)
        klass = profile.get("class")
        self._overlay_text(161, TOP + 178, "Kindergarten" if klass == profiles.KG_CLASS else f"Class {klass}",
                           12, fill=INK_SOFT)
        self._overlay_text(161, TOP + 204, "Speaks " + languages.name(languages.code_of(profile)) + " and English",
                           10, fill=INK_SOFT)
        played = sum(g["plays"] for g in info["games"].values())
        self._overlay_text(161, TOP + 246, f"★ {info['coins']} stars   •   {played} games", 11,
                           bold=True, fill="#B45309")
        self._overlay_text(161, TOP + 274, f"{info['streak']}-day streak", 11, bold=True, fill="#E11D48")
        buttons = [("\U0001F4CA", "My progress", "#4F46E5", self.show_progress),
                   ("\U0001F4AC", "My chats", "#0EA5E9", self.show_chat_history),
                   # Liza's Room is for the KG children; the older ones keep their sticker book here.
                   ("\U0001F3E0", "Liza's Room", "#EC4899", self.show_room)
                   if profiles.is_kindergarten(klass) else ("\U0001F31F", "My stickers", "#EC4899", self.show_stickers),
                   ("✏️", "Edit me", "#14B8A6", lambda: self.show_profile_setup(_profile())),
                   ("\U0001F465", "Switch student", "#F59E0B", self.show_profile_picker),
                   ("\U0001F634", "Sleep", "#7C3AED", lambda: (self._clear_overlay(), self.go_to_sleep())),
                   ("\U0001F6AA", "Sign out", "#64748B", self._auth_sign_out),
                   ("\u274C", "Exit Liza", "#DC2626", self._me_exit)]
        for i, (picture, label, colour, command) in enumerate(buttons):
            col, row = i % 4, i // 4
            x0, y0 = 312 + col * 118, TOP + 6 + row * 160
            self._shell_card((x0, y0, x0 + 110, y0 + 150), picture, label, None, colour, command, size=30)

    def _me_exit(self):
        """Two taps, as the old cross: a stray touch must not shut her down."""
        if getattr(self, "_me_exit_armed", False):
            print("[UI] Exit tapped twice. Closing Liza...", flush=True)
            import os
            import signal
            self.root.after(150, lambda: os.kill(os.getpid(), signal.SIGTERM))
            return
        self._me_exit_armed = True
        self._overlay_text(400, 396, "Tap Exit Liza again to close her", 11, bold=True, fill="#DC2626")
        self.root.after(4000, lambda: setattr(self, "_me_exit_armed", False))

    def show_stickers(self):
        """The sticker book: one won after every game (game_bank.STICKERS)."""
        import store
        profile = _profile()
        self._shell("stickers", "me", "My stickers")
        try:
            rows = store.recent_activities(profile.get("user_id"), limit=2000)
        except Exception:
            rows = []
        have = {}
        for row in rows:
            if row.get("kind") == "sticker":
                have[row.get("topic")] = have.get(row.get("topic"), 0) + 1
        every = [(s2, r) for r in ("common", "rare", "legendary") for s2 in game_bank.STICKERS[r]]
        got = sum(1 for s2, _r in every if s2 in have)
        self._overlay_text(400, TOP + 12, f"{got} of {len(every)} collected -- win more by playing games!",
                           11, bold=True, fill=INK)
        ring = {"common": "#FDE68A", "rare": "#C4B5FD", "legendary": "#F59E0B"}
        for i, (sticker, rarity) in enumerate(every):
            col, row = i % 12, i // 12
            cx, cy = 52 + col * 63, TOP + 56 + row * 74
            self._round_rect(cx - 28, cy - 28, cx + 28, cy + 28, 16, fill="#FFFFFF" if sticker in have else "#F1F5F9",
                             outline=ring[rarity], width=3, tags=self.OVERLAY_TAG)
            if sticker in have:
                self._place_emoji(sticker, cx, cy - 2, 34)
                if have[sticker] > 1:
                    self._overlay_text(cx + 20, cy + 20, f"x{have[sticker]}", 7, bold=True, fill=INK_SOFT)
            else:
                self._overlay_text(cx, cy, "?", 18, bold=True, fill="#CBD5E1")

    # ----- Liza's Room: stars buy her things (games.ROOM_ITEMS) -----
    ROOM_TABS = (("dress", "Dress", ("hat", "glasses", "neck")), ("decor", "Room", ("decor",)),
                 ("food", "Feed", ("food",)), ("stickers", "Stickers", ()))
    ROOM_WALL_AT = [(64, 160), (124, 160), (64, 226), (124, 226), (328, 160), (388, 160), (328, 226), (388, 226)]
    ROOM_FLOOR_AT = [(62, 362), (390, 362), (110, 384), (342, 384), (36, 388), (416, 388)]

    def show_room(self, tab="dress", line=None):
        import store
        from PIL import ImageTk
        profile = _profile()
        uid = profile.get("user_id")
        info = self._shell("room", "me", "Liza's Room")
        room = games.room_of(kg_games.tricky_book(uid))
        coins = games.room_coins(info["coins"], room)
        today = date.today().isoformat()
        tag = self.OVERLAY_TAG
        # The room: a wall with sticker spots, a wooden floor, Liza in the middle.
        self._round_rect(22, TOP + 2, 432, 402, 24, fill="#FDF2F8", outline="#F9A8D4", width=3, tags=tag)
        self._round_rect(25, 326, 429, 399, 20, fill="#F5D0A9", outline="", tags=tag)
        self.canvas.create_line(25, 326, 429, 326, fill="#D97706", width=3, tags=tag)
        back = self._clay(32, TOP + 10, 118, TOP + 46, "#FFFFFF", "#EC4899", radius=18, lift=4, command=self.show_me)
        self._wbk_tagged(self._overlay_text(75, TOP + 28, "\u2039 Back", 12, bold=True, family=FACE, fill="#9D174D"), back)
        for i, (cx, cy) in enumerate(self.ROOM_WALL_AT):
            sticker = room["wall"][i] if i < len(room["wall"]) else None
            spot = self._wbk_box(cx - 27, cy - 27, cx + 27, cy + 27, fill="#FFFFFF" if sticker else "#FCE7F3",
                                 outline="#F9A8D4", radius=14, shadow=False,
                                 command=(lambda i=i: self._room_unstick(i)) if sticker else
                                 (lambda: self.show_room("stickers", "Pick a sticker for the wall!")))
            if sticker:
                self._wbk_tagged(self._place_emoji(sticker, cx, cy, 34), spot)
        for i, key in enumerate((room["wear"].get("decor") or [])[:len(self.ROOM_FLOOR_AT)]):
            self._room_art(key, *self.ROOM_FLOOR_AT[i], box=44)
        height = 230
        liza = kg_games._liza_still(height)
        lx, ly = 227, 396 - height
        if liza is not None:
            photo = ImageTk.PhotoImage(liza)
            self._overlay_photos.append(photo)
            self.canvas.create_image(lx, 396, image=photo, anchor="s", tags=tag)
        k = height / 250
        for kind in ("neck", "glasses", "hat"):
            worn = room["wear"].get(kind)
            if worn in games.ROOM_FIT:
                edge, fx, fy, fw = games.ROOM_FIT[worn]
                self._room_art(worn, lx + (fx - 93.5) * k, ly + fy * k, width=fw * k, edge=edge)
        fed = games.room_fed(room, today)
        self._overlay_text(227, TOP + 22, "\u2665" * fed + "\u2661" * (games.ROOM_FULL - fed), 18, bold=True,
                           fill="#E11D48")
        if line:
            self._round_rect(130, 340, 324, 390, 16, fill="#FFFFFF", outline="#F9A8D4", width=2, tags=tag)
            self._overlay_text(227, 365, line, 9, bold=True, fill=INK, width=180, max_lines=2)
        # The shop: stars to spend, four tabs, the things in this one.
        self._round_rect(442, TOP + 2, 778, 402, 24, fill="#FFFFFF", outline="#FBCFE8", width=3, tags=tag)
        self._overlay_text(610, TOP + 22, f"\u2B50 {coins} to spend", 13, bold=True, fill="#B45309", family=FACE)
        self._overlay_text(610, 394, games.ROOM_CREDIT, 7, fill="#94A3B8")
        for i, (key, label, _kinds) in enumerate(self.ROOM_TABS):
            x0 = 452 + i * 80
            on = key == tab
            box = self._wbk_box(x0, TOP + 42, x0 + 74, TOP + 74, fill="#EC4899" if on else "#FDF2F8",
                                outline="#EC4899", radius=14, shadow=False,
                                command=lambda t=key: self.show_room(t))
            self._wbk_tagged(self._overlay_text(x0 + 37, TOP + 58, label, 10, bold=True,
                                                fill="#FFFFFF" if on else "#9D174D"), box)
        kinds = dict((k, v) for k, _l, v in self.ROOM_TABS)[tab]
        if tab == "stickers":
            try:
                rows = store.recent_activities(uid, limit=2000)
            except Exception:
                rows = []
            # shortcut: the newest 11 stickers only; a page of them when someone has more.
            have = list(dict.fromkeys(r.get("topic") for r in rows if r.get("kind") == "sticker"))[:11]
            cells = [(s2, None, lambda s2=s2: self._room_stick(s2)) for s2 in have]
            cells.append(("\U0001F4D6", "Book", self.show_stickers))
            cells = [(("emoji", c), n, f) for c, n, f in cells]
            if not have:
                self._overlay_text(610, TOP + 300, "Win stickers by playing games!", 10, bold=True, fill=INK_SOFT)
        else:
            cells = []
            for key, (pic, kind, price, _name) in games.ROOM_ITEMS.items():
                if kind not in kinds:
                    continue
                owned = key in room["owned"]
                on = room["wear"].get(kind) == key or key in (room["wear"].get("decor") or [])
                note = "On" if owned and on else "Off" if owned else f"\u2B50 {price}"
                cells.append((("art", key), note, lambda k=key: self._room_tap(k, tab)))
        for i, (pic, note, command) in enumerate(cells[:12]):
            x0, y0 = 452 + (i % 4) * 80, TOP + 80 + (i // 4) * 78
            card = self._wbk_box(x0, y0, x0 + 74, y0 + 74, fill="#FFF7ED", outline="#FED7AA", radius=14,
                                 shadow=False, command=command)
            kind, what = pic
            cy = y0 + (28 if note else 37)
            face = self._room_art(what, x0 + 37, cy, box=40) if kind == "art" else self._place_emoji(what, x0 + 37, cy, 32)
            if face:
                self._wbk_tagged(face, card)
            if note:
                self._wbk_tagged(self._overlay_text(x0 + 37, y0 + 60, note, 9, bold=True,
                                                    fill="#059669" if note == "On" else "#B45309"), card)

    _ROOM_ART = {}

    def _room_art(self, key, x, y, box=None, width=None, edge="center"):
        """A room drawing (UI/room/<key>.png): fitted inside a `box`, or `width`
        wide with its `edge` ("bottom", "center", "top") at y. Falls back to the emoji."""
        import os
        from PIL import Image, ImageTk
        art = self._ROOM_ART.get(key)
        if art is None:
            try:
                art = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "UI", "room", f"{key}.png"))
                art = self._ROOM_ART[key] = art.convert("RGBA")
            except OSError:
                return self._place_emoji(games.ROOM_ITEMS[key][0], x, y, int(box or width))
        scale = (width / art.width) if width else box / max(art.size)
        img = art.resize((max(1, round(art.width * scale)), max(1, round(art.height * scale))), Image.LANCZOS)
        photo = ImageTk.PhotoImage(img)
        self._overlay_photos.append(photo)
        cy = {"bottom": y - img.height / 2, "top": y + img.height / 2}.get(edge, y)
        return self.canvas.create_image(x, cy, image=photo, tags=self.OVERLAY_TAG)

    def _room_tap(self, key, tab):
        profile = _profile()
        uid = profile.get("user_id")
        coins = kg_games.game_summary(uid)["coins"]
        book, out = games.room_tap(kg_games.tricky_book(uid), key, coins, date.today().isoformat(),
                                   profile.get("name", "") if random.random() < 0.4 else "")
        if out["ok"]:
            kg_games.save_tricky(uid, book)
        kg_games._say([(out["line"], "excited" if out["ok"] else "gentle")])
        self.show_room(tab, out["line"])
        if out["ok"]:
            self._wbk_cheer(227, 250, count=14, reach=120)

    def _room_stick(self, sticker):
        uid = _profile().get("user_id")
        kg_games.save_tricky(uid, games.room_stick(kg_games.tricky_book(uid), sticker))
        self.show_room("stickers", "Pretty! Tap a sticker on the wall to take it down.")

    def _room_unstick(self, spot):
        uid = _profile().get("user_id")
        kg_games.save_tricky(uid, games.room_unstick(kg_games.tricky_book(uid), spot))
        self.show_room("stickers")

    # ----- the greeting when Liza opens -----
    def greet_by_time(self, profile):
        uid = profile.get("user_id")
        book, lines = games.friend_greeting(profile.get("name"), datetime.now(), profile.get("class"),
                                            kg_games.tricky_book(uid), friend_memory.event_near(friend_memory.load(uid)))
        kg_games.save_tricky(uid, book)
        said = " ".join(line for line, _tone in lines)
        print(f"[GREET] {said}", flush=True)
        kg_games._say(lines)
        if not profiles.is_kindergarten(profile.get("class")):
            self.set_transcript(said, "liza")
            state.just_greeted = said
