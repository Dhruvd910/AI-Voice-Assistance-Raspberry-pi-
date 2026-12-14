"""The 3D Explorer's joins to Liza -- every one of them is in this file.

Four hooks in Liza call in here (search for `holo_bridge`):

  assistant.ai_loop   try_command(text)      voice commands, before the LLM
                      after_reply(text)      a "Visualize in 3D" button for the question
  actions.set_offers  keep_offer(offers)     the button survives her own offers
  actions.run_offer   run_offer(offer)       the button was tapped
  actions.on_board_line  board_line()        what the LLM is told is on screen

Set HOLO_ENABLED=0 in .env and every one of them does nothing.

Imports of Liza's modules happen inside functions: holo stays importable,
and testable, on its own.
"""

import json
import os
import re
import threading

from . import catalog, schemas
from .controller import explorer

KIND = "holo"


def enabled():
    return os.getenv("HOLO_ENABLED", "1") != "0"


_wired = False
_pending = {"offer": None}
_lang = {"value": "en"}


def _wire():
    """Connect the explorer to Liza's voice and LLM, once."""
    global _wired
    if _wired:
        return explorer()
    ex = explorer()
    ex.speak_fn = _speak
    ex.ask_fn = _ask
    ex.on_close = _closed
    ex.liza_fn = liza_action
    threading.Thread(target=_watch_liza, daemon=True, name="holo-liza").start()
    # Liza going away takes the explorer window with her.
    import atexit
    atexit.register(lambda: ex.close("Liza is exiting"))
    _wired = True
    return ex


def _speak(text):
    try:
        from state import audio_queue
        audio_queue.put(text)
        audio_queue.put("[END_OF_RESPONSE]")
    except Exception as exc:
        print(f"[HOLO] Could not speak: {exc}", flush=True)
    if not _has_screen():
        # With Liza's screen up, her own caption follower puts every spoken
        # line in the transcript and _watch_liza forwards it; only headless
        # runs need it sent here.
        explorer().say_in_viewer(text)


# ---------------------------------------------------------------- talking to her
# The viewer covers Liza's own screen -- her Speak button, tap-to-talk, and the
# red "Stop talking" pill. So the viewer gets one button that does both, and a
# caption line with what was heard and what she says.
def _has_screen():
    try:
        import state
        return getattr(state.ui_instance, "root", None) is not None
    except Exception:
        return False


def liza_status():
    """What the viewer's Liza button should show."""
    try:
        import state
        from state import audio_queue, playback_active
    except Exception:
        return {"state": "idle", "speaking": False, "asleep": False}
    ui = state.ui_instance
    speaking = playback_active.is_set() or not audio_queue.empty()
    return {"state": "speaking" if speaking else getattr(ui, "current_state", "idle"),
            "speaking": speaking, "asleep": bool(getattr(ui, "asleep", False))}


def liza_action(what):
    """From the viewer's button: "stop" her talking, or "talk" (her Speak button)."""
    try:
        import state
        from uibridge import ui_invoke
    except Exception:
        return False
    ui = state.ui_instance
    if what == "stop":
        print("[HOLO] Stop tapped in the viewer", flush=True)
        if getattr(ui, "root", None) is not None:
            ui_invoke("stop_speaking")
        else:
            import assistant
            assistant.interrupt_playback()
        return True
    if what == "talk":
        print("[HOLO] Talk tapped in the viewer", flush=True)
        ui_invoke("wake_up")
        return True
    return False


def _watch_liza():
    """Forward Liza's state and her transcript to the open viewer, on change."""
    import time
    last_status, last_line = None, None
    while True:
        time.sleep(0.15)
        ex = explorer()
        if not ex.is_open():
            last_status, last_line = None, None
            continue
        st = liza_status()
        if st != last_status:
            ex.hub.push({"type": "liza", **st})
            last_status = st
        try:
            import state
            ui = state.ui_instance
            line = (getattr(ui, "transcript", "") or "", getattr(ui, "speaker", "user"))
        except Exception:
            continue
        if line != last_line:
            # The first look only records what was already there before the
            # viewer opened; every change after it is shown.
            if last_line is not None and line[0]:
                ex.hub.push({"type": "caption", "who": "liza" if line[1] == "liza" else "you",
                             "text": schemas.clean_text(line[0], 400)})
            last_line = line


