"""Little learners' screens: tracing letters, and today's path.

The TraceScreens mixin of TutorUI (prefix _trace_ / _path_), drawn on the
workbook's paper page (kg_workbook). The website has the same two screens in
web/frontend/js/screens/trace.js, from the same rules (tracing.py, PATH below).

Tracing: a big pale letter, dotted down its middle; the child goes over it
with a finger. A moment after the finger lifts, tracing.score() judges it:
enough of the letter covered and not much ink off it earns 1-3 stars, a
cheer, and the next letter.

Today's path: five short things for a 3-6 year old, the same five every day,
each ticked off by the progress row its own screen already writes. Nothing
new is stored: done means "that kind of activity is in today's log".
"""
from datetime import date

from PIL import Image

import languages
import profiles
import store
import tracing
from kg_workbook import INK, INK_SOFT, PAPER_EDGE, _say

# (progress kind, label, picture, colour). The kinds are what each screen
# already files with _kg_note, plus "trace" from here.
PATH = [
    ("trace", "Trace a letter", "✏️", "#E11D48"),
    ("letters", "Learn letters", "\U0001F524", "#2563EB"),
    ("counting", "Count with me", "\U0001F522", "#059669"),
    ("workbook", "Workbook page", "\U0001F4D2", "#F97316"),
    ("story", "Story time", "\U0001F4D6", "#B45309"),
]

PAD = (260, 92)          # top left of the tracing square on the page
AUTO_CHECK_MS = 1300     # this long after the finger lifts, the tracing is judged


def done_today(user_id):
    """The PATH kinds already in today's progress log."""
    try:
        kinds = store.daily_activity(user_id, days=1).get(date.today(), {})
    except Exception as exc:
        print(f"[PATH] Could not read today's progress ({exc}).", flush=True)
        kinds = {}
    return {kind for kind, *_ in PATH if kinds.get(kind)}


