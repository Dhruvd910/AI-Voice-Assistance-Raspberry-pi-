"""Write the Kindergarten content into the pages as frontend/data/kg.json,
so the KG screens open without a round trip to the server.

    python3 web/tools/build_kg.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(WEB, "backend"))
os.environ.setdefault("LIZA_STORE", "0")

import kgdata  # noqa: E402

out = os.path.join(WEB, "frontend", "data", "kg.json")
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w", encoding="utf-8") as handle:
    json.dump(kgdata.content(), handle, ensure_ascii=False, separators=(",", ":"))
print(f"Wrote {out} ({os.path.getsize(out) // 1024} KB).")