def _closed():
    """Give Liza's window the screen back. Openbox keeps a full-screen window
    above the taskbar only while it is the active one, and Chromium closing
    leaves nothing active: measured, the taskbar came back over Liza until
    she was re-asked for full screen and focused."""
    print("[HOLO] Back to the conversation", flush=True)
    try:
        import state
        from uibridge import ui_call
    except Exception:
        return
    ui = state.ui_instance
    root = getattr(ui, "root", None)
    if root is None:
        return

    def refocus():
        if getattr(ui, "_fullscreen_wanted", True):
            root.attributes("-fullscreen", False)
            root.after(80, lambda: (root.attributes("-fullscreen", True), root.lift(), root.focus_force()))
        else:
            root.lift()
            root.focus_force()
    ui_call(refocus)


def language():
    return _lang["value"]


def is_open():
    return enabled() and _wired and explorer().is_open()


def _lang_name(language):
    return {"hi": "simple Hindi (Devanagari script)", "hinglish": "Hinglish (Hindi in Roman letters mixed with English)"}.get(
        language, "simple English")


# ---------------------------------------------------------------- the AI
def _facts(manifest, comp):
    lines = [f"Model: {manifest['title']} ({manifest['visualization_type'].replace('_', ' ')}). {manifest['summary']}",
             f"Honesty note: {manifest['fidelity_note']}"]
    if comp:
        lines.append(f"Selected part: {comp['label']}. {comp['description']}"
                     + (f" Job: {comp['function']}" if comp['function'] else "")
                     + (" Facts: " + " ".join(comp["facts"]) if comp["facts"] else ""))
        if comp.get("parent_id"):
            parent = next((c for c in manifest["components"] if c["id"] == comp["parent_id"]), None)
            if parent:
                lines.append(f"It is part of: {parent['label']}.")
    names = ", ".join(c["label"] for c in manifest["components"][:30])
    if names:
        lines.append(f"Parts in this model: {names}.")
    return "\n".join(lines)


def _ask(manifest, comp, question, language):
    """Answer a question about the selected part, from the catalogue's verified
    text. The LLM gets ids and descriptions -- never the 3D file."""
    import assistant
    question = question or (f"What does the {comp['label']} do?" if comp else f"What is this {manifest['title']}?")
    messages = [
        {"role": "system", "content":
            "You are Liza, a warm tutor and friend talking to a school student who is exploring a 3D model. "
            f"Answer in {_lang_name(language)}, in two or three short spoken sentences, no lists, no markdown. "
            "Base the answer on the verified notes below. You may add well-known school-level science, "
            "but if you are not sure, say so instead of guessing. Never claim the model shows something it does not.\n\n"
            + _facts(manifest, comp)},
        {"role": "user", "content": question},
    ]
    answer = assistant.memory_completion(messages).strip()
    answer = re.sub(r"^(?:ANSWER:|EMOTION:\s*\w+)\s*", "", answer).strip()
    if answer:
        threading.Thread(target=_speak, args=(answer,), daemon=True).start()
    print(f"[HOLO] Asked about {comp['id'] if comp else manifest['model_id']}: {answer[:120]!r}", flush=True)
    return answer


