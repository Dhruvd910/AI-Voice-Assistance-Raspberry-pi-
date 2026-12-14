"""Put the 3D Explorer (holo/) on the website as static files.

    python3 web/tools/build_holo.py          (from the repository root)

holo/ itself is not changed. This copies holo/viewer to web/frontend/holo/,
adds web.html (the same page with js/holo-shim.js in front, which answers the
viewer's /api/ calls from static files and the website instead of holo's
loopback server), and writes every model the catalogue has into
web/frontend/holo/data/:

  catalog.json      the names the website matches questions against
  <id>.json         the manifest the viewer is given (holo's public_manifest)
  <id>.glb / .jpg   the model file, checked against its sha256 by holo's own
                    asset manager (downloaded once into ~/.cache/liza-holo)

and web/backend/holo_manifests.json, the verified text "Ask Liza" answers from.

Everything here is redistributable: NASA 3D Resources (no copyright), the
Smithsonian's CC0 scans, BodyParts3D (CC BY 4.0, credited in the viewer's (i)
panel), and the models drawn in code. Only the Python standard library is used.
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)

from holo import assets, catalog, schemas  # noqa: E402

OUT = os.path.join(REPO, "web", "frontend", "holo")
DATA = os.path.join(OUT, "data")
BACKEND_FACTS = os.path.join(REPO, "web", "backend", "holo_manifests.json")


def main():
    models = catalog.load(force=True)
    if catalog.errors():
        print("Catalogue entries rejected:", *catalog.errors(), sep="\n  ")
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(REPO, "holo", "viewer"), OUT)

    # web.html: the viewer page with the shim loaded first. A classic script
    # runs before any module, so fetch is replaced before app.js asks for it.
    with open(os.path.join(OUT, "index.html"), encoding="utf-8") as handle:
        page = handle.read()
    shim = '<script src="../js/holo-shim.js"></script>\n<script type="module" src="app.js"></script>'
    page, n = re.subn(r'<script type="module" src="app.js"></script>', shim, page)
    if n != 1:
        sys.exit("holo/viewer/index.html no longer loads app.js the way this expects.")
    with open(os.path.join(OUT, "web.html"), "w", encoding="utf-8") as handle:
        handle.write(page)

    os.makedirs(DATA)
    index, facts, total = [], {}, 0
    for mid, m in sorted(models.items()):
        public = {**schemas.public_manifest(m), "status": "cached"}
        kind = m["asset"]["kind"]
        if kind != "procedural":
            path = (m["asset"]["full_path"] if kind == "bundled"
                    else assets.manager().ensure(m))
            ext = "jpg" if m["asset"].get("format") == "jpg" else "glb"
            shutil.copyfile(path, os.path.join(DATA, f"{mid}.{ext}"))
            public["file"] = f"{mid}.{ext}"
            total += os.path.getsize(path)
        with open(os.path.join(DATA, f"{mid}.json"), "w", encoding="utf-8") as handle:
            json.dump(public, handle, ensure_ascii=False)
        index.append({
            "model_id": mid, "title": m["title"], "title_hi": m.get("title_hi") or "",
            "aliases": m["aliases"], "not_when": m.get("not_when", []),
            "has_tour": bool(m["guided"]), "cutaway": bool(m["cutaway"]),
            "components": [{"id": c["id"], "label": c["label"], "label_hi": c.get("label_hi") or "",
                            "aliases": c["aliases"], "nested_model": c.get("nested_model")}
                           for c in m["components"]],
            "groups": list((m.get("groups") or {}).keys()),
            "group_aliases": m.get("group_aliases") or {},
        })
        facts[mid] = {
            "title": m["title"], "visualization_type": m["visualization_type"],
            "summary": m["summary"], "fidelity_note": m["fidelity_note"],
            "groups": m.get("groups") or {},
            "components": [{k: c.get(k) for k in ("id", "label", "description", "function",
                                                   "facts", "parent_id")}
                           for c in m["components"]],
        }
    with open(os.path.join(DATA, "catalog.json"), "w", encoding="utf-8") as handle:
        json.dump(index, handle, ensure_ascii=False)
    with open(BACKEND_FACTS, "w", encoding="utf-8") as handle:
        json.dump(facts, handle, ensure_ascii=False)
    print(f"Wrote {len(models)} models to {DATA} ({total / 1e6:.1f} MB of files).")


if __name__ == "__main__":
    main()
