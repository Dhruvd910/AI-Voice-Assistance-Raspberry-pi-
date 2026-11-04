"""The progress dashboard: one screen per student, drawn as pictures.

The old progress screen was five numbers and a list. This one shows the same
log as charts a parent can read at a glance and a child can point at:

  * a strip of headline numbers -- streak, things done, days active, best day;
  * the last fourteen days as stacked bars, one colour per kind of activity;
  * a donut of what the student spends their time on;
  * rings that fill towards a goal for each kind (26 letters, 16 stories...);
  * for a KG child the A-to-Z they have practised, lit letter by letter, and
    for an older student a five-week calendar, darker on busier days.

Every student on the device has one: the chips at the top right switch between
them without changing who is logged in, so a parent can look at both children
from either profile.

Same rules as the screen it replaces -- nothing is a percentage, nothing is
red, and a story never carries a mark. Everything is drawn on the Tk canvas
with plain shapes, so it costs nothing on the Pi and needs no chart library.

DashboardScreens is a mixin TutorUI inherits, like kg_workbook's; its methods
are prefixed _dash_ so they cannot collide with TutorUI's own.
"""

import math
from datetime import date, datetime, timedelta

import kg_content
import profiles
import store

INK = "#1E293B"
INK_SOFT = "#64748B"
CARD = "#FFFFFF"
CARD_EDGE = "#E2E8F0"
TRACK = "#EEF2F7"
ACCENT = "#4F46E5"

# How far each ring has to go: what "all of it" means for each kind. The
# letters and stories are the real size of the set; the rest are goals that a
# term's steady use reaches, so a ring is not stuck at a sliver for months.
GOALS = {
    # English and Hindi together: the log does not keep them apart, and the
    # A-to-Z card beside the rings shows the English ones on their own.
    "letters":  ("Letters",   26 + len(kg_content.HINDI_ALPHABET)),
    "spelling": ("Words",     30),
    "story":    ("Stories",   len(kg_content.STORIES)
                 + len(kg_content.HINDI_STORIES)),
    "workbook": ("Workbook",  10),
    "counting": ("Counting",  5),
    "order":    ("ABC order", 5),
    "test":     ("Tests",     10),
    "lesson":   ("Topics",    20),
    "retell":   ("Re-tells",  10),
}
KG_RINGS = ["letters", "spelling", "story", "workbook"]
SCHOOL_RINGS = ["lesson", "retell", "test", "story"]

DAY_LETTERS = "MTWTFSS"


def streak(days_done, today=None):
    """Days in a row with something done, ending today -- or ending
    yesterday, so a streak is not "broken" at breakfast before today's work."""
    today = today or date.today()
    day = today if today in days_done else today - timedelta(days=1)
    count = 0
    while day in days_done:
        count += 1
        day -= timedelta(days=1)
    return count


