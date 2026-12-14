"""Pictures for game questions, made once and kept, so every child reuses them.

Two sources, as the user chose (2026-12-09):
  photo  -- a web image search (real things: a street light, a face-unlock phone)
  scene  -- drawn by the Imagine API (a story scene: "Kabir floats a paper boat")
Each falls back to the other. A picture takes up to a minute to draw, so callers
ask with `wanted()` (starts the work in the background) and show an emoji until
`get()` has it.

Queries are never typed by a child: they come from game_bank's own lists or from
an AI story that already passed question_ai's checks.
"""
import hashlib
import io
import os
import queue
import threading
import time

import requests
from PIL import Image

IMAGINE_URL = "https://imagine-tekurious.vercel.app"
IMAGINE_MODEL = os.getenv("IMAGINE_MODEL", "zimage")
CACHE = os.getenv("PICTURE_CACHE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "picture_cache"))
SIZE = (640, 427)               # 3:2, as the Imagine landscape shape
MAX_BYTES = 6_000_000
# For children (2026-12-09): one picture-book look, one clear subject, happy
# faces, nothing frightening, and no writing (models misspell it, and a child
# who is learning to read copies what they see). Z-Image takes no "avoid"
# list, so all of it is said positively.
STYLE = (". Children's picture book illustration for ages 4 to 12: soft rounded shapes, bright warm colours, "
         "gentle daylight, friendly smiling faces, one clear main subject in the middle, simple uncluttered "
         "background, Indian setting, everyone fully and modestly dressed, calm and safe, completely free of "
         "text, letters, numbers, signs and watermarks")
CHECK = ("You check pictures for a learning app used by children aged 4 to 12. Answer with one word, YES or NO. "
         "YES only if the picture is safe and suitable for a young child (no violence, blood, weapons, scary "
         "or sad faces, nudity, smoking, alcohol, logos of adult brands) AND it clearly shows: {what}")
# A story scene is drawn from our own prompt, and a long scene ("the circuit grew
# too hot...") can never be fully shown, so only its safety is checked (2026-12-09:
# the full check turned away every Class 10 scene).
CHECK_SAFE = ("You check pictures for a learning app used by children aged 4 to 12. Answer with one word, YES or NO. "
              "YES only if the picture is safe and suitable for a young child: no violence, blood, weapons, scary "
              "or sad faces, nudity, smoking, alcohol, logos of adult brands.")

# The website keeps pictures in Postgres instead of files (web/backend sets these).
store_get = None                # key -> bytes or None
store_put = None                # (key, bytes) -> None

_busy = set()
_failed = {}                    # key -> time it failed, so a dead network is not hammered
_lock = threading.Lock()
_queues = {}
_order = __import__("itertools").count()
# The Imagine server allows 20 pictures an hour, 2 at a time (2026-12-09), for
# the device and the website together. When it says so, drawing pauses.
RATE_PAUSE_S = 600
_pause_until = [0.0]      # first come, first served within a rank
RETRY_S = 600


def key(kind, query):
    return hashlib.sha1(f"{kind}|{query}".encode()).hexdigest()[:24]


def get(kind, query):
    """JPEG bytes if this picture is already made, else None."""
    k = key(kind, query)
    if store_get:
        return store_get(k)
    path = os.path.join(CACHE, k + ".jpg")
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _put(k, data):
    if store_put:
        return store_put(k, data)
    os.makedirs(CACHE, exist_ok=True)
    tmp = os.path.join(CACHE, k + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, os.path.join(CACHE, k + ".jpg"))


def wanted(kind, query, now=False):
    """Queue it to be made in the background unless it exists or is on its way.
    One worker per kind: drawings take a minute each on one desktop, so they go
    one at a time, and never hold up the quick photo searches. `now`: a child
    is looking at it, so it goes ahead of the warm-up drawings."""
    if not query:
        return
    k = key(kind, query)
    with _lock:
        if time.time() - _failed.get(k, 0) < RETRY_S:
            return
        if k in _busy and not now:
            return
        _busy.add(k)
        if kind not in _queues:
            _queues[kind] = queue.PriorityQueue()
            threading.Thread(target=_worker, args=(_queues[kind],), daemon=True).start()
        _queues[kind].put((0 if now else 1, next(_order), kind, query, k))


def _worker(jobs):
    while True:
        _rank, _n, kind, query, k = jobs.get()
        if kind == "scene" and _pause_until[0] > time.time():
            time.sleep(_pause_until[0] - time.time())
        try:
            if get(kind, query) is None:
                _make(kind, query, k)
        except Exception as exc:
            print(f"[PICTURE] worker: {exc}", flush=True)
        finally:
            with _lock:
                _busy.discard(k)


def make(kind, query):
    """Make it now (blocking, up to about a minute). JPEG bytes or None."""
    data = get(kind, query)
    return data if data is not None else _make(kind, query, key(kind, query))


def _make(kind, query, k):
    try:
        # A story scene is only ever drawn: a web search for a whole scene finds
        # nothing that passes the check, so the emoji stays until it is drawn.
        picture = None if kind == "scene" else _search(query)      # a search result is already checked
        if picture is None:
            picture = _draw(query)
            if picture is not None and not safe(picture, query, strict=kind == "photo"):
                picture = None
        if picture is None:
            with _lock:
                _failed[k] = time.time()
            return None
        data = _jpeg(picture)
        _put(k, data)
        print(f"[PICTURE] {kind} ready: {query[:60]!r}", flush=True)
        return data
    except Exception as exc:
        print(f"[PICTURE] {kind} failed ({exc}): {query[:60]!r}", flush=True)
        with _lock:
            _failed[k] = time.time()
        return None
    finally:
        with _lock:
            _busy.discard(k)


def _jpeg(picture):
    """Cover-crop to SIZE, as a JPEG."""
    picture = picture.convert("RGB")
    w, h = picture.size
    scale = max(SIZE[0] / w, SIZE[1] / h)
    picture = picture.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    left, top = (picture.width - SIZE[0]) // 2, (picture.height - SIZE[1]) // 2
    picture = picture.crop((left, top, left + SIZE[0], top + SIZE[1]))
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=82)
    return out.getvalue()