def board_line():
    """ON_BOARD while the explorer is up: what is on screen, from verified metadata."""
    ex = explorer()
    m = catalog.get(ex.model_id) if ex.model_id else None
    if not m:
        return None
    st = ex.hub.state or {}
    comp = next((c for c in m["components"] if c["id"] == st.get("selected")), None)
    line = (f"the full-screen 3D Explorer showing {m['title']} "
            f"({m['visualization_type'].replace('_', ' ')}; {m['fidelity_note']})")
    group = st.get("selected") if st.get("selected") in (m.get("groups") or {}) else None
    if comp:
        line += f". They have selected the {comp['label']}: {comp['description']}"
    elif group:
        parts = [c["label"] for c in m["components"] if c["id"] in m["groups"][group]]
        line += f". They have selected the {group.replace('_', ' ')}: " + ", ".join(parts)
    if st.get("hidden"):
        line += ". Hidden: " + ", ".join(st["hidden"])
    if m["components"]:
        line += ". Its parts: " + ", ".join(c["label"] for c in m["components"][:24])
    return (line + ". The explorer covers the screen, so answer in words -- do not show_visual or "
            "hide_visual. They can say 'show me the <part>', 'hide the <part>', 'zoom in', 'start the tour' or 'close'.")


# ---------------------------------------------------------------- buttons
def offer_for(question, language="en"):
    """A "Visualize in 3D" button for the thing the question is about, or None."""
    if not enabled():
        return None
    ids = catalog.match(question)
    if len(ids) != 1:
        return None
    m = catalog.get(ids[0])
    hindi = language in ("hi", "hinglish")
    return {"kind": KIND, "payload": m["model_id"], "settings": [],
            "label": "3D में देखो" if hindi else "Visualize in 3D",
            "sub": (hindi and m["title_hi"]) or m["title"]}


def after_reply(text, language="en"):
    """End of a turn: remember the language, and put the button up if the
    question named something in the catalogue."""
    if not enabled():
        return
    _lang["value"] = language or "en"
    offer = None
    try:
        offer = offer_for(text, language)
    except Exception as exc:
        print(f"[HOLO] No 3D button ({exc})", flush=True)
    _pending["offer"] = offer
    if offer is None or is_open():
        return
    import state
    import actions
    current = list(getattr(state, "current_offers", None) or [])
    if not any(o.get("kind") == KIND for o in current):
        actions.set_offers(current)      # keep_offer puts it first
        print(f"[HOLO] Button: {offer['label']} -> {offer['payload']}", flush=True)


def keep_offer(offers):
    """actions.set_offers runs every offer list through here, so a button for
    this turn's question is not wiped by her own show/offer tags."""
    offer = _pending["offer"]
    if not enabled() or offer is None or is_open():
        return offers
    if not any(o.get("kind") == KIND for o in offers):
        return [offer] + list(offers)
    return offers


def clear_pending():
    _pending["offer"] = None


def run_offer(offer):
    """The button was tapped (or a spoken yes chose it)."""
    _pending["offer"] = None
    return open_model(offer["payload"], language=_lang["value"])


def open_model(model_id, focus=None, language="en", actions=()):
    if not enabled() or not catalog.get(model_id):
        return False
    ex = _wire()
    ok, how = ex.open(model_id, focus=focus, language=language, actions=actions)
    print(f"[HOLO] Open {model_id}: {how}", flush=True)
    if ok:
        _drop_button()
    return ok


def _drop_button():
    """The explorer is up: a "Visualize in 3D" button left on Liza's board
    would only open it a second time."""
    _pending["offer"] = None
    try:
        import state
        import actions
    except Exception:
        return
    offers = list(getattr(state, "current_offers", None) or [])
    if any(o.get("kind") == KIND for o in offers):
        actions.set_offers([o for o in offers if o.get("kind") != KIND])


def model_for(payload):
    """The catalogue model a show_visual:model3d payload names, or None.
    Only an unambiguous match: a methane molecule or a pendulum stays with
    Liza's own 3D view."""
    if not enabled():
        return None
    ids = catalog.match(payload or "")
    return ids[0] if len(ids) == 1 else None


def show_instead_of_model3d(payload):
    """Called where Liza would open her own 3D view. When the explorer has
    the thing, it opens instead -- one window, not two (2026-10-15: "show me
    the 3D model of the heart" put up her view AND the button for this one)."""
    model_id = model_for(payload)
    if not model_id:
        return False
    m = catalog.get(model_id)
    focus = catalog.find_component(m, payload) if m["components"] else None
    if focus not in {c["id"] for c in m["components"]}:
        focus = None
    return open_model(model_id, focus=focus, language=_lang["value"])