class TraceScreens:
    # ----- tracing -----
    def show_trace(self, key="en", index=0):
        profile = profiles.active_profile() or {}
        self._trace_sets = tracing.sets(languages.code_of(profile))
        keys = [k for k, *_ in self._trace_sets]
        key = key if key in keys else "en"
        letters = dict((k, l) for k, _label, l in self._trace_sets)[key]
        index %= len(letters)
        char = letters[index]
        mask = tracing.guide(char, key)
        self._trace = {"key": key, "index": index, "char": char, "strokes": [],
                       "targets": tracing.targets(mask), "mask": mask,
                       "nudged": False, "check": None, "done": False}
        self._draw_trace()
        if key == "en":
            _say([(f"Let's trace the letter {char}!", "excited"),
                  ("Go over the grey letter with your finger.", "curious")])
        elif key == "num":
            _say([(f"Let's trace the number {char}!", "excited")])
        else:
            _say([(f"{char}", "excited"), ("Go over it with your finger.", "curious")])

    def _trace_guide_image(self):
        """The pale letter with a grey outline, on white."""
        from PIL import ImageFilter
        state = self._trace
        box = tracing.BOX
        image = Image.new("RGBA", (box, box), (255, 255, 255, 255))
        image.paste((226, 232, 240, 255), (0, 0), state["mask"])
        edge = state["mask"].filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
        image.paste((148, 163, 184, 255), (0, 0), edge)
        return image

    def _draw_trace(self):
        state = self._trace
        self._wbk_page("kg_trace", "Trace it!", "Go over the grey letter with your finger",
                       accent="#E11D48", badge="✏️")
        tag = self.OVERLAY_TAG
        # Which letters: one card per set down the left.
        for i, (key, label, _letters) in enumerate(self._trace_sets):
            y0 = 100 + i * 74
            chosen = key == state["key"]
            self._wbk_box(40, y0, 210, y0 + 62, fill="#E11D48" if chosen else "#FFFFFF",
                          outline="#E11D48", radius=16,
                          command=lambda k=key: self.show_trace(k))
            self._overlay_text(125, y0 + 31, label, 15, bold=True,
                               fill="#FFFFFF" if chosen else INK)
        # The square to trace in.
        x0, y0 = PAD
        box = tracing.BOX
        self._round_rect(x0 - 8, y0 - 8, x0 + box + 8, y0 + box + 8, 18,
                         fill="#FFFFFF", outline=PAPER_EDGE, width=3, tags=tag)
        self._place_overlay_asset(self._trace_guide_image(), x0, y0, "tracepad")
        self.canvas.tag_bind("tracepad", "<ButtonPress-1>", self._trace_press)
        self.canvas.tag_bind("tracepad", "<B1-Motion>", self._trace_move)
        self.canvas.tag_bind("tracepad", "<ButtonRelease-1>", self._trace_release)
        for stroke in state["strokes"]:
            self._trace_line(stroke)
        # Stars, and which letter of how many.
        letters = dict((k, l) for k, _label, l in self._trace_sets)[state["key"]]
        self._overlay_text(660, 112, f"{state['index'] + 1} of {len(letters)}", 11,
                           fill=INK_SOFT)
        self._trace_stars(state.get("stars", 0))
        self._wbk_box(600, 290, 720, 340, fill="#FFFFFF", outline="#CBD5E1", radius=25,
                      command=self._trace_clear)
        self._overlay_text(660, 315, "Clear", 13, bold=True, fill=INK)
        self._kg_class_button(self.KG_ROW_3[0], "Back", self._trace_back, arrow="left")
        self._kg_class_button(self.KG_ROW_3[1], "Say it again",
                              lambda: self.show_trace(state["key"], state["index"]),
                              primary=True)
        self._kg_class_button(self.KG_ROW_3[2], "Next", self._trace_next, arrow="right")

    def _trace_stars(self, stars):
        for i in range(3):
            cx = 620 + i * 40
            self._overlay_text(cx, 200, "★" if i < stars else "☆", 30, bold=True,
                               fill="#F59E0B" if i < stars else "#CBD5E1")

    def _trace_line(self, stroke):
        x0, y0 = PAD
        if len(stroke) == 1:
            x, y = stroke[0]
            return self.canvas.create_oval(x0 + x - 11, y0 + y - 11, x0 + x + 11, y0 + y + 11,
                                           fill="#E11D48", outline="",
                                           tags=(self.OVERLAY_TAG, "tracepad"))
        flat = [v for x, y in stroke for v in (x0 + x, y0 + y)]
        return self.canvas.create_line(*flat, fill="#E11D48", width=22, capstyle="round",
                                       joinstyle="round", smooth=True,
                                       tags=(self.OVERLAY_TAG, "tracepad"))

    def _trace_point(self, event):
        x0, y0 = PAD
        box = tracing.BOX
        return (min(box, max(0, event.x - x0)), min(box, max(0, event.y - y0)))

    def _trace_press(self, event):
        state = getattr(self, "_trace", None)
        if not state or state["done"] or self.overlay != "kg_trace":
            return
        if state["check"]:
            self.root.after_cancel(state["check"])
            state["check"] = None
        state["strokes"].append([self._trace_point(event)])
        state["item"] = self._trace_line(state["strokes"][-1])

    def _trace_move(self, event):
        state = getattr(self, "_trace", None)
        if not state or state["done"] or not state["strokes"] or self.overlay != "kg_trace":
            return
        stroke = state["strokes"][-1]
        point = self._trace_point(event)
        if abs(point[0] - stroke[-1][0]) + abs(point[1] - stroke[-1][1]) < 3:
            return
        stroke.append(point)
        self.canvas.delete(state["item"])
        state["item"] = self._trace_line(stroke)

    def _trace_release(self, _event):
        state = getattr(self, "_trace", None)
        if not state or state["done"]:
            return
        state["check"] = self.root.after(AUTO_CHECK_MS, self._trace_check)

    def _trace_check(self):
        state = getattr(self, "_trace", None)
        if not state or self.overlay != "kg_trace":
            return
        state["check"] = None
        result = tracing.score(state["targets"], state["strokes"])
        print(f"[TRACE] {state['char']}: {result}", flush=True)
        if result["stars"]:
            state["done"], state["stars"] = True, result["stars"]
            self._trace_stars(result["stars"])
            self._wbk_cheer(PAD[0] + tracing.BOX // 2, PAD[1] + tracing.BOX // 2, count=16, reach=140)
            self._kg_note("trace", f"{state['key']}:{state['char']}", score=result["stars"],
                          out_of=3, once=False)
            _say([("Wonderful!" if result["stars"] == 3 else "Well done!", "excited")])
            self._wbk_after_speaking(self._trace_next, settle_ms=1200)
        elif result["stray"] > tracing.PASS_STRAY and result["cover"] > 0.5:
            _say([("Stay on the grey letter. Let's try again!", "gentle")])
            self._trace_clear()
        elif result["cover"] > 0.3 and not state["nudged"]:
            state["nudged"] = True
            _say([("Almost! Go over the rest of the grey.", "encouraging")])

    def _trace_clear(self):
        state = self._trace
        state["strokes"], state["done"], state["stars"] = [], False, 0
        self._draw_trace()

    def _trace_next(self):
        state = self._trace
        self.show_trace(state["key"], state["index"] + 1)

    def _trace_back(self):
        back = getattr(self, "_trace_return", None) or self.show_kg_workbook
        back()

    # ----- today's path -----
    def show_kg_path(self):
        profile = profiles.active_profile() or {}
        done = done_today(profile.get("user_id"))
        self._wbk_page("kg_path", "Today's path",
                       f"{len(done)} of {len(PATH)} done today", accent="#F59E0B",
                       badge="⭐")
        tag = self.OVERLAY_TAG
        spots = [(110, 288), (250, 160), (400, 278), (550, 150), (690, 268)]
        self.canvas.create_line(*[v for spot in spots for v in spot], fill="#FDE68A", width=26,
                                capstyle="round", joinstyle="round", smooth=True, tags=tag)
        upcoming = next((i for i, (kind, *_) in enumerate(PATH) if kind not in done), None)
        for i, ((kind, label, picture, colour), (cx, cy)) in enumerate(zip(PATH, spots)):
            finished = kind in done
            if i == upcoming:
                self.canvas.create_oval(cx - 60, cy - 60, cx + 60, cy + 60, outline=colour,
                                        width=5, dash=(8, 6), tags=tag)
            box = self._wbk_box(cx - 50, cy - 50, cx + 50, cy + 50,
                                fill=colour if not finished else "#FFFFFF",
                                outline=colour, radius=50,
                                command=lambda k=kind: self._path_open(k))
            item = self._place_emoji(picture, cx, cy - 6, 40)
            self._wbk_tagged(item, box)
            self._wbk_text(cx, cy + 66, label, 11, fill=INK)
            if finished:
                star = self._overlay_text(cx + 38, cy - 38, "★", 26, bold=True,
                                          fill="#F59E0B")
                self._wbk_tagged(star, box)
        self._kg_class_button(self.KG_ROW_3[0], "Back", self.show_kg_home, arrow="left")
        if upcoming is None:
            self._wbk_cheer(400, 230, count=24, reach=200)
            _say([("You finished today's path! Five stars!", "excited")])
        else:
            nxt = PATH[upcoming]
            self._kg_class_button(self.KG_ROW_3[2], "Start", lambda: self._path_open(nxt[0]),
                                  primary=True, arrow="right")
            _say([("Here is today's path!", "excited"),
                  (f"Next: {nxt[1].lower()}." if done else "Let's start!", "curious")])

    def _path_open(self, kind):
        self._trace_return = self.show_kg_path
        {"trace": lambda: self.show_trace("en", date.today().toordinal() % 26),
         "letters": lambda: self.show_kg_alphabet("en"),
         "counting": self.show_kg_counting,
         "workbook": self.show_kg_workbook,
         "story": self.show_kg_story_picker}[kind]()
