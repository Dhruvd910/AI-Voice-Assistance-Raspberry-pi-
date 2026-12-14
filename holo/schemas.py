"""What a manifest, a plan and a viewer action are allowed to look like.

Everything the LLM or a manifest says passes through here before it is acted
on. The rule is the same throughout: ids are short lowercase words, actions
come from a fixed list, paths and URLs are checked against fixed roots and
hosts. Nothing here ever builds a shell command or loads code.
"""

import os
import re
from urllib.parse import urlparse

SCHEMA_VERSION = 1
RE_ID = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")
RE_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
RE_SHA256 = re.compile(r"^[0-9a-f]{64}$")

# The honest ladder, best first. The viewer prints which one it is showing.
VIS_TYPES = ("interactive_3d", "schematic_3d", "animated_diagram", "static_illustration")
ASSET_KINDS = ("bundled", "remote", "procedural")
FORMATS = ("glb",)
# A remote picture (a NASA planet map) that a procedural builder wraps onto
# a shape. Only with a builder: a texture on its own is not a model.
TEXTURE_FORMATS = ("jpg",)
# What a viewer can be told to do, by voice, by the LLM's plan, or by a guided
# step. Anything else is dropped.
ACTIONS = ("load_model", "show_labels", "hide_labels", "focus_component", "select_component",
           "hide_component", "show_component", "isolate_component", "show_all", "reset_view",
           "zoom_in", "zoom_out", "cutaway_on", "cutaway_off", "explode_on", "explode_off",
           "guided_start", "guided_next", "guided_prev", "guided_stop", "play_animation",
           "stop_animation", "close")
# Hosts a remote asset may come from. A manifest naming any other host is
# rejected when the catalogue loads, not when the download starts.
TRUSTED_HOSTS = ("raw.githubusercontent.com", "3d-api.si.edu")
# Paths under those hosts that are trusted: NASA's 3D Resources repository,
# and the Smithsonian's 3D packages (each entry's CC0 status is checked
# against its Open Access record before it goes in the catalogue).
TRUSTED_PREFIXES = ("/nasa/NASA-3D-Resources/", "/content/document/3d_package:")
MAX_REMOTE_BYTES = 40 * 1024 * 1024


class Invalid(ValueError):
    pass


def check_id(value, what="id"):
    if not isinstance(value, str) or not RE_ID.match(value):
        raise Invalid(f"bad {what}: {value!r}")
    return value


def clean_text(value, limit=600):
    """Plain text for a label or a panel: no control characters, bounded."""
    if not isinstance(value, str):
        return ""
    value = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", value).strip()
    return value[:limit]


def trusted_url(url):
    try:
        parts = urlparse(url)
    except Exception:
        return False
    return (parts.scheme == "https" and parts.hostname in TRUSTED_HOSTS
            and any(parts.path.startswith(p) for p in TRUSTED_PREFIXES)
            and ".." not in parts.path and not parts.query and not parts.fragment)


def inside(root, path):
    """`path` resolved, if it lies under `root`; else None. No symlink escapes."""
    root = os.path.realpath(root)
    full = os.path.realpath(os.path.join(root, path))
    return full if full.startswith(root + os.sep) else None


