#!/bin/bash
# Assemble Liza's website as one Vercel project in web/build/liza/.
#
#   LIZA_API_BASE=https://liza-pi.example.ts.net bash web/tools/build_vercel.sh
#       Pages only. The backend runs on the Pi (liza-web.service) and the
#       pages call it at that address. This is how the site is set up now.
#
#   bash web/tools/build_vercel.sh
#       Pages and backend on Vercel: public/ plus index.py (FastAPI) and
#       server/. Needs the keys and WEB_DATABASE_URL set in the Vercel project.
#
# Then deploy:  cd web/build/liza && vercel deploy --prod
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WEB="$ROOT/web"
# LIZA_BUILD_DIR picks another folder (another Vercel project), e.g.
# web/build/liza-api for the cloud backend the Firebase pages use.
OUT="${LIZA_BUILD_DIR:-$WEB/build/liza}"
API_BASE="${LIZA_API_BASE:-}"

if [ -d "$ROOT/holo" ]; then
  python3 "$WEB/tools/build_holo.py"
elif [ ! -f "$WEB/frontend/holo/data/catalog.json" ]; then
  echo "No 3D Explorer files: run web/tools/build_holo.py on the Pi first." >&2
  exit 1
fi

python3 "$WEB/tools/build_kg.py"

# Keep .vercel/ (the link to the Vercel project) across rebuilds.
mkdir -p "$OUT"
find "$OUT" -mindepth 1 -maxdepth 1 ! -name .vercel -exec rm -rf {} +
mkdir -p "$OUT/public"

cp -r "$WEB/frontend/." "$OUT/public/"
printf '%s\n' \
  '// Written by tools/build_vercel.sh: where the backend is.' \
  'window.LIZA_CONFIG = {' \
  "  apiBase: \"$API_BASE\"," \
  '};' > "$OUT/public/config.js"
printf '%s\n' '.env*' '.vercel' > "$OUT/.vercelignore"

if [ -n "$API_BASE" ]; then
  # Pages only: no Python here, so Vercel must not look for a FastAPI app.
  python3 - "$WEB/tools/vercel/vercel.json" "$OUT/vercel.json" <<'PY'
import json, sys
config = json.load(open(sys.argv[1]))
config = {"framework": None, "buildCommand": "", "installCommand": "",
          "outputDirectory": "public", **config}
json.dump(config, open(sys.argv[2], "w"), indent=2)
PY
  echo "Built $OUT, pages only, backend at $API_BASE ($(du -sh "$OUT" | cut -f1))."
  exit 0
fi

mkdir -p "$OUT/server/liza"
cp "$WEB"/backend/*.py "$WEB/backend/holo_manifests.json" "$WEB/backend/concepts.json" "$WEB/backend/chapters.json" \
   "$WEB/backend/engine_catalog.json" "$OUT/server/"
cp -r "$WEB/backend/fonts" "$OUT/server/"
# The device's own modules: who she is, how she speaks, the KG content, and
# everything that draws on the board (visuals, science, solution, models3d).
# actions.py is only read (its button rules), never imported; viewer3d is
# imported for build_scene, and draws nothing here.
cp "$ROOT"/{prompts,spoken,kg_content,profiles,store,visuals,science,solution,models3d,geometry,whiteboard,config,kg,ui,actions,viewer3d,kg_story_stage,kg_workbook,languages,safety,tracing,games,game_bank,question_ai,pictures,chapter_pack,watching,teach_card}.py "$OUT/server/liza/"
cp "$WEB/backend/requirements.txt" "$OUT/requirements.txt"
cp "$WEB/tools/vercel/index.py" "$OUT/index.py"
cp "$WEB/tools/vercel/vercel.json" "$OUT/vercel.json"
echo "Built $OUT, pages and backend ($(du -sh "$OUT" | cut -f1))."
