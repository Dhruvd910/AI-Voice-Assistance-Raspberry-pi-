"""The asset catalogue: every model the explorer may show, read from
holo/catalog/*.json and validated once.

A manifest that fails validation is left out and logged -- it never reaches
the viewer. The catalogue is the only list of model ids anybody (the LLM, a
voice command, a button) can open.
"""

import glob
import json
import os
import re
import threading

from . import schemas

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_DIR = os.path.join(HERE, "catalog")
LIZA_DIR = os.path.dirname(HERE)
# Bundled GLBs may only come from the 3D engine's asset tree.
BUNDLED_ROOT = os.path.join(LIZA_DIR, "3d_education_engine", "assets")

_lock = threading.Lock()
_cache = {"stamp": None, "models": {}, "errors": []}


def _stamp():
    files = sorted(glob.glob(os.path.join(CATALOG_DIR, "*.json")))
    return tuple((f, os.path.getmtime(f)) for f in files)


def load(force=False):
    """{model_id: manifest}. Re-read when a manifest file changes."""
    with _lock:
        stamp = _stamp()
        if not force and stamp == _cache["stamp"]:
            return _cache["models"]
        models, errors = {}, []
        for path, _ in stamp:
            try:
                with open(path, encoding="utf-8") as f:
                    m = schemas.validate_manifest(json.load(f), BUNDLED_ROOT)
                if m["model_id"] in models:
                    raise schemas.Invalid(f"duplicate model_id {m['model_id']}")
                models[m["model_id"]] = m
            except (OSError, ValueError) as exc:
                errors.append(f"{os.path.basename(path)}: {exc}")
                print(f"[HOLO] Catalogue entry rejected: {os.path.basename(path)}: {exc}", flush=True)
        _cache.update(stamp=stamp, models=models, errors=errors)
        return models


def errors():
    load()
    return list(_cache["errors"])


def get(model_id):
    return load().get(model_id)


def _norm(text):
    return " " + re.sub(r"[^\wऀ-ॿ]+", " ", (text or "").lower()).strip() + " "


def match(question):
    """Model ids whose title or aliases appear in `question`, best first.
    Longer names win, so "plant cell" beats "cell"."""
    text = _norm(question)
    hits = []
    for mid, m in load().items():
        if any(_norm(n) in text for n in m.get("not_when", [])):
            continue
        names = [m["title"].lower()] + m["aliases"]
        best = max((len(n) for n in names if n and _norm(n) in text), default=0)
        if best:
            hits.append((best, mid))
    hits.sort(reverse=True)
    if not hits:
        return []
    # Ties at the longest length are genuinely ambiguous; shorter hits are
    # only kept when nothing longer matched the same words.
    top = hits[0][0]
    return [mid for length, mid in hits if length == top]


def find_component(manifest, words):
    """The component (or group) named in `words`: its id, or None."""
    text = _norm(words)
    best = (0, None)
    for c in manifest["components"]:
        for name in [c["label"].lower(), c["id"].replace("_", " ")] + c["aliases"] + (
                [c["label_hi"]] if c["label_hi"] else []):
            n = _norm(name)
            if n.strip() and n in text and len(n) > best[0]:
                best = (len(n), c["id"])
            # "the mitochondria" against "mitochondrion": the stem is enough.
            stem = n.strip()[:-2]
            if len(stem) >= 5 and re.search(r"\b" + re.escape(stem), text) and len(stem) > best[0]:
                best = (len(stem), c["id"])
    for group in manifest.get("groups") or {}:
        for name in [group.replace("_", " ")] + (manifest.get("group_aliases") or {}).get(group, []):
            n = _norm(name)
            if n.strip() and n in text and len(n) > best[0]:
                best = (len(n), group)
    return best[1]