def validate_manifest(m, bundled_root):
    """A cleaned copy of manifest `m`, or Invalid. `bundled_root` is the only
    directory a bundled asset may live under."""
    if not isinstance(m, dict) or m.get("schema") != SCHEMA_VERSION:
        raise Invalid("not a schema-1 manifest")
    out = {"schema": SCHEMA_VERSION}
    out["model_id"] = check_id(m.get("model_id"), "model_id")
    out["topic_id"] = check_id(m.get("topic_id"), "topic_id")
    out["title"] = clean_text(m.get("title"), 80) or out["model_id"]
    out["title_hi"] = clean_text(m.get("title_hi"), 80)
    out["subject"] = clean_text(m.get("subject"), 40)
    out["topic"] = clean_text(m.get("topic"), 80)
    out["summary"] = clean_text(m.get("summary"), 400)
    out["aliases"] = [clean_text(a, 60).lower() for a in m.get("aliases") or [] if clean_text(a, 60)]
    # "layers of the earth" names the Earth but is not a question about the
    # globe; a phrase here stops the alias from matching.
    out["not_when"] = [clean_text(a, 60).lower() for a in m.get("not_when") or [] if clean_text(a, 60)]
    vt = m.get("visualization_type")
    if vt not in VIS_TYPES:
        raise Invalid(f"{out['model_id']}: bad visualization_type {vt!r}")
    out["visualization_type"] = vt
    out["fidelity_note"] = clean_text(m.get("fidelity_note"), 300)

    asset = m.get("asset") or {}
    kind = asset.get("kind")
    if kind not in ASSET_KINDS:
        raise Invalid(f"{out['model_id']}: bad asset kind {kind!r}")
    a = {"kind": kind}
    if kind == "bundled":
        if asset.get("format") not in FORMATS:
            raise Invalid(f"{out['model_id']}: bundled asset must be glb")
        full = inside(bundled_root, asset.get("path") or "")
        if not full:
            raise Invalid(f"{out['model_id']}: bundled path escapes {bundled_root}")
        a.update(path=asset["path"], format="glb", full_path=full)
    elif kind == "remote":
        fmt = asset.get("format")
        if fmt not in FORMATS + TEXTURE_FORMATS:
            raise Invalid(f"{out['model_id']}: remote asset must be glb or a jpg texture")
        if fmt in TEXTURE_FORMATS:
            a["builder"] = check_id(asset.get("builder"), "builder")
        if not trusted_url(asset.get("url") or ""):
            raise Invalid(f"{out['model_id']}: untrusted url {asset.get('url')!r}")
        if not RE_SHA256.match(asset.get("sha256") or ""):
            raise Invalid(f"{out['model_id']}: remote asset needs a sha256")
        size = asset.get("size_bytes")
        if not isinstance(size, int) or not 0 < size <= MAX_REMOTE_BYTES:
            raise Invalid(f"{out['model_id']}: size_bytes missing or over the limit")
        a.update(url=asset["url"], sha256=asset["sha256"], size_bytes=size, format=fmt)
    else:
        a["builder"] = check_id(asset.get("builder"), "builder")
    a["draco"] = bool(asset.get("draco"))
    out["asset"] = a

    lic = m.get("license") or {}
    if not clean_text(lic.get("id")):
        raise Invalid(f"{out['model_id']}: licence id is required")
    out["license"] = {k: clean_text(lic.get(k), 300) for k in
                      ("id", "url", "attribution", "source", "source_url")}
    out["reference"] = clean_text(m.get("reference"), 300)

    comps, seen = [], set()
    for c in m.get("components") or []:
        cid = check_id(c.get("id"), "component id")
        if cid in seen:
            raise Invalid(f"{out['model_id']}: duplicate component {cid}")
        seen.add(cid)
        colour = c.get("color") or ""
        comps.append({
            "id": cid,
            "label": clean_text(c.get("label"), 60) or cid,
            "label_hi": clean_text(c.get("label_hi"), 60),
            "mesh_names": [clean_text(n, 80) for n in c.get("mesh_names") or [] if clean_text(n, 80)],
            "description": clean_text(c.get("description"), 500),
            "function": clean_text(c.get("function"), 300),
            "facts": [clean_text(f, 200) for f in (c.get("facts") or [])[:4] if clean_text(f, 200)],
            "terms": [clean_text(t, 40) for t in (c.get("terms") or [])[:6] if clean_text(t, 40)],
            "aliases": [clean_text(t, 60).lower() for t in c.get("aliases") or [] if clean_text(t, 60)],
            "color": colour if RE_COLOUR.match(colour) else "",
            "parent_id": c.get("parent_id") if c.get("parent_id") in seen else None,
            "major": bool(c.get("major", True)),
            "outer": bool(c.get("outer")),
            "nested_model": c.get("nested_model") if isinstance(c.get("nested_model"), str)
            and RE_ID.match(c.get("nested_model")) else None,
        })
    out["components"] = comps
    out["selectable"] = bool(comps)
    ids = {c["id"] for c in comps}
    out["groups"] = {check_id(g, "group"): [i for i in members if i in ids]
                     for g, members in (m.get("groups") or {}).items()}
    out["group_aliases"] = {g: [clean_text(a, 60).lower() for a in names if clean_text(a, 60)]
                            for g, names in (m.get("group_aliases") or {}).items() if g in out["groups"]}
    out["guided"] = [{"component_id": s["component_id"], "say": clean_text(s.get("say"), 300),
                      "say_hi": clean_text(s.get("say_hi"), 300)}
                     for s in m.get("guided") or []
                     if isinstance(s, dict) and (s.get("component_id") in ids or s.get("component_id") == "whole")]
    cut = m.get("cutaway") or {}
    out["cutaway"] = cut.get("type") if cut.get("type") in ("clip_plane", "transparent_outer", "explode") else None
    # Pulling apart only makes sense for separate solid parts (organs, a
    # cell's organelles) -- a schematic with pipes between parts falls apart.
    out["explode"] = bool(m.get("explode"))
    out["animations"] = [clean_text(a, 60) for a in m.get("animations") or []][:30]
    out["scale_note"] = clean_text(m.get("scale_note"), 300)
    # Which axis is up in the file (BodyParts3D and some scans are Z-up; the
    # viewer is Y-up) and which side to look from at first.
    view = m.get("view") or {}
    out["view"] = {"up": view.get("up") if view.get("up") in ("y", "z", "-z", "x", "-x") else "y",
                   "from": view.get("from") if view.get("from") in ("front", "side", "left", "back", "top", "above", "three_quarter")
                   else "three_quarter"}
    out["verification"] = {k: clean_text(str(v), 300) for k, v in (m.get("verification") or {}).items()}
    return out


