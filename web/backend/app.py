"""Liza on the web: the API the browser talks to.

    uvicorn app:app --host 0.0.0.0 --port 8080        (from web/backend)

Endpoints (all JSON unless noted):
  GET    /api/health
  GET    /api/profiles?own=id1,id2      demo profiles + the ones this browser made
  POST   /api/profiles                  {name, class, board}
  PATCH  /api/profiles/{id}             {name, class, board}   (not demo ones)
  DELETE /api/profiles/{id}                                      (not demo ones)
  GET    /api/profiles/{id}/history     the Chat screen
  DELETE /api/profiles/{id}/history
  GET    /api/profiles/{id}/progress    My progress
  POST   /api/progress                  {profile_id, kind, topic, detail, score, out_of}
  POST   /api/turn                      form: profile_id, mode, text | audio  -> NDJSON stream
  POST   /api/transcribe                form: audio [, language]  -> {text, language}
  POST   /api/tts                       {text, language}  -> audio/mpeg
  GET    /api/weather
  GET    /api/kg                        alphabets, numbers, spelling words, stories

The browser files in web/frontend are served too, so one process is the whole
site while developing; on Firebase Hosting they are served from there instead.
"""
import asyncio
import json
import os
import random
import threading
import time

from datetime import datetime

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import board as board_kit
import brain
import db
import auth
import explorer
import model3d
import google_signin
import phone_auth
import geolab
import kgdata
import learning
import liza as liza_kit
import limits
import settings
import voice
from liza import kg_content, prompts