# ---------------------------------------------------------------- voice
RE_EXPLICIT = re.compile(
    r"\b(?:visuali[sz]e|visuali[sz]ation|explorer?|hologram|holographic|jarvis|interactive)\b"
    r"|\b3d (?:explorer|viewer)\b|\bin 3d explorer\b|\bthree ?d explorer\b", re.I)
# "Show me the lungs in 3D", "3D model of the eye", "open the heart model":
# a request to SEE something in 3D. Only taken when the catalogue has the
# thing; anything else (a plant cell, methane) goes on to Liza's own 3D view.
RE_WANTS_3D = re.compile(r"\b(?:3d|3 d|3-d|three d|three-d|thri d|थ्री डी)\b"
                         r"|\b(?:show|open|display|dikhao|दिखाओ)\b.*\bmodel\b", re.I)
RE_CLOSE = re.compile(r"^(?:please )?(?:close|exit|quit|stop)(?: the)?(?: 3d| model| explorer| viewer| it| this)*$"
                      r"|\bback to (?:the )?(?:chat|conversation|liza|home screen)\b|\bबंद करो\b", re.I)
RE_RESET = re.compile(r"\b(?:reset(?: the)?(?: view)?|home view|(?:back to|show) the (?:whole|complete|full|entire) (?:model|thing)|"
                      r"take me back to the (?:whole|complete|full) model|whole model)\b", re.I)
RE_ZOOM_IN = re.compile(r"\bzoom (?:in|closer)\b|\bcloser\b|\bbigger\b", re.I)
RE_ZOOM_OUT = re.compile(r"\bzoom (?:out|back)\b|\bfurther\b|\bsmaller\b", re.I)
RE_FOCUS = re.compile(r"\b(?:show me|where is|where are|focus on|zoom in on|zoom into|go to|highlight|select|point to|find|दिखाओ)\b", re.I)
RE_HIDE = re.compile(r"\b(?:hide|remove|take away|छुपाओ|हटाओ)\b", re.I)
RE_SHOW = re.compile(r"\b(?:bring back|unhide|show the)\b", re.I)
RE_ISOLATE = re.compile(r"\b(?:only|just|isolate)\b", re.I)
RE_SHOW_ALL = re.compile(r"\b(?:show (?:all|everything)|everything back|all parts)\b", re.I)
RE_LABELS = re.compile(r"\b(labels?|names)\b.*\b(on|off|show|hide)\b|\b(show|hide|turn (?:on|off))\b.*\b(labels?|names)\b", re.I)
RE_CUT = re.compile(r"\b(?:cut (?:it )?open|cut ?away|see inside|look inside|inside it|outer layer|x-?ray)\b", re.I)
RE_EXPLODE = re.compile(r"\b(?:pull (?:it )?apart|explode|take (?:it )?apart)\b", re.I)
RE_TOGETHER = re.compile(r"\b(?:put (?:it )?back together|close it up)\b", re.I)
RE_TOUR = re.compile(r"\b(?:tour|guide me|take me through|walk me through)\b", re.I)
RE_NEXT = re.compile(r"^(?:next|next one|next step|aage|आगे|continue|go on)$", re.I)
RE_PREV = re.compile(r"^(?:previous|back one|go back one|pichhe|पीछे)$", re.I)
RE_STOP_TOUR = re.compile(r"\bstop (?:the )?tour\b", re.I)
RE_ANIMATE = re.compile(r"\b(?:animate|play (?:the )?(?:animation|motion)|make it move)\b", re.I)
RE_QUESTION = re.compile(r"^(?:what|why|how|which|who|when|does|do|is|are|can|tell|explain|compare|क्या|क्यों|कैसे)\b", re.I)

ACKS = {"en": ["Okay!", "Here you go.", "Done."], "hi": ["ठीक है!", "ये लो।", "हो गया।"]}