class DashboardScreens:
    """The dashboard, mixed into TutorUI."""

    # ----- the screen -----
    def show_dashboard(self, user_id=None):
        people = [p for p in profiles.list_profiles() if p.get("user_id")]
        active = profiles.active_profile() or {}
        user_id = user_id or active.get("user_id") or (
            people[0]["user_id"] if people else None)
        person = next((p for p in people if p["user_id"] == user_id), active)
        name = person.get("name") or "Student"
        kg = profiles.is_kindergarten(person.get("class"))
        try:
            totals = store.progress_totals(user_id) if user_id else []
            daily = store.daily_activity(user_id, 35) if user_id else {}
            letters = (store.progress_topics(user_id, "letters", 200)
                       if user_id and kg else [])
        except Exception as exc:
            print(f"[DASHBOARD] Could not read the log ({exc}).", flush=True)
            totals, daily, letters = [], {}, []
        self._dash_user = user_id

        self._overlay_screen("dashboard", "", backdrop=("KG Activity",
                                                        "Glass_BG.png"),
                             backdrop_at=(19, 20))
        self._overlay_text(44, 44, f"{name}'s dashboard", 18, bold=True,
                           fill=INK, anchor="w")
        self._overlay_text(44, 68, "Kindergarten" if kg else
                           f"Class {person.get('class') or ''}".strip(), 9,
                           fill=INK_SOFT, anchor="w")
        self._dash_people(people, user_id)
        self._dash_headlines(totals, daily)
        self._dash_week_bars(daily, totals)
        self._dash_donut(totals)
        self._dash_rings(totals, kg)
        if kg:
            self._dash_letters(letters)
        else:
            self._dash_calendar(daily)

        self._overlay_button(470, 428, 620, 462, "Recent activity",
                             lambda: self.show_progress_list(user_id),
                             fill="#E6E9F5", text_colour=INK, size=10)
        self._overlay_button(632, 428, 766, 462, "Done", self.dismiss_overlay,
                             fill=ACCENT, size=11)

    # ----- pieces -----
    def _dash_card(self, x0, y0, x1, y1, title):
        self._round_rect(x0 + 1, y0 + 3, x1 + 1, y1 + 3, 14, fill="#D9DEEA",
                         outline="", tags=self.OVERLAY_TAG)
        self._round_rect(x0, y0, x1, y1, 14, fill=CARD, outline=CARD_EDGE,
                         tags=self.OVERLAY_TAG)
        self._overlay_text(x0 + 14, y0 + 15, title, 9, bold=True,
                           fill=INK_SOFT, anchor="w")

    def _dash_kind(self, kind):
        return self.KG_PROGRESS_KINDS.get(kind, (kind.title(), "#64748B"))

    def _dash_people(self, people, current):
        """A chip per student, top right. Tapping one shows theirs."""
        if len(people) < 2:
            return
        shown = people[:5]
        width, gap = 86, 6
        x = 766 - len(shown) * width - (len(shown) - 1) * gap
        for p in shown:
            mine = p["user_id"] == current
            label = (p.get("name") or "?")[:9]
            self._overlay_button(x, 34, x + width, 62, label,
                                 (None if mine else
                                  (lambda u=p["user_id"]:
                                   self.show_dashboard(u))),
                                 fill=ACCENT if mine else "#E6E9F5",
                                 text_colour="#FFFFFF" if mine else INK,
                                 radius=14, size=9)
            x += width + gap

    def _dash_headlines(self, totals, daily):
        days_done = {d for d, kinds in daily.items() if sum(kinds.values())}
        best = max((sum(k.values()) for k in daily.values()), default=0)
        total = sum(int(r.get("times") or 0) for r in totals)
        run = streak(days_done)
        tiles = [
            ("\U0001F525", str(run), "day streak" if run == 1 else "days in a row",
             "#F97316"),
            ("⭐", str(total), "things done", "#EAB308"),
            ("\U0001F4C5", str(len(days_done)), "days active (5 wks)",
             "#0EA5E9"),
            ("\U0001F3C6", str(best), "on the best day", "#22C55E"),
        ]
        width, gap = 176, 9
        x = 30
        for emoji, number, label, colour in tiles:
            self._round_rect(x, 80, x + width, 120, 12, fill=CARD,
                             outline=CARD_EDGE, tags=self.OVERLAY_TAG)
            self.canvas.create_oval(x + 8, 86, x + 36, 114, fill=colour,
                                    outline="", tags=self.OVERLAY_TAG)
            if self._place_emoji(emoji, x + 22, 100, 18) is None:
                self.canvas.create_oval(x + 16, 94, x + 28, 106, fill="#FFFFFF",
                                        outline="", tags=self.OVERLAY_TAG)
            self._overlay_text(x + 46, 100, number, 16, bold=True, fill=INK,
                               anchor="w")
            self._overlay_text(x + 54 + 11 * len(number), 101, label, 8,
                               fill=INK_SOFT, anchor="w")
            x += width + gap

    def _dash_week_bars(self, daily, totals=()):
        """The last fourteen days, one stacked bar each."""
        x0, y0, x1, y1 = 30, 130, 402, 284
        self._dash_card(x0, y0, x1, y1, "LAST 14 DAYS")
        today = date.today()
        days = [today - timedelta(days=13 - i) for i in range(14)]
        counts = [daily.get(d, {}) for d in days]
        peak = max((sum(c.values()) for c in counts), default=0)
        base, top = y1 - 26, y0 + 34
        if not peak:
            last = self._dash_last_seen(totals)
            self._overlay_text((x0 + x1) / 2, (top + base) / 2 - 8,
                               "Nothing in the last two weeks", 10,
                               fill=INK_SOFT)
            self._overlay_text((x0 + x1) / 2, (top + base) / 2 + 12,
                               f"Last time: {last}" if last else
                               "Pick an activity to get started!", 9,
                               bold=True, fill=ACCENT)
        scale = (base - top) / max(peak, 1)
        slot = (x1 - x0 - 40) / 14
        # A faint line at the top value, so the bars have a ruler.
        if peak:
            self.canvas.create_line(x0 + 30, top, x1 - 10, top, fill=TRACK,
                                    dash=(3, 3), tags=self.OVERLAY_TAG)
            self._overlay_text(x0 + 24, top, str(peak), 7, fill=INK_SOFT,
                               anchor="e")
        self.canvas.create_line(x0 + 30, base, x1 - 10, base, fill=CARD_EDGE,
                                tags=self.OVERLAY_TAG)
        for i, (day, kinds) in enumerate(zip(days, counts)):
            cx = x0 + 36 + slot * i + slot / 2
            bw = slot * 0.62
            y = base
            for kind, n in sorted(kinds.items()):
                h = n * scale
                colour = self._dash_kind(kind)[1]
                self.canvas.create_rectangle(cx - bw / 2, y - h, cx + bw / 2,
                                             y, fill=colour, outline="",
                                             tags=self.OVERLAY_TAG)
                y -= h
            if not kinds:
                self.canvas.create_oval(cx - 2, base - 4, cx + 2, base,
                                        fill=CARD_EDGE, outline="",
                                        tags=self.OVERLAY_TAG)
            is_today = day == today
            self._overlay_text(cx, base + 12, "●" if is_today
                               else DAY_LETTERS[day.weekday()], 7,
                               bold=is_today,
                               fill=ACCENT if is_today else INK_SOFT)

    def _dash_last_seen(self, totals):
        """The date of the newest activity, as "19 Oct", or ""."""
        newest = None
        for row in totals:
            value = row.get("last_seen")
            if isinstance(value, str) and value:
                try:
                    value = datetime.fromisoformat(value)
                except ValueError:
                    continue
            if isinstance(value, datetime):
                if value.tzinfo is not None:
                    value = value.astimezone()
                if newest is None or value.replace(tzinfo=None) > newest:
                    newest = value.replace(tzinfo=None)
        return newest.strftime("%d %b").lstrip("0") if newest else ""

    def _dash_donut(self, totals):
        """Share of everything done, by kind, with a legend."""
        x0, y0, x1, y1 = 414, 130, 770, 284
        self._dash_card(x0, y0, x1, y1, "WHAT YOU DO MOST")
        rows = [r for r in totals if r.get("times")]
        total = sum(int(r["times"]) for r in rows)
        cx, cy, r = x0 + 82, y0 + 88, 56
        if not total:
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                    outline=TRACK, width=18,
                                    tags=self.OVERLAY_TAG)
            self._overlay_text(cx, cy, "0", 16, bold=True, fill=INK_SOFT)
            self._overlay_text(x0 + 240, cy, "Start an activity\nand it shows here",
                               9, fill=INK_SOFT)
            return
        rows.sort(key=lambda r: -int(r["times"]))
        start = 90.0
        for row in rows:
            extent = 360.0 * int(row["times"]) / total
            colour = self._dash_kind(row["kind"])[1]
            if extent >= 359.9:
                self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                        fill=colour, outline="",
                                        tags=self.OVERLAY_TAG)
            else:
                self.canvas.create_arc(cx - r, cy - r, cx + r, cy + r,
                                       start=start, extent=-extent,
                                       fill=colour, outline="#FFFFFF", width=2,
                                       style="pieslice", tags=self.OVERLAY_TAG)
            start -= extent
        hole = r * 0.58
        self.canvas.create_oval(cx - hole, cy - hole, cx + hole, cy + hole,
                                fill=CARD, outline="", tags=self.OVERLAY_TAG)
        self._overlay_text(cx, cy - 6, str(total), 15, bold=True, fill=INK)
        self._overlay_text(cx, cy + 12, "in all", 7, fill=INK_SOFT)
        # The legend: the five biggest, everything else as "Other".
        legend = rows[:5]
        other = sum(int(r["times"]) for r in rows[5:])
        lx, ly = x0 + 166, y0 + 40
        for row in legend:
            label, colour = self._dash_kind(row["kind"])
            self._round_rect(lx, ly - 6, lx + 12, ly + 6, 4, fill=colour,
                             outline="", tags=self.OVERLAY_TAG)
            self._overlay_text(lx + 20, ly, label, 9, fill=INK, anchor="w")
            self._overlay_text(x1 - 14, ly, str(row["times"]), 9, bold=True,
                               fill=INK, anchor="e")
            ly += 21
        if other:
            self._overlay_text(lx + 20, ly, "Other", 9, fill=INK_SOFT,
                               anchor="w")
            self._overlay_text(x1 - 14, ly, str(other), 9, fill=INK_SOFT,
                               anchor="e")

    def _dash_rings(self, totals, kg):
        """Four rings, each filling towards its goal."""
        x0, y0, x1, y1 = 30, 294, 402, 420
        self._dash_card(x0, y0, x1, y1, "GOALS")
        by_kind = {r["kind"]: r for r in totals}
        # The student's own busiest kinds first, then the usual ones for
        # their age to fill the row, so a new student still sees what to aim
        # for rather than an empty card.
        order = [r["kind"] for r in sorted(totals,
                                           key=lambda r: -int(r["times"] or 0))
                 if r["kind"] in GOALS]
        for kind in (KG_RINGS if kg else SCHOOL_RINGS):
            if kind not in order:
                order.append(kind)
        slot = (x1 - x0 - 16) / 4
        for i, kind in enumerate(order[:4]):
            label, goal = GOALS[kind]
            row = by_kind.get(kind) or {}
            have = int((row.get("times") if kind == "test"
                        else row.get("different")) or 0)
            colour = self._dash_kind(kind)[1]
            cx = x0 + 8 + slot * i + slot / 2
            cy = y0 + 64
            r = 30
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                    outline=TRACK, width=9,
                                    tags=self.OVERLAY_TAG)
            share = min(1.0, have / goal) if goal else 0
            if share >= 0.999:
                self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                        outline=colour, width=9,
                                        tags=self.OVERLAY_TAG)
            elif share > 0:
                self.canvas.create_arc(cx - r, cy - r, cx + r, cy + r,
                                       start=90, extent=-360 * share,
                                       style="arc", outline=colour, width=9,
                                       tags=self.OVERLAY_TAG)
            self._overlay_text(cx, cy, str(have), 13, bold=True, fill=INK)
            self._overlay_text(cx, cy + 44, label, 9, bold=True, fill=INK)
            self._overlay_text(cx, cy + 58, f"of {goal}" if share < 1
                               else "all done!", 7,
                               fill=INK_SOFT if share < 1 else colour)

    def _dash_letters(self, letters):
        """A to Z, lit for every letter practised; brighter the more often."""
        x0, y0, x1, y1 = 414, 294, 770, 420
        self._dash_card(x0, y0, x1, y1, "MY A TO Z")
        times = {}
        for row in letters:
            topic = (row.get("topic") or "").strip()
            if len(topic) == 1 and topic.isascii() and topic.isalpha():
                times[topic.upper()] = times.get(topic.upper(), 0) + int(
                    row.get("times") or 1)
        done = len(times)
        self._overlay_text(x1 - 14, y0 + 15, f"{done} of 26", 9, bold=True,
                           fill=ACCENT, anchor="e")
        size, gap = 22, 4
        for i, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            col, row = i % 13, i // 13
            x = x0 + 14 + col * (size + gap)
            y = y0 + 36 + row * (size + 14)
            n = times.get(letter, 0)
            fill = ("#F1F5F9" if not n else "#A5B4FC" if n == 1 else
                    "#818CF8" if n < 4 else ACCENT)
            self._round_rect(x, y, x + size, y + size + 6, 6, fill=fill,
                             outline="", tags=self.OVERLAY_TAG)
            self._overlay_text(x + size / 2, y + (size + 6) / 2, letter, 10,
                               bold=True,
                               fill="#FFFFFF" if n > 1 else
                               (INK if n else "#94A3B8"))
        self._dash_scale(x0 + 14, y1 - 16, ["#F1F5F9", "#A5B4FC", "#818CF8",
                                            ACCENT], "not yet", "lots")

    def _dash_calendar(self, daily):
        """Five weeks, Monday to Sunday, darker on busier days."""
        x0, y0, x1, y1 = 414, 294, 770, 420
        self._dash_card(x0, y0, x1, y1, "LAST 5 WEEKS")
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        first = monday - timedelta(weeks=4)
        size, gap = 13, 3
        gx = x0 + 60
        for d, letter in enumerate(DAY_LETTERS):
            self._overlay_text(gx + d * (size + gap) + size / 2, y0 + 32,
                               letter, 7, fill=INK_SOFT)
        for week in range(5):
            y = y0 + 40 + week * (size + gap)
            start = first + timedelta(weeks=week)
            self._overlay_text(gx - 8, y + size / 2, start.strftime("%d %b"),
                               7, fill=INK_SOFT, anchor="e")
            for d in range(7):
                day = start + timedelta(days=d)
                n = sum(daily.get(day, {}).values())
                if day > today:
                    fill = ""
                elif not n:
                    fill = "#F1F5F9"
                else:
                    fill = ("#BBF7D0" if n == 1 else "#4ADE80" if n < 4
                            else "#16A34A")
                x = gx + d * (size + gap)
                self._round_rect(x, y, x + size, y + size, 4, fill=fill,
                                 outline=ACCENT if day == today else "",
                                 width=2, tags=self.OVERLAY_TAG)
        # The busiest kinds this month, beside the grid.
        month = {}
        for day, kinds in daily.items():
            for kind, n in kinds.items():
                month[kind] = month.get(kind, 0) + n
        tx = gx + 7 * (size + gap) + 18
        ty = y0 + 42
        if not month:
            self._overlay_text(tx, ty + 30, "Nothing yet", 9, fill=INK_SOFT,
                               anchor="w")
        for kind, n in sorted(month.items(), key=lambda kv: -kv[1])[:4]:
            label, colour = self._dash_kind(kind)
            self.canvas.create_oval(tx, ty - 4, tx + 8, ty + 4, fill=colour,
                                    outline="", tags=self.OVERLAY_TAG)
            self._overlay_text(tx + 14, ty, f"{label}: {n}", 8, fill=INK,
                               anchor="w", width=x1 - tx - 30, max_lines=1,
                               justify="left")
            ty += 19
        self._dash_scale(tx, y1 - 16, ["#F1F5F9", "#BBF7D0", "#4ADE80",
                                       "#16A34A"], "quiet", "busy")

    def _dash_scale(self, x, y, colours, low, high):
        self._overlay_text(x, y, low, 7, fill=INK_SOFT, anchor="w")
        x += 8 + 5 * len(low)
        for colour in colours:
            self._round_rect(x, y - 5, x + 10, y + 5, 3, fill=colour,
                             outline="", tags=self.OVERLAY_TAG)
            x += 13
        self._overlay_text(x + 4, y, high, 7, fill=INK_SOFT, anchor="w")