app = FastAPI(title="Liza web", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS or ["*"],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
app.include_router(phone_auth.router)
app.include_router(google_signin.router)


@app.middleware("http")
async def _revalidate_site_files(request, call_next):
    # Browsers otherwise keep using an old app.js after an update; no-cache
    # still lets them reuse it, but only after asking whether it changed.
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


@app.exception_handler(limits.Limited)
def _limited(_request, exc):
    return JSONResponse({"error": str(exc)}, status_code=429,
                        headers={"Retry-After": str(exc.retry_after)})


def _cleanup_loop():
    while True:
        time.sleep(3600)
        try:
            db.cleanup()
        except Exception as exc:
            print(f"[DB] Cleanup failed ({exc}).", flush=True)


@app.on_event("startup")
def _startup():
    # Not fatal: on Vercel a database hiccup at a cold start must not take
    # the whole backend down. The tables are made on first use anyway.
    try:
        db.ensure()
    except Exception as exc:
        print(f"[DB] Not ready at start ({exc}); will retry on first use.", flush=True)
    threading.Thread(target=_cleanup_loop, daemon=True).start()
    missing = [name for name, value in (("OPENROUTER_API_KEY", settings.OPENROUTER_API_KEY),
                                        ("GROQ_API_KEY", settings.GROQ_API_KEY),
                                        ("CARTESIA_API_KEY", settings.CARTESIA_API_KEY))
               if not value]
    if missing:
        print(f"[WEB] Not set: {', '.join(missing)}.", flush=True)
    print(f"[WEB] Ready. Model {settings.LLM_MODEL}.", flush=True)


# ----- profiles -----

def _profile_fields(body: dict):
    name = " ".join(str(body.get("name", "")).split())[:24]
    class_value = str(body.get("class", "")).strip().upper()
    board = body.get("board") or None
    if not name:
        raise HTTPException(400, "Type a name.")
    if class_value not in db.CLASS_VALUES:
        raise HTTPException(400, "Pick a class.")
    if board is not None and board not in db.BOARDS:
        board = None
    language = body.get("language")
    return name, class_value, board, (language if language in liza_kit.languages.LANGUAGES else None)


def _require_profile(pid, request):
    """The student, if it belongs to the signed-in account; else as if absent."""
    profile = db.get_profile(pid)
    if not profile or profile.get("owner") != auth.account_of(request):
        raise HTTPException(404, "That student is not here any more.")
    return profile


@app.get("/api/health")
def health():
    return {"ok": True, "model": settings.LLM_MODEL,
            "voice": bool(settings.CARTESIA_API_KEY), "hearing": bool(settings.GROQ_API_KEY)}


@app.get("/api/profiles")
def list_profiles(request: Request):
    return {"profiles": db.list_profiles(auth.account_of(request)),
            "classes": db.CLASS_VALUES, "boards": db.BOARDS}


@app.post("/api/profiles")
async def create_profile(request: Request):
    limits.per_minute("profiles", limits.visitor_of(request), 10)
    owner = auth.account_of(request)
    name, class_value, board, language = _profile_fields(await request.json())
    return db.create_profile(name, class_value, board, owner, language)


@app.patch("/api/profiles/{pid}")
async def update_profile(pid: str, request: Request):
    profile = _require_profile(pid, request)
    if profile["demo"]:
        raise HTTPException(403, "The demo students cannot be changed.")
    name, class_value, board, language = _profile_fields(await request.json())
    return db.update_profile(pid, name, class_value, board, language)


@app.delete("/api/profiles/{pid}")
def delete_profile(pid: str, request: Request):
    profile = _require_profile(pid, request)
    if profile["demo"]:
        raise HTTPException(403, "The demo students cannot be removed.")
    db.delete_profile(pid)
    return {"ok": True}


@app.get("/api/profiles/{pid}/history")
def history(pid: str, request: Request):
    _require_profile(pid, request)
    turns = db.history(pid)
    for turn in turns:   # what a parent should see (safety.py)
        turn["flags"] = liza_kit.safety.flags(turn.get("content")) if turn.get("role") == "user" else []
    return {"turns": turns}


@app.delete("/api/profiles/{pid}/history")
def clear_history(pid: str, request: Request):
    _require_profile(pid, request)
    db.clear_history(pid)
    return {"ok": True}


@app.get("/api/profiles/{pid}/progress")
def progress(pid: str, request: Request):
    _require_profile(pid, request)
    return {"progress": db.progress(pid), "totals": db.progress_totals(pid),
            # The dashboard's charts (dashboard.py): days, and the letters done.
            "daily": db.daily_activity(pid, 35), "letters": db.progress_topics(pid, "letters"),
            "today": db.today(),
            # dashboard.GOALS: the letters and stories are the real size of the set.
            "goals": {"letters": 26 + len(liza_kit.kg_content.HINDI_ALPHABET),
                      "story": len(liza_kit.kg_content.STORIES) + len(liza_kit.kg_content.HINDI_STORIES)}}


# ----- games (the device's games.py; drawn by js/screens/games.js) -----

def _game_summary(pid):
    """games.summary plus the day streak of games, as the device's kg_games."""
    from datetime import date, timedelta
    out = liza_kit.games.summary(db.progress(pid, limit=1000))
    days = {d for d, kinds in db.daily_activity(pid, 60).items() if kinds.get("game") or kinds.get("quiz")}
    day, streak = date.fromisoformat(db.today()), 0
    if day.isoformat() not in days:
        day -= timedelta(days=1)
    while day.isoformat() in days:
        streak, day = streak + 1, day - timedelta(days=1)
    out["streak"] = streak
    return out


@app.get("/api/profiles/{pid}/games")
def game_summary(pid: str, request: Request):
    _require_profile(pid, request)
    return _game_summary(pid)


@app.get("/api/profiles/{pid}/play")
def play_screen(pid: str, request: Request):
    """The Play and Quiz tabs: this class's games, levels, stars, streak, and
    whether today's quiz is done."""
    profile = _require_profile(pid, request)
    out = _game_summary(pid)
    g = liza_kit.games
    out["catalogue"] = [{**game, "timed": g.timed(game["key"], profile["class"])}
                        for game in g.catalogue(profile["class"])]
    out["categories"] = liza_kit.game_bank.CATEGORIES
    b = g.band(profile["class"])
    out["level_names"] = g.LEVEL_NAMES
    out["level_lines"] = {"timed": [g.level_line(n, b, True) for n in range(1, g.LEVELS + 1)],
                          "plain": [g.level_line(n, b, False) for n in range(1, g.LEVELS + 1)]}
    out["pass_stars"] = g.PASS_STARS
    out["quiz"] = liza_kit.games.quiz_today(db.progress(pid, limit=200), db.today())
    _top_up(pid, liza_kit.games.band(profile["class"]), ["mix", "riddle", "story", "rescue"])
    _warm_stories(liza_kit.games.band(profile["class"]))
    return out


@app.get("/api/profiles/{pid}/quiz")
def daily_quiz(pid: str, request: Request):
    from datetime import date
    profile = _require_profile(pid, request)
    import random
    data = liza_kit.game_bank.daily_quiz(liza_kit.games.band(profile["class"]), pid,
                                         date.fromisoformat(db.today()))
    data["host"] = liza_kit.game_bank.host_lines(profile["name"], random.Random())
    return _with_pictures(data)


@app.post("/api/profiles/{pid}/games/explain")
async def game_explain(pid: str, request: Request):
    """Liza's "Why?" after a wrong answer (game_bank.explain_messages)."""
    profile = _require_profile(pid, request)
    limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
    limits.daily("turns", settings.DAILY_TURN_CAP)
    body = await request.json()
    field = lambda k: " ".join(str(body.get(k) or "").split())[:300]
    messages = liza_kit.game_bank.explain_messages(field("prompt"), field("answer"), field("chosen"),
                                                   profile["class"], field("picture") or None)
    try:
        text = brain.complete(messages, max_tokens=500).strip()
    except Exception as exc:
        print(f"[GAMES] Could not explain ({exc}).", flush=True)
        text = ""
    return {"text": text or f"The right answer is {field('answer')}."}


def _complete(messages, max_tokens):
    return brain.complete(messages, max_tokens=max_tokens)


# Liza's own questions (question_ai) come from the database's pools.
liza_kit.game_bank.AI_POOL = db.pool_load
# Question pictures live in the database, so they survive a redeploy.
liza_kit.pictures.store_get = db.picture_get
liza_kit.pictures.store_put = db.picture_put


def _picture_token(kind, query):
    """A signed link name: only pictures a round asked for can be fetched, so
    the endpoint cannot be used to search the web for anything else."""
    import base64
    import hashlib
    import hmac
    body = base64.urlsafe_b64encode(json.dumps([kind, query]).encode()).decode().rstrip("=")
    sig = hmac.new(settings.SESSION_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()[:20]
    return f"{body}.{sig}"


def _with_pictures(data):
    """Give each photo or scene a link, and start making the ones not made yet."""
    scenes = [sc for st in data.get("stories") or [] for sc in st.get("scenes") or []]
    for item in list(data.get("questions") or []) + scenes:
        v = item.get("visual") if isinstance(item, dict) else None
        if v and v.get("kind") in ("photo", "scene") and v.get("query"):
            v["src"] = f"/api/pictures/{_picture_token(v['kind'], v['query'])}"
            liza_kit.pictures.wanted(v["kind"], v["query"], now=True)
    return data


@app.get("/api/pictures/{token}")
def picture(token: str):
    import base64
    import hashlib
    import hmac
    body, _, sig = token.partition(".")
    good = hmac.new(settings.SESSION_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()[:20]
    if not settings.SESSION_SECRET or not hmac.compare_digest(sig, good):
        raise HTTPException(404, "No such picture.")
    kind, query = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    data = liza_kit.pictures.get(kind, query)
    if data is None:
        liza_kit.pictures.wanted(kind, query, now=True)
        raise HTTPException(404, "Not ready yet.")
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=2592000, immutable"})


def _warm_stories(band):
    """Draw this class's pooled stories before anyone opens them."""
    for story in (db.pool_load("story", band) or [])[:2]:      # 20 pictures an hour: the next two stories only
        for scene in story.get("scenes") or []:
            liza_kit.pictures.wanted("scene", liza_kit.game_bank.scene_prompt(story, scene.get("text", ""), band))


def _top_up(pid, band, kinds):
    """More of her questions where this student is running low (background)."""
    for kind in kinds:
        if band not in liza_kit.game_bank.EXTRA[kind][4]:     # this class does not play it
            continue
        unseen = max(0, len(db.pool_load(kind, band)) - len(db.seen_keys(pid, kind)))
        liza_kit.question_ai.refill_later(kind, band, db.pool_load, db.pool_save, _complete, unseen)


@app.get("/api/profiles/{pid}/games/{game}")
def game_round(pid: str, game: str, request: Request, level: int = 0):
    """A round for this student: questions they have not had yet, the twists,
    and Liza's lines with their name (games.make_round). `level`: the one they
    picked on the level map; a locked one plays the highest open instead."""
    profile = _require_profile(pid, request)
    if game not in liza_kit.games.ALL_KEYS or game in liza_kit.games.NO_LEVELS:
        raise HTTPException(404, "No such game.")
    open_level = _game_summary(pid)["games"][game]["level"]
    level = max(1, min(level or open_level, open_level))
    data = liza_kit.games.make_round(game, profile["class"], level, seen=db.seen_keys(pid, game),
                                     name=profile["name"])
    db.remember_seen(pid, game, data.get("keys"))
    if game == "sayit":         # the words due back today go first (games.word_result)
        data = liza_kit.games.with_review(data, db.tricky_load(pid), db.today())
    if game in liza_kit.game_bank.AI_KINDS:
        _top_up(pid, liza_kit.games.band(profile["class"]), [game])
    data["open"] = open_level
    return _with_pictures(data)


# ----- Chapter Explorer (chapter_pack): the student's own book chapter as a
# picture, a story, a mind map and five questions. The website has no books,
# so the chapters' text comes from chapters.json, exported on the device.
_CHAPTERS = None


def _chapters():
    global _CHAPTERS
    if _CHAPTERS is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chapters.json"), encoding="utf-8") as f:
                _CHAPTERS = json.load(f)
        except (OSError, ValueError):
            _CHAPTERS = []
    return _CHAPTERS


@app.get("/api/profiles/{pid}/chapters")
def chapter_list(pid: str, request: Request):
    profile = _require_profile(pid, request)
    klass = str(profile["class"])
    return {"chapters": [{k: c[k] for k in ("subject", "chapter", "title")}
                         for c in _chapters() if str(c["class"]) == klass]}


_pack_lock = threading.Lock()


@app.get("/api/profiles/{pid}/chapters/{subject}/{chapter}")
def chapter_get(pid: str, subject: str, chapter: int, request: Request):
    """The pack for one chapter: made once (about 15 s), then kept for everyone."""
    profile = _require_profile(pid, request)
    klass = str(profile["class"])
    found = next((c for c in _chapters() if str(c["class"]) == klass and c["subject"] == subject
                  and int(c["chapter"]) == chapter), None)
    if not found:
        raise HTTPException(404, "No such chapter.")
    key = f"{klass}|{subject}|{chapter}"
    pack = db.pack_get(key)
    if pack is None:
        limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
        limits.daily("turns", settings.DAILY_TURN_CAP)
        with _pack_lock:                      # two students opening it at once make it once
            pack = db.pack_get(key) or liza_kit.chapter_pack.make(klass, subject, found["title"], found["text"], _complete)
            if pack:
                db.pack_put(key, pack)
    if not pack:
        raise HTTPException(503, "Liza could not read this chapter just now. Try again in a minute.")
    visual = {"kind": "scene", "query": pack["picture"]}
    _with_pictures({"questions": [{"visual": visual}]})        # signs its link and starts the drawing
    return dict(pack, visual=visual)


@app.post("/api/profiles/{pid}/games/read")
async def game_read(pid: str, request: Request):
    """The child read a story scene aloud: how it went, kindly (game_bank.reading_feedback)."""
    profile = _require_profile(pid, request)
    body = await request.json()
    return liza_kit.game_bank.reading_feedback(str(body.get("text") or "")[:1200], str(body.get("heard") or "")[:1500],
                                               profile["name"])


@app.post("/api/profiles/{pid}/games/say")
async def game_say(pid: str, request: Request):
    """Say It: one go at a word (kg_games._say_heard). The client sends how many
    heard goes it had and its best stars; when the word is done (three stars or
    the second go) it goes into the word book."""
    profile = _require_profile(pid, request)
    body = await request.json()
    gb = liza_kit.game_bank
    word, heard = str(body.get("word") or "")[:40], str(body.get("heard") or "")[:200]
    stars = gb.say_score(word, heard)
    goes = max(0, min(2, int(body.get("go") or 0))) + (1 if heard.strip() else 0)
    best = max(stars, max(0, min(3, int(body.get("best") or 0))))
    done = bool(heard.strip()) and (stars == 3 or goes >= 2)
    name = profile["name"] if stars == 3 and random.random() < 0.4 else ""
    if done and body.get("record", True):      # a lesson's "use it" sentence is not a word-book word
        db.tricky_save(pid, liza_kit.games.word_result(db.tricky_load(pid), word, best, db.today(),
                                                       str(body.get("picture") or "")[:8]))
    return {"stars": stars, "best": best, "go": goes, "done": done,
            "lines": gb.say_line(word, stars, heard.strip(), done, name)}


def _unanswered_greeting(pid):
    """Her greeting as her last turn, the first time they say something after
    it: otherwise "no, I have fever" answers a question she never saw."""
    book = db.tricky_load(pid)
    said = (book.get("greet") or {}).pop("said", "")
    if not said:
        return []
    db.tricky_save(pid, book)
    return [{"role": "assistant", "content": f"ANSWER: {said}"}]


@app.post("/api/profiles/{pid}/greeting")
async def friend_greeting(pid: str, request: Request):
    """How she says hello (ui_shell.greet_by_time). The browser sends the
    child's own clock; what she said waits in the book until they answer it."""
    profile = _require_profile(pid, request)
    body = await request.json()
    try:
        now = datetime.fromisoformat(str(body.get("now") or "")[:16]).replace(tzinfo=None)
    except ValueError:
        raise HTTPException(400, "Send the local time as 2026-12-13T09:30.")
    book, lines = liza_kit.games.friend_greeting(profile["name"], now, profile["class"], db.tricky_load(pid))
    book["greet"]["said"] = " ".join(line for line, _tone in lines)
    db.tricky_save(pid, book)
    return {"lines": lines}


@app.post("/api/profiles/{pid}/games/move")
async def game_move(pid: str, request: Request):
    """Move with Liza: did the child in this camera photo do the move? {ok: true/false/null}.
    The photo is looked at and dropped, never kept."""
    import base64
    import io
    from PIL import Image
    _require_profile(pid, request)
    body = await request.json()
    check = str(body.get("check") or "")
    if check not in {m[2] for m in liza_kit.game_bank.MOVES}:
        raise HTTPException(400, "Unknown move.")
    try:
        raw = base64.b64decode(str(body.get("image") or "").split(",", 1)[-1][:2_000_000])
        picture = Image.open(io.BytesIO(raw))
        picture.load()
    except Exception:
        raise HTTPException(400, "That photo could not be read.")
    ok = await asyncio.to_thread(liza_kit.pictures.ask_yes, picture, liza_kit.game_bank.MOVE_CHECK.format(what=check))
    return {"ok": ok}


@app.get("/api/profiles/{pid}/report")
def parent_report(pid: str, request: Request):
    """Today's report for a parent, and a WhatsApp link with it written in."""
    from datetime import date, datetime
    from zoneinfo import ZoneInfo
    profile = _require_profile(pid, request)
    today, tz = db.today(), ZoneInfo(db.LOCAL_TZ)
    rows = [dict(r, created_at=datetime.fromisoformat(r["at"]).astimezone(tz).isoformat()) for r in db.progress(pid, limit=300)]
    text = liza_kit.games.parent_report(profile["name"], rows, db.tricky_load(pid), today,
                                        date.fromisoformat(today).strftime("%a %-d %b"))
    return {"text": text, "whatsapp": liza_kit.games.whatsapp_link(text)}


@app.post("/api/profiles/{pid}/tricky")
async def tricky_add(pid: str, request: Request):
    """The questions missed in a round, kept for tomorrow (games.remember_tricky)."""
    _require_profile(pid, request)
    body = await request.json()
    game = str(body.get("game") or "")[:20]
    if game not in liza_kit.games.ALL_KEYS:
        raise HTTPException(404, "No such game.")
    items = [q for q in (body.get("items") or [])[:10] if isinstance(q, dict) and len(json.dumps(q)) < 4000]
    db.tricky_save(pid, liza_kit.games.remember_tricky(db.tricky_load(pid), game, items, db.today()))
    return {"ok": True}


@app.get("/api/profiles/{pid}/tricky")
def tricky_get(pid: str, request: Request):
    """Today's "yesterday you found this tricky" offer, or null."""
    _require_profile(pid, request)
    return {"offer": liza_kit.games.tricky_offer(db.tricky_load(pid), db.today())}


@app.post("/api/profiles/{pid}/tricky/done")
async def tricky_done(pid: str, request: Request):
    _require_profile(pid, request)
    body = await request.json()
    db.tricky_save(pid, liza_kit.games.tricky_done(db.tricky_load(pid), db.today(), str(body.get("day") or ""),
                                                   str(body.get("game") or ""), bool(body.get("played"))))
    return {"ok": True}


@app.post("/api/profiles/{pid}/games/hint")
async def game_hint(pid: str, request: Request):
    """A clue from Liza, never the answer (game_bank.hint_messages)."""
    profile = _require_profile(pid, request)
    limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
    limits.daily("turns", settings.DAILY_TURN_CAP)
    body = await request.json()
    options = [" ".join(str(o).split())[:80] for o in (body.get("options") or [])][:4]
    tried = [" ".join(str(o).split())[:80] for o in (body.get("tried") or [])][:3]
    messages = liza_kit.game_bank.hint_messages(" ".join(str(body.get("prompt") or "").split())[:300], options,
                                                profile["class"], str(body.get("picture") or "")[:120] or None,
                                                guide=bool(body.get("guide")), tried=tried)
    try:
        # A guide is a whole question; with too few tokens it came back cut off mid-sentence.
        text = brain.complete(messages, max_tokens=800 if body.get("guide") else 400).strip()
    except Exception as exc:
        print(f"[GAMES] Could not hint ({exc}).", flush=True)
        text = ""
    return {"text": text or "Read the question once more, slowly. Which choices can you rule out?"}


@app.post("/api/profiles/{pid}/games/chats")
def game_chats(pid: str, request: Request):
    """From Our Chats: questions about what this student talked to Liza about."""
    import random
    profile = _require_profile(pid, request)
    limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
    limits.daily("turns", settings.DAILY_TURN_CAP)
    lines = [t["content"].strip()[:120] for t in db.history(pid) if t.get("role") == "user" and t.get("content")][-30:]
    if len(lines) < 3:
        return {"empty": True}
    band = liza_kit.games.band(profile["class"])
    items = liza_kit.question_ai.generate("chats", band, _complete, about=lines, n=8)
    if not items:
        raise HTTPException(503, "I couldn't write them just now. Try again in a moment!")
    rng = random.Random()
    data = {"engine": "choice", "game": "chats", "questions": [liza_kit.game_bank.ai_question(i, rng) for i in items],
            "host": liza_kit.game_bank.host_lines(profile["name"], rng)}
    data = liza_kit.games.add_twists(data, profile["class"], 1, rng)
    data.update(title="From Our Chats", picture="\U0001F4AC", colour="#EC4899", level=1)
    return data


@app.post("/api/profiles/{pid}/games/make")
async def game_make(pid: str, request: Request):
    """Make a Game: Liza writes a round about the topic the child chose
    (kg_games.make_game on the device)."""
    import random
    profile = _require_profile(pid, request)
    limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
    limits.daily("turns", settings.DAILY_TURN_CAP)
    topic = liza_kit.game_bank.clean_topic((await request.json()).get("topic"))
    if not topic:
        raise HTTPException(400, "Let's pick a different topic for our game!")
    band = max(1, liza_kit.games.band(profile["class"]))
    items = liza_kit.question_ai.generate("make", band, _complete, n=8, topic=topic)
    if len(items) < 3:
        raise HTTPException(503, f"I couldn't make a good game about {topic} just now. Try another topic!")
    rng = random.Random()
    data = {"engine": "choice", "game": "make", "topic": topic,
            "questions": [liza_kit.game_bank.ai_question(i, rng) for i in items],
            "host": liza_kit.game_bank.host_lines(profile["name"], rng)}
    data = liza_kit.games.add_twists(data, profile["class"], 1, rng)
    data.update(title=f"Game: {topic}", picture="\U0001FA84", colour="#F97316", level=1)
    return data


@app.get("/api/profiles/{pid}/make-topics")   # not under /games/: /games/{game} would catch it
def game_topics(pid: str, request: Request):
    """Six topics to tap on the Make a Game screen."""
    import random
    profile = _require_profile(pid, request)
    return {"topics": random.sample(liza_kit.game_bank.MAKE_TOPICS[max(1, liza_kit.games.band(profile["class"]))], 6)}


@app.post("/api/profiles/{pid}/sticker")
async def win_sticker(pid: str, request: Request):
    """The surprise after a round: a random sticker, rarer with more stars."""
    import random
    _require_profile(pid, request)
    body = await request.json()
    stars = max(0, min(3, int(body.get("stars") or 0)))
    sticker = liza_kit.game_bank.draw_sticker(random.Random(), stars)
    db.add_progress(pid, "sticker", sticker["sticker"], sticker["rarity"], None, None)
    return sticker


@app.get("/api/profiles/{pid}/stickers")
def sticker_book(pid: str, request: Request):
    _require_profile(pid, request)
    have = {}
    for row in db.progress(pid, limit=2000):
        if row["kind"] == "sticker":
            have[row["topic"]] = have.get(row["topic"], 0) + 1
    return {"all": liza_kit.game_bank.STICKERS, "have": have}


# ----- Liza's Room (ui_shell.show_room): stars buy her things (games.ROOM_ITEMS) -----

def _room_state(pid, line=None, ok=True):
    g = liza_kit.games
    book = db.tricky_load(pid)
    room = g.room_of(book)
    stickers = list(dict.fromkeys(r["topic"] for r in db.progress(pid, limit=2000) if r["kind"] == "sticker"))
    return {"room": room, "coins": g.room_coins(_game_summary(pid)["coins"], room),
            "fed": g.room_fed(room, db.today()), "full": g.ROOM_FULL, "wall": g.ROOM_WALL,
            "items": [{"key": k, "picture": v[0], "kind": v[1], "price": v[2], "name": v[3],
                       "art": f"assets/room/{k}.png", "fit": g.ROOM_FIT.get(k)} for k, v in g.ROOM_ITEMS.items()],
            "credit": g.ROOM_CREDIT,
            "stickers": stickers, "line": line, "ok": ok}


@app.get("/api/profiles/{pid}/room")
def room_get(pid: str, request: Request):
    _require_profile(pid, request)
    return _room_state(pid)


@app.post("/api/profiles/{pid}/room")
async def room_act(pid: str, request: Request):
    """{action: "tap", key} buys / wears / feeds; {action: "stick", sticker} or
    {action: "unstick", spot} for the wall."""
    profile = _require_profile(pid, request)
    body = await request.json()
    g = liza_kit.games
    book, action = db.tricky_load(pid), body.get("action")
    if action == "tap":
        name = profile["name"] if random.random() < 0.4 else ""
        book, out = g.room_tap(book, str(body.get("key") or ""), _game_summary(pid)["coins"], db.today(), name)
        if out["ok"]:
            db.tricky_save(pid, book)
        return _room_state(pid, out["line"], out["ok"])
    if action == "stick":
        sticker = str(body.get("sticker") or "")[:16]
        if sticker not in _room_state(pid)["stickers"]:
            raise HTTPException(400, "That sticker isn't in your book yet.")
        db.tricky_save(pid, g.room_stick(book, sticker))
        return _room_state(pid, "Pretty! Tap a sticker on the wall to take it down.")
    if action == "unstick":
        db.tricky_save(pid, g.room_unstick(book, int(body.get("spot") or 0)))
        return _room_state(pid)
    raise HTTPException(400, "Unknown action.")


# ----- the daily time limit (dashboard._time_*): counted by the page, a minute at a time -----

def _time_state(pid, book=None):
    g = liza_kit.games
    book = book if book is not None else db.tricky_load(pid)
    today = db.today()
    return {"limit": int(book.get("limit") or 0), "used": g.time_used(book, today), "left": g.time_left(book, today),
            "lines": g.TIME_UP_LINES}


@app.get("/api/profiles/{pid}/time")
def time_get(pid: str, request: Request):
    _require_profile(pid, request)
    return _time_state(pid)


@app.post("/api/profiles/{pid}/time")
async def time_act(pid: str, request: Request):
    """{action: "minute"} one more minute used; "limit" the next choice; "extra" ten more minutes."""
    _require_profile(pid, request)
    body = await request.json()
    g, book, action = liza_kit.games, db.tricky_load(pid), body.get("action")
    if action == "minute":
        book = g.time_add(book, db.today())
    elif action == "limit":
        book["limit"] = g.time_next_limit(book)
    elif action == "extra":
        book = g.time_give_extra(book, db.today())
    else:
        raise HTTPException(400, "Unknown action.")
    db.tricky_save(pid, book)
    return _time_state(pid, book)


@app.post("/api/progress")
async def add_progress(request: Request):
    body = await request.json()
    pid = str(body.get("profile_id", ""))
    _require_profile(pid, request)
    limits.per_minute("progress", limits.visitor_of(request), 60)

    def num(value):
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    db.add_progress(pid, str(body.get("kind", "kg"))[:32], str(body.get("topic", ""))[:120],
                    (str(body["detail"])[:400] if body.get("detail") else None),
                    num(body.get("score")), num(body.get("out_of")))
    return {"ok": True}


# ----- talking -----

async def _read_picture(upload: UploadFile | None):
    """A camera or board picture as a data: URL, or None."""
    if upload is None:
        return None
    data = await upload.read()
    if not data:
        return None
    if len(data) > 4_000_000:
        raise HTTPException(413, "That picture is too big.")
    kind = upload.content_type if upload.content_type in ("image/jpeg", "image/png", "image/webp") \
        else "image/jpeg"
    import base64
    return f"data:{kind};base64,{base64.b64encode(data).decode()}"


async def _read_audio(audio: UploadFile):
    data = await audio.read()
    if len(data) > settings.MAX_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too long.")
    return data


def _watched(shown):
    """What she has noticed on this live call, from the browser's memory of it."""
    if not shown.get("camera") or not isinstance(shown.get("watch"), dict):
        return ""
    try:
        return liza_kit.watching.summary(shown["watch"], time.time())
    except (TypeError, ValueError):
        return ""


@app.post("/api/watch")
async def watch(request: Request, profile_id: str = Form(...), memory: str = Form("{}"),
                language: str = Form("en"), photo: UploadFile = File(...)):
    """One look during a live call (assistant.watch_live): how they seem and
    what they are working on, and what she says about it, if anything. The
    picture is not kept."""
    watching = liza_kit.watching
    limits.per_minute("watch", limits.visitor_of(request), 15)
    profile = _require_profile(profile_id, request)
    picture = await _read_picture(photo)
    try:
        before = json.loads(memory[:4000])
        before = before if isinstance(before, dict) else {}
    except ValueError:
        before = {}
    language = "hi" if language == "hi" else "en"
    limits.daily("watch", settings.DAILY_WATCH_CAP)
    messages = [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": picture}},
        {"type": "text", "text": watching.prompt(profile["name"], profile["class"], language, before)}]}]
    try:
        seen = watching.read(await asyncio.to_thread(brain.complete, messages, 600,
                                                    watching.CHECK_MODEL if watching.to_confirm(before) else watching.MODEL))
        if seen is None:
            raise ValueError("no answer to read")
    except Exception as exc:
        print(f"[WATCH] could not look ({str(exc)[:120]})", flush=True)
        return {"memory": before, "line": "", "next": 15, "present": False}
    try:
        after, line, tone, studied = watching.decide(seen, before, time.time(), language, profile["name"])
    except (AttributeError, TypeError):     # a memory that is not one of ours
        after, line, tone, studied = watching.decide(seen, {}, time.time(), language, profile["name"])
    # voice.tone_config knows the KG tones; these are the nearest.
    tone = {"concerned": "gentle", "calm": "gentle", "playful": "excited", "happy": "warm"}.get(tone, tone)
    if studied:
        db.add_progress(profile_id, "lesson", studied, "studied with the camera on")
    return {"memory": after, "line": line, "tone": tone, "next": watching.next_look(seen, before),
            "present": seen["person"] or seen["page"]}


@app.post("/api/said")
async def said(request: Request):
    """A line she started herself was really spoken: their next words answer it
    (_unanswered_greeting)."""
    body = await request.json()
    pid = str(body.get("profile_id") or "")
    _require_profile(pid, request)
    book = db.tricky_load(pid)
    book.setdefault("greet", {})["said"] = str(body.get("line") or "")[:300]
    db.tricky_save(pid, book)
    return {"ok": True}


@app.post("/api/transcribe")
async def transcribe(request: Request, audio: UploadFile = File(...),
                     language: str = Form(""), seed: str = Form("")):
    limits.per_minute("transcribe", limits.visitor_of(request), settings.TURNS_PER_MINUTE * 3)
    data = await _read_audio(audio)
    try:
        # seed "letters": the device's KG_SEED_LETTERS, so a child spelling
        # out loud is heard as letters, not words.
        prompt = liza_kit.constant("kg.py", "KG_SEED_LETTERS") if seed == "letters" else None
        text, heard_language = voice.transcribe(data, audio.filename or "speech.webm",
                                                language or None, prompt)
    except voice.VoiceUnavailable as exc:
        raise HTTPException(503, str(exc))
    except Exception as exc:
        print(f"[STT] {exc}", flush=True)
        raise HTTPException(502, "I could not hear that. Try again.")
    return {"text": text, "language": heard_language}


@app.post("/api/turn")
async def turn(request: Request, profile_id: str = Form(...), mode: str = Form("TUTOR"),
               text: str = Form(""), retell: str = Form(""), board: str = Form(""),
               heard_language: str = Form(""), audio: UploadFile | None = File(None),
               photo: UploadFile | None = File(None),
               board_photo: UploadFile | None = File(None), board_ask: str = Form(""),
               screen: str = Form(""), board_strokes: str = Form("")):
    visitor = limits.visitor_of(request)
    limits.per_minute("turn", visitor, settings.TURNS_PER_MINUTE)
    profile = _require_profile(profile_id, request)
    mode = mode if mode in brain.MODES else "TUTOR"

    heard_language = heard_language.strip().lower()[:16]
    if audio is not None:
        data = await _read_audio(audio)
        try:
            text, heard_language = voice.transcribe(data, audio.filename or "speech.webm",
                                                    strict=mode != "RE-TELL")
        except voice.VoiceUnavailable as exc:
            raise HTTPException(503, str(exc))
        except Exception as exc:
            print(f"[STT] {exc}", flush=True)
            raise HTTPException(502, "I could not hear that. Try again.")
    # The live camera's picture of this moment, or the page on the whiteboard.
    camera_url = await _read_picture(photo)
    board_url = await _read_picture(board_photo)
    # The page's own lines: whiteboard.snapshot draws what she is shown,
    # exactly as on the device.
    if board_strokes:
        try:
            board_url = board_kit.sketch(json.loads(board_strokes[:2_000_000])) or board_url
        except ValueError:
            pass
    text = " ".join((text or "").split())[:settings.MAX_TEXT_CHARS]
    if not text and board_url and board_ask in ("ask", "solve"):
        # "Ask Liza" / "Solve it" on the board, with nothing said: the device's
        # own words for those buttons.
        lang = brain.detect_language(heard_language or "", heard_language)
        text = (prompts.BOARD_SOLVE_QUESTIONS["solve"] if board_ask == "solve"
                else prompts.BOARD_ASK_QUESTIONS).get(lang, prompts.BOARD_ASK_QUESTIONS["en"])
    if not text:
        return StreamingResponse(iter([brain.to_ndjson({"type": "heard", "text": ""}),
                                       brain.to_ndjson({"type": "done", "answer": "",
                                                        "empty": True})]),
                                 media_type="application/x-ndjson")
    limits.daily("turns", settings.DAILY_TURN_CAP)
    db.touch(profile_id)

    language = brain.detect_language(text, heard_language)
    turns = db.recent_turns(profile_id)
    # Shortly after a verdict the browser sends "auto": a question about the
    # feedback is answered, anything else is marked as a new recitation --
    # decided by the device's own RE_RETELL_FOLLOWUP.
    if retell == "auto":
        retell = "followup" if prompts.RE_RETELL_FOLLOWUP.search(text) else "evaluate"
    # What is on the screen goes in as ON_BOARD and BUTTONS, as on the device:
    # the 3D Explorer when it is open, else the board's picture and buttons.
    on_board = None
    if board:
        try:
            on_board = explorer.board_line(json.loads(board[:4000]))
        except ValueError:
            on_board = None
    try:
        shown = json.loads(screen[:20000]) if screen else {}
    except ValueError:
        shown = {}
    # The geometry lab: what is open and picked (GEOMETRY), and -- with it
    # open full screen -- the parts the question names, picked before she
    # answers (assistant.ai_loop).
    lab = geolab.for_turn(shown.get("geometry"), text) if isinstance(shown, dict) else None
    if lab and isinstance(shown.get("visual"), dict) and shown["visual"].get("kind") == "geometry":
        shown["visual"]["title"] = lab["describe"]
    on_board = on_board or board_kit.on_board_line(shown)
    buttons = board_kit.offers_line(shown)
    can_lab = bool(isinstance(shown, dict) and shown.get("lab"))
    # RE-TELL: "evaluate" marks what they recited; "followup" answers a question
    # about the verdict; anything else is the ordinary RE-TELL conversation.
    if mode == "RE-TELL" and retell == "evaluate":
        instruction = prompts.RETELL_EVALUATION_PROMPT.format(
            transcript=text, reference=brain.retell_reference(turns),
            past=brain.retell_past(db.progress(profile_id, limit=60)))
        system = brain.system_prompt(profile, mode, language, instruction, on_board,
                                     buttons=buttons)
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": "I have finished. Give me your verdict."}]
    else:
        instruction = prompts.RETELL_FOLLOWUP_PROMPT if (
            mode == "RE-TELL" and retell == "followup") else None
        system = brain.system_prompt(profile, mode, language, instruction, on_board,
                                     camera_on=_watched(shown) or bool(camera_url) or bool(shown.get("camera")),
                                     whiteboard=bool(board_url), buttons=buttons,
                                     reply=brain.reply_language(text, heard_language, language, profile))
        messages = ([{"role": "system", "content": system}]
                    + brain.history_messages(turns)
                    + _unanswered_greeting(profile_id)
                    + [{"role": "user", "content": f"User: {text}"}])
        if board_url:
            messages = brain.attach_picture(messages, board_url, prompts.BOARD_NOTE)
        elif camera_url:
            messages = brain.attach_picture(messages, camera_url, prompts.CAMERA_LIVE_NOTE)
    if lab:
        messages[0]["content"] = messages[0]["content"].replace(
            "GEOMETRY: " + geolab.device_line(None), "GEOMETRY: " + lab["line"], 1)
    # The history notes that a picture went with it (the picture itself never
    # does), so the turns after it know what the answer was about.
    said = text + (" [about what is written on your board]" if board_url
                   else " [with your camera on]" if camera_url else "")

    def events():
        yield brain.to_ndjson({"type": "heard", "text": text, "language": language})
        if lab and lab["picks"]:
            yield brain.to_ndjson({"type": "geometry_pick", "picks": lab["picks"]})
        answer = ""
        acted = False
        said_lines = []
        hindi = language in ("hi", "hinglish")
        for event in brain.stream_reply(messages, language, board=bool(board_url)):
            if event["type"] == "action":
                # One action per reply, as on the device: the first tag only.
                if acted:
                    continue
                acted = True
                report = brain.parse_report(event["raw"])
                if report:
                    _record_retell(profile_id, report)
                    # The verdict's card is the device's own board picture
                    # (visuals.py "report"); the page only needs to know a
                    # verdict was given, for the follow-up window.
                    yield brain.to_ndjson({"type": "marked"})
                    for out in _act(event["raw"], hindi, lab=can_lab):
                        yield brain.to_ndjson(out)
                    continue
                for out in _act(event["raw"], hindi, said_lines if board_url else None, can_lab):
                    yield brain.to_ndjson(out)
                continue
            if event["type"] == "sentence":
                said_lines.append(event["text"])
            if event["type"] == "done":
                answer = event.get("answer", "")
                # A reply with no tag at all still gets a button for the thing
                # the question was about, when it can be shown in 3D
                # (assistant.py, actions.offer_for_topic).
                if answer and not acted and mode != "RE-TELL":
                    try:
                        offer = model3d.offer_for_topic(text, board_kit.make_offer, hindi,
                                                        shown.get("visual"))
                    except Exception as exc:
                        print(f"[3D] No topic button ({exc})", flush=True)
                        offer = None
                    if offer:
                        yield brain.to_ndjson({"type": "offers", "offers": [offer]})
            yield brain.to_ndjson(event)
        if answer and mode != "RE-TELL":
            lesson = learning.lesson_for(text)
            if lesson:
                try:
                    db.add_progress(profile_id, "lesson", lesson[0], lesson[1])
                except Exception as exc:
                    print(f"[LEARN] {exc}", flush=True)
        if answer and not (mode == "RE-TELL" and retell == "evaluate"):
            db.add_turn(profile_id, mode, "user", said)
            db.add_turn(profile_id, mode, "assistant", answer)
        elif answer:
            db.add_turn(profile_id, mode, "user", f"(re-told) {text}")
            db.add_turn(profile_id, mode, "assistant", answer)

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def _act(raw, hindi, said_lines=None, lab=False):
    """Her action tag, done as actions.execute_action does it: the board's
    pictures and buttons here, the rest by the page."""
    name, param = board_kit.first_tag(f"[ACTION: {raw}]")
    if not name:
        return
    if name == "show_visual":
        kind = (param or "").partition("|")[0].strip().lower()
        if kind == "solution":
            worked = brain.parse_solution(f"show_visual:{param}")
            if worked:
                yield {"type": "solution", **worked}
            if said_lines is not None:
                # The board is open: the working goes beside their writing,
                # as solution.Panel draws it (ui.py show_solution).
                try:
                    drawn = board_kit.panel(param.partition("|")[2].strip(), said_lines)
                except Exception as exc:
                    print(f"[SOLUTION] {exc}", flush=True)
                    drawn = None
                if drawn:
                    yield {"type": "panel", **drawn}
        try:
            done = board_kit.show(param, hindi, lab)
        except Exception as exc:
            print(f"[VISUAL] {exc}", flush=True)
            done = {"error": "that did not come out right"}
        if done.get("visual"):
            yield {"type": "visual", **done["visual"]}
        if done.get("say"):
            yield {"type": "sentence", "text": done["say"]}
        if done.get("offers"):
            yield {"type": "offers", "offers": done["offers"]}
        if done.get("error"):
            yield {"type": "status", "text": f"I couldn't draw that: {done['error']}."}
    elif name == "offer_visual":
        offers = board_kit.offers_from(param, hindi)
        if offers:
            yield {"type": "offers", "offers": offers}
    elif name in board_kit.PAGE_ACTIONS:
        yield {"type": "do", "action": name, "param": param or ""}
    else:
        print(f"[ACTION] Not on the web: {name}", flush=True)


class BoardReadIn(BaseModel):
    strokes: list
    hindi: bool = False


@app.post("/api/board/read")
def board_read(body: BoardReadIn, request: Request):
    """The live reading of the page (whiteboard.Reader): the chip's line and
    the buttons under the writing."""
    limits.per_minute("read", limits.visitor_of(request), 30)
    try:
        return board_kit.read_page(body.strokes, body.hindi)
    except Exception as exc:
        print(f"[BOARD] Reading failed ({exc}).", flush=True)
        return {"read": "", "suggest": []}


class GraphIn(BaseModel):
    payload: str
    kind: str = "graph"
    values: list | None = None
    window: list | None = None
    aspect: float | None = None


@app.post("/api/graph")
def graph_points(body: GraphIn, request: Request):
    """The graph card's curves for these slider values (ui.py _drag_knob)."""
    limits.per_minute("graph", limits.visitor_of(request), 400)
    drawn = board_kit.graph(body.payload[:600], body.values, body.window, body.aspect, body.kind[:20])
    if drawn is None:
        raise HTTPException(422, "I can't plot that one.")
    return drawn


class VisualIn(BaseModel):
    kind: str
    payload: str
    language: str = "en"
    lab: bool = False


@app.post("/api/visual")
def show_visual(body: VisualIn, request: Request):
    """A button on the board was tapped: draw what it offered (actions.run_offer)."""
    limits.per_minute("visual", limits.visitor_of(request), 20)
    hindi = body.language in ("hi", "hinglish")
    done = board_kit.show(f"{body.kind} | {body.payload[:600]}", hindi, body.lab)
    if done.get("error"):
        raise HTTPException(422, done["error"])
    return done


class GeometryIn(BaseModel):
    payload: str
    points: list | None = None
    reshaped: bool = False
    picks: list | None = None


@app.post("/api/geometry")
def geometry_build(body: GeometryIn, request: Request):
    """The geometry lab's figure (actions._show_geometry, geometry.build)."""
    limits.per_minute("geometry", limits.visitor_of(request), 400)
    built = geolab.build(body.payload[:600])
    if built is None:
        raise HTTPException(422, "I can't measure that one.")
    return built


@app.post("/api/geometry/measure")
def geometry_measure(body: GeometryIn, request: Request):
    """A tap, a dragged corner or Clear in the lab: what the picks measure now
    (geometry.measure, live_facts, lab_line)."""
    limits.per_minute("geometry", limits.visitor_of(request), 400)
    done = geolab.measure(body.model_dump(), body.picks or [])
    if done is None:
        raise HTTPException(422, "I can't measure that one.")
    return done


def _record_retell(pid, report):
    score = None
    try:
        score = int(str(report.get("score", "")).split("/")[0])
    except ValueError:
        pass
    try:
        db.add_progress(pid, "retell", report.get("topic", "")[:120],
                        report.get("focus"), score, 10)
    except Exception as exc:
        print(f"[DB] Could not record the re-tell ({exc}).", flush=True)


class TtsIn(BaseModel):
    text: str
    language: str | None = None


def _speak(text, language, request, cacheable, tone=""):
    text = (text or "").strip()[:500]
    if not text:
        raise HTTPException(400, "Nothing to say.")
    limits.per_minute("tts", limits.visitor_of(request), settings.TTS_PER_MINUTE)
    limits.daily("tts_chars", settings.DAILY_TTS_CHAR_CAP, len(text))
    language = language if language == "en" or language in liza_kit.languages.LANGUAGES else None
    try:
        audio = voice.synthesize(text, language, tone or None)
    except voice.VoiceUnavailable as exc:
        print(f"[TTS] {exc}", flush=True)
        # 503 tells the browser to use its own voice for this line.
        raise HTTPException(503, "Her voice is unavailable right now.")
    # The same words always sound the same, so a GET may be kept at the edge:
    # the alphabet, the numbers and the stories are then fetched from Cartesia
    # once, and every later visitor gets them at once and for nothing.
    cache = ("public, max-age=86400, s-maxage=31536000, immutable" if cacheable
             else "no-store")
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": cache})


@app.get("/api/tts")
def tts_get(request: Request, t: str = "", l: str = "", tone: str = ""):
    return _speak(t, l, request, cacheable=True, tone=tone)


@app.post("/api/tts")
def tts(body: TtsIn, request: Request):
    return _speak(body.text, body.language, request, cacheable=False)


# ----- the 3D Explorer -----

class HoloAskIn(BaseModel):
    model_id: str
    component_id: str | None = None
    question: str = ""
    language: str = "en"


@app.post("/api/holo/ask")
def holo_ask(body: HoloAskIn, request: Request):
    """Ask Liza, from a part's panel in the explorer: answered from the
    catalogue's verified text (holo/bridge.py _ask)."""
    limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
    language = body.language if body.language in ("en", "hi", "hinglish") else "en"
    messages = explorer.ask_messages(body.model_id, body.component_id, body.question, language)
    if not messages:
        raise HTTPException(404, "I don't know that model.")
    limits.daily("turns", settings.DAILY_TURN_CAP)
    try:
        answer = explorer.clean_answer(brain.complete(messages))
    except Exception as exc:
        print(f"[HOLO] Ask failed: {exc}", flush=True)
        return {"error": "I couldn't reach the AI just now. The model still works."}
    return {"answer": answer}


# ----- the cards on the home screen -----

_weather = {"at": 0.0, "data": None}


@app.get("/api/weather")
def weather():
    if not settings.WEATHER_API_KEY:
        return {"city": settings.WEATHER_CITY, "available": False}
    if _weather["data"] and time.time() - _weather["at"] < 900:
        return _weather["data"]
    import httpx
    try:
        r = httpx.get("https://api.openweathermap.org/data/2.5/weather",
                      params={"q": settings.WEATHER_CITY, "appid": settings.WEATHER_API_KEY,
                              "units": "metric"}, timeout=6)
        j = r.json()
        data = {"available": True, "city": settings.WEATHER_CITY,
                "temp": round(j["main"]["temp"]), "min": round(j["main"]["temp_min"]),
                "max": round(j["main"]["temp_max"]), "humidity": j["main"]["humidity"],
                "summary": j["weather"][0]["main"], "icon": j["weather"][0]["icon"]}
        _weather.update(at=time.time(), data=data)
        return data
    except Exception as exc:
        print(f"[WEATHER] {exc}", flush=True)
        return _weather["data"] or {"city": settings.WEATHER_CITY, "available": False}


# ----- Kindergarten content, straight from kg_content.py -----

@app.get("/api/kg")
def kg():
    return kgdata.content()


class KgCheckIn(BaseModel):
    fn: str
    args: list = []


@app.post("/api/kg/check")
def kg_check(body: KgCheckIn):
    """kg_content's own marking: heard_spelling, matches_answer, number_matches..."""
    try:
        return kgdata.check(body.fn, body.args)
    except (ValueError, IndexError, TypeError) as exc:
        raise HTTPException(400, f"Cannot check that ({exc}).")


@app.get("/api/kg/test")
def kg_test(kind: str = "en"):
    """kg_content.test_questions: five questions, as the device draws them."""
    return {"questions": kgdata.test_questions(kind)}


class KgAskIn(BaseModel):
    profile_id: str
    question: str
    history: list = []


@app.post("/api/kg/ask")
def kg_ask(body: KgAskIn, request: Request):
    """kg.kg_answer_doubt: the child stopped a lesson to ask something."""
    limits.per_minute("turn", limits.visitor_of(request), settings.TURNS_PER_MINUTE)
    limits.daily("turns", settings.DAILY_TURN_CAP)
    profile = _require_profile(body.profile_id, request)
    question = " ".join((body.question or "").split())[:400]
    if not question:
        return {"answer": ""}
    history = [{"role": h.get("role"), "content": str(h.get("content"))[:600]}
               for h in body.history[-6:]
               if isinstance(h, dict) and h.get("role") in ("user", "assistant")]
    messages = ([{"role": "system", "content": liza_kit.constant("kg.py", "KG_DOUBT_PROMPT")}]
                + history
                + [{"role": "user", "content": f"{profile['name'] or 'A child'} asks: {question}"}])
    try:
        answer = brain.complete(messages, max_tokens=180).strip()
    except Exception as exc:
        print(f"[KG] Could not answer the doubt ({exc}).", flush=True)
        answer = ""
    return {"answer": answer}


# ----- the browser files -----

if settings.SERVE_FRONTEND and os.path.isdir(settings.FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=settings.FRONTEND_DIR, html=True), name="frontend")
