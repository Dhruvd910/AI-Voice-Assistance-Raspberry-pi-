"""Write the device's concept list (the knowledge graph's concepts, with the
extra keywords store.py matches on) to web/backend/concepts.json, so the
website notes "Topics learned" exactly as actions.note_learning does.

    ~/liza/.venv/bin/python web/tools/build_concepts.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)

import store  # noqa: E402

store._CONCEPT_CACHE = None
pairs = store._concept_keywords()
names = {row["slug"]: row["name"] for row in (store.query("SELECT slug, name FROM concepts") or [])}
out = os.path.join(REPO, "web", "backend", "concepts.json")
with open(out, "w", encoding="utf-8") as handle:
    json.dump({"keywords": pairs, "names": names}, handle, ensure_ascii=False)
print(f"Wrote {len(pairs)} keywords for {len(names)} concepts to {out}.")