def public_manifest(m):
    """What the browser is given: no filesystem paths, no download URLs."""
    asset = {k: v for k, v in m["asset"].items() if k in ("kind", "builder", "draco", "format", "size_bytes")}
    return {**{k: v for k, v in m.items() if k != "asset"}, "asset": asset}


def validate_action(action, manifest=None):
    """{"action": ..., "component_id": ...} cleaned, or None."""
    if not isinstance(action, dict) or action.get("action") not in ACTIONS:
        return None
    out = {"action": action["action"]}
    cid = action.get("component_id")
    if cid is not None:
        if not isinstance(cid, str) or not RE_ID.match(cid):
            return None
        if manifest is not None and cid not in {c["id"] for c in manifest["components"]} \
                and cid not in (manifest.get("groups") or {}):
            return None
        out["component_id"] = cid
    if action.get("model_id") is not None:
        if not isinstance(action["model_id"], str) or not RE_ID.match(action["model_id"]):
            return None
        out["model_id"] = action["model_id"]
    return out


def validate_plan(plan, catalog):
    """An LLM's structured plan, checked against the catalogue: the cleaned
    plan, or None. A model id the catalogue does not have is never passed on."""
    if not isinstance(plan, dict):
        return None
    model_id = plan.get("model_id")
    if model_id not in catalog:
        return None
    manifest = catalog[model_id]
    out = {"model_id": model_id, "topic_id": manifest["topic_id"],
           "visualization_type": manifest["visualization_type"],
           "language": plan.get("language") if plan.get("language") in ("en", "hi", "hinglish") else "en",
           "explanation": clean_text(plan.get("explanation"), 300)}
    focus = plan.get("focus_component_id")
    out["focus_component_id"] = focus if focus in {c["id"] for c in manifest["components"]} else None
    out["actions"] = [a for a in plan.get("actions") or [] if a in ACTIONS][:6]
    return out