def _ack(language, i=0):
    return ACKS["hi" if language in ("hi", "hinglish") else "en"][i % 3]


def _the(title):
    """"the Black Hole"; "the Milky Way Galaxy", not "the The ..."; and
    without the bracketed asides labels carry ("(you are here)")."""
    title = re.sub(r"\s*\([^)]*\)", "", title).strip()
    return "the " + title[4:] if title.lower().startswith("the ") else "the " + title


def _clean(text):
    return re.sub(r"[^\w\s'\-ऀ-ॿ]", " ", (text or "").lower()).strip()


def try_command(text, language="en"):
    """Handle `text` without the LLM when it is a 3D Explorer command.
    Returns the short line to say, or None to let the conversation have it."""
    if not enabled():
        return None
    _lang["value"] = language or "en"
    words = _clean(text)
    if not words:
        return None
    ex = explorer()
    open_now = is_open()

    # 1. Opening: "visualize the heart", "open the 3D explorer for the cell",
    # and, while it is up, "switch to the solar system". A part of the model
    # already open wins over another model's name ("show me the mitochondrion"
    # in the cell focuses it; it does not swap models).
    current = catalog.get(ex.model_id) if open_now and ex.model_id else None
    own_part = bool(current and current["components"] and catalog.find_component(current, words))
    switching = (open_now and not own_part
                 and re.search(r"\b(?:open|switch to|show me|let'?s see)\b", words) is not None)
    # "Can you show me Mars in 3D?" is a request, not a question about Mars.
    polite = re.sub(r"^(?:hey |ok |okay |so )?(?:liza |lisa )?(?:please |can you |could you |will you |would you "
                    r"|do you have |have you got |is there |can i see |can i have |may i see )+", "", words)
    wants_3d = (not open_now and RE_WANTS_3D.search(words) is not None
                and not RE_QUESTION.search(polite) and len(catalog.match(words)) == 1)
    if RE_EXPLICIT.search(words) or switching or wants_3d:
        ids = [i for i in catalog.match(words) if not (open_now and i == ex.model_id)]
        if len(ids) == 1:
            m = catalog.get(ids[0])
            focus = catalog.find_component(m, words) if m["components"] else None
            open_model(ids[0], focus=focus if focus in {c["id"] for c in m["components"]} else None,
                       language=language)
            title = (language in ("hi", "hinglish") and m["title_hi"]) or m["title"]
            return (f"{title} — 3D में खोल रही हूँ।" if language in ("hi", "hinglish")
                    else f"Opening {_the(title)} in 3D.")
        if len(ids) > 1:
            names = " or ".join(catalog.get(i)["title"] for i in ids[:3])
            return f"Which one would you like to see: {names}?"
        if RE_EXPLICIT.search(words) and not open_now:
            plan = plan_with_llm(text, language)
            if plan:
                open_model(plan["model_id"], focus=plan["focus_component_id"], language=language,
                           actions=plan["actions"])
                return f"Opening {_the(catalog.get(plan['model_id'])['title'])} in 3D."
            return ("I don't have a 3D model of that yet. I can explain it in words, or show you a picture."
                    if language not in ("hi", "hinglish") else
                    "उसका 3D मॉडल अभी मेरे पास नहीं है। मैं समझा सकती हूँ या तस्वीर दिखा सकती हूँ।")
    if not open_now:
        return None

    # 2. The explorer is up: commands for it.
    m = catalog.get(ex.model_id)
    if not m:
        return None
    send = ex.send
    if RE_CLOSE.search(words):
        ex.close("asked by voice")
        return "Okay, back to our chat." if language not in ("hi", "hinglish") else "ठीक है, वापस बात करते हैं।"
    comp = catalog.find_component(m, words) if m["components"] else None
    request = re.sub(r"^(?:hey |ok |okay |so )?(?:liza |lisa )?(?:please |can you |could you |will you |would you )+", "", words)
    if RE_QUESTION.search(request):
        return None       # a question about it: the LLM answers, with board_line() as context
    if RE_NEXT.match(words):
        return _ack(language) if send("guided_next") else None
    if RE_PREV.match(words):
        return _ack(language) if send("guided_prev") else None
    if RE_STOP_TOUR.search(words):
        return _ack(language) if send("guided_stop") else None
    if RE_TOUR.search(words):
        if not m["guided"]:
            return "This model has no tour yet, but you can tap any part."
        return "Let's go!" if send("guided_start") else None
    if RE_SHOW_ALL.search(words):
        return _ack(language) if send("show_all") else None
    if RE_RESET.search(words):
        return _ack(language) if send("reset_view") else None
    if RE_LABELS.search(words):
        off = re.search(r"\b(off|hide)\b", words)
        return _ack(language) if send("hide_labels" if off else "show_labels") else None
    if RE_EXPLODE.search(words):
        return _ack(language) if send("explode_on") else None
    if RE_TOGETHER.search(words):
        return _ack(language) if send("explode_off") else None
    if RE_ANIMATE.search(words):
        return _ack(language) if send("play_animation") else None
    if comp:
        # "look inside the mitochondria" with a nested model: open it.
        c = next((c for c in m["components"] if c["id"] == comp), None)
        if c and c.get("nested_model") and RE_CUT.search(words) and catalog.get(c["nested_model"]):
            open_model(c["nested_model"], language=language)
            return f"Let's go inside the {c['label']}."
        if RE_HIDE.search(words):
            return _ack(language, 2) if send("hide_component", comp) else None
        if RE_ISOLATE.search(words):
            return _ack(language, 1) if send("isolate_component", comp) else None
        if RE_SHOW.search(words) and comp in (ex.hub.state or {}).get("hidden", []):
            return _ack(language) if send("show_component", comp) else None
        if RE_FOCUS.search(words) or RE_ZOOM_IN.search(words) or len(words.split()) <= 3:
            label = c["label"] if c else comp.replace("_", " ")
            return (f"Zooming in on {_the(label)}." if language not in ("hi", "hinglish") else f"ये देखो: {label}।") \
                if send("focus_component", comp) else None
    if RE_CUT.search(words):
        if m["cutaway"]:
            return _ack(language) if send("cutaway_on") else None
        return "This model can't be opened up, but you can hide parts to see behind them."
    if RE_ZOOM_IN.search(words):
        return _ack(language) if send("zoom_in") else None
    if RE_ZOOM_OUT.search(words):
        return _ack(language) if send("zoom_out") else None
    return None