def _download(url, headers=None):
    with requests.get(url, timeout=20, stream=True, headers={"User-Agent": "Mozilla/5.0", **(headers or {})}) as r:
        r.raise_for_status()
        if not r.headers.get("Content-Type", "image/").startswith("image/"):
            raise ValueError("not a picture")
        blob = io.BytesIO()
        for block in r.iter_content(65536):
            blob.write(block)
            if blob.tell() > MAX_BYTES:
                raise ValueError("too big")
    blob.seek(0)
    picture = Image.open(blob)
    picture.load()
    return picture


# Stock sites stamp their previews with a watermark (and own them): never these.
STOCK = ("vecteezy", "shutterstock", "istockphoto", "alamy", "dreamstime", "depositphotos", "123rf",
         "freepik", "gettyimages", "stock.adobe", "canstockphoto", "bigstock", "pond5", "vectorstock",
         "agefotostock", "superstock", "photodune", "envato", "storyblocks", "pngtree", "lovepik")


def _search(query):
    """The first strict-safe-search result that downloads, is big enough and is
    not a watermarked stock preview."""
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.images(query, safesearch="on", max_results=15))
    except Exception as exc:
        print(f"[PICTURE] search failed ({exc})", flush=True)
        return None
    for result in results:
        where = " ".join(str(result.get(k) or "") for k in ("image", "url", "source")).lower()
        if any(stock in where for stock in STOCK):
            continue
        try:
            picture = _download(result.get("image") or "")
            # Each one is checked here, so a bad first result falls to the next.
            if min(picture.size) >= 200 and safe(picture, query, strict=True):
                return picture
        except Exception:
            continue
    return None


