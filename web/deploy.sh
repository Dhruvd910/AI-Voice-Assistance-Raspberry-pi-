#!/bin/bash
# Put Liza's website on Google Cloud: the backend on Cloud Run, the pages on
# Firebase Hosting. Run from the repository root:
#
#     web/deploy.sh PROJECT_ID [REGION]
#
# Needs the gcloud and firebase command-line tools, signed in (Google Cloud
# Shell has both). The one-time setup -- APIs, secrets, the database -- is in
# web/README.md; this script only builds and publishes.
#
# Settings it reads from the environment, all optional:
#   DB_SECRET      Secret Manager name holding WEB_DATABASE_URL  (liza-web-db)
#   SQL_INSTANCE   Cloud SQL connection name PROJECT:REGION:INSTANCE, when
#                  the database is Cloud SQL rather than e.g. Neon
#   LLM_MODEL, WEATHER_CITY, DAILY_TURN_CAP, DAILY_TTS_CHAR_CAP
set -euo pipefail

PROJECT="${1:?usage: web/deploy.sh PROJECT_ID [REGION]}"
REGION="${2:-asia-south1}"
SERVICE="liza-web"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/web/build"

# Fail now rather than after the build: Firebase needs its own sign-in.
if ! firebase projects:list >/dev/null 2>&1; then
  echo "Sign in to Firebase first:  firebase login --no-localhost"
  exit 1
fi

if [ -d "$ROOT/holo" ]; then
  echo "== Exporting the 3D Explorer and its models"
  python3 "$ROOT/web/tools/build_holo.py"
elif [ -f "$ROOT/web/frontend/holo/data/catalog.json" ]; then
  echo "== Using the 3D Explorer files already exported (no holo/ folder here)"
else
  echo "No 3D Explorer files: run web/tools/build_holo.py on the Pi first."
  exit 1
fi

echo "== Assembling the backend"
rm -rf "$BUILD"
mkdir -p "$BUILD/backend/liza" "$BUILD/frontend"
cp "$ROOT"/web/backend/*.py "$ROOT/web/backend/requirements.txt" "$ROOT/web/backend/Dockerfile" \
   "$ROOT/web/backend/holo_manifests.json" "$BUILD/backend/"
# The Liza modules the backend reuses (see web/backend/liza.py).
cp "$ROOT"/{prompts,spoken,kg_content,profiles,store,languages,safety,games,game_bank,question_ai}.py "$BUILD/backend/liza/"

echo "== Deploying $SERVICE to Cloud Run ($REGION)"
SECRETS="OPENROUTER_API_KEY=liza-openrouter:latest,GROQ_API_KEY=liza-groq:latest"
SECRETS+=",CARTESIA_API_KEY=liza-cartesia:latest,CARTESIA_VOICE_ID=liza-cartesia-voice:latest"
SECRETS+=",WEB_DATABASE_URL=${DB_SECRET:-liza-web-db}:latest"
if gcloud secrets describe liza-weather --project "$PROJECT" >/dev/null 2>&1; then
  SECRETS+=",WEATHER_API_KEY=liza-weather:latest"
fi
ENV_VARS="LLM_MODEL=${LLM_MODEL:-google/gemini-2.5-flash},WEATHER_CITY=${WEATHER_CITY:-Delhi}"
ENV_VARS+=",DAILY_TURN_CAP=${DAILY_TURN_CAP:-1500},DAILY_TTS_CHAR_CAP=${DAILY_TTS_CHAR_CAP:-250000}"
ENV_VARS+=",ALLOWED_ORIGINS=https://$PROJECT.web.app,https://$PROJECT.firebaseapp.com"
EXTRA=()
if [ -n "${SQL_INSTANCE:-}" ]; then
  EXTRA+=(--add-cloudsql-instances "$SQL_INSTANCE")
fi

gcloud run deploy "$SERVICE" --quiet \
  --project "$PROJECT" --region "$REGION" \
  --source "$BUILD/backend" \
  --allow-unauthenticated \
  --min-instances 0 --max-instances 3 \
  --cpu 1 --memory 512Mi --timeout 120 --concurrency 40 \
  --set-secrets "$SECRETS" \
  --set-env-vars "$ENV_VARS" \
  "${EXTRA[@]}"

URL="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format 'value(status.url)')"
echo "   backend: $URL"

echo "== Publishing the pages to Firebase Hosting"
cp -r "$ROOT/web/frontend/." "$BUILD/frontend/"
cat > "$BUILD/frontend/config.js" <<EOF
// Written by deploy.sh: the Cloud Run backend this site talks to.
window.LIZA_CONFIG = {
  apiBase: "$URL",
};
EOF
(cd "$ROOT/web" && firebase deploy --only hosting --project "$PROJECT")

echo "== Done: https://$PROJECT.web.app"