# ---------------------------------------------------------------- the LLM's plan
def plan_with_llm(question, language="en"):
    """Ask the LLM which catalogue model fits a request the alias index did
    not catch. Returns a validated plan, or None. The LLM only ever CHOOSES
    from the ids it is shown; anything else is thrown away."""
    models = catalog.load()
    listing = "\n".join(f"{mid}: {m['title']} -- {m['topic']}; parts: "
                        + ", ".join(c["id"] for c in m["components"][:20])
                        for mid, m in models.items())
    try:
        import assistant
        raw = assistant.memory_completion([
            {"role": "system", "content":
                "Pick the 3D model that best answers the student's request from this catalogue, "
                "or none. Reply with JSON only: {\"model_id\": <id or null>, \"focus_component_id\": "
                "<part id or null>, \"actions\": [\"load_model\", ...], \"language\": \"en\"|\"hi\", "
                "\"explanation\": <one short sentence>}.\n\nCatalogue:\n" + listing},
            {"role": "user", "content": question}])
    except Exception as exc:
        print(f"[HOLO] Plan request failed: {exc}", flush=True)
        return None
    match = re.search(r"\{.*\}", raw or "", re.S)
    try:
        plan = json.loads(match.group(0)) if match else None
    except ValueError:
        plan = None
    clean = schemas.validate_plan(plan, models)
    print(f"[HOLO] LLM plan for {question!r}: {plan} -> {clean}", flush=True)
    return clean