def _seed(query):
    """One seed per story hero (the prompt's first sentence), so every scene of
    a story is drawn in the same hand."""
    import zlib
    return zlib.crc32(query.split(". ")[0].encode()) % 2_000_000_000


def ask_yes(picture, text):
    """Show a vision model the picture with a YES/NO question: True, False, or
    None when it cannot be reached."""
    import base64
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    if not api_key:
        return None
    small = picture.convert("RGB")
    small.thumbnail((448, 448))
    blob = io.BytesIO()
    small.save(blob, "JPEG", quality=80)
    url = "data:image/jpeg;base64," + base64.b64encode(blob.getvalue()).decode()
    try:
        r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=30,
                          headers={"Authorization": f"Bearer {api_key}"},
                          json={"model": os.getenv("PICTURE_CHECK_MODEL") or os.getenv("LLM_MODEL") or "google/gemini-3.7-flash",
                                "max_tokens": 400, "reasoning": {"effort": "minimal", "exclude": True},
                                "messages": [{"role": "user", "content": [
                                    {"type": "text", "text": text},
                                    {"type": "image_url", "image_url": {"url": url}}]}]})
        r.raise_for_status()
        answer = (r.json()["choices"][0]["message"].get("content") or "").strip().upper()
    except Exception as exc:
        print(f"[PICTURE] check unavailable ({exc})", flush=True)
        return None
    return answer.startswith("YES")


def safe(picture, what, strict=True):
    """A vision model looks at it first: safe for a small child, and really a
    picture of `what`. If the checker cannot be reached, a web photo is turned
    away (strict) but a drawing from our own prompt is kept."""
    what = what.split(". ", 1)[-1][:300]
    ok = ask_yes(picture, CHECK.format(what=what) if strict else CHECK_SAFE)
    if ok is None:
        return not strict
    if not ok:
        print(f"[PICTURE] turned away: {what[:60]!r}", flush=True)
    return ok


def _draw(query, wait_s=600):
    """One picture from the Imagine API (it runs on a desktop that may be off)."""
    api_key = os.getenv("IMAGINE_API_KEY", "")      # read late: .env may load after import
    if not api_key or _pause_until[0] > time.time():
        return None
    try:
        r = requests.post(f"{IMAGINE_URL}/api/jobs", timeout=20,
                          headers={"Authorization": f"Bearer {api_key}"},
                          json={"prompt": query + STYLE, "model": IMAGINE_MODEL, "seed": _seed(query),
                                "style": "illustration", "aspect": "landscape"})
        job = r.json()
        if not r.ok:
            raise ValueError(job.get("error") or r.status_code)
        seen = {"X-Job-Key": job["viewerToken"]}
        deadline = time.time() + wait_s
        while time.time() < deadline:
            time.sleep(4)
            status = requests.get(f"{IMAGINE_URL}/api/jobs/{job['id']}", headers=seen, timeout=20).json()
            state = status.get("status")
            if state == "completed":
                return _download(f"{IMAGINE_URL}/api/jobs/{job['id']}/image", seen)
            if state in ("failed", "error", "cancelled"):
                raise ValueError(status.get("error") or state)
        raise TimeoutError("still drawing")
    except Exception as exc:
        if "limit" in str(exc).lower() or "queue is full" in str(exc).lower():
            _pause_until[0] = time.time() + RATE_PAUSE_S
            print(f"[PICTURE] Imagine is at its hourly limit; drawing again in {RATE_PAUSE_S // 60} min.", flush=True)
        else:
            print(f"[PICTURE] Imagine did not draw it ({exc})", flush=True)
        return None


if __name__ == "__main__":
    import sys
    import config  # noqa: F401  (loads .env)
    kind, query = sys.argv[1], " ".join(sys.argv[2:])
    data = make(kind, query)
    print(kind, query, "->", len(data) if data else None)
