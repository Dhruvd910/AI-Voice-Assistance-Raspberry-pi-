#!/bin/bash
# One-time Google Cloud setup for Liza's website. Run it in Google Cloud Shell
# from the unzipped folder (the one holding web/):
#
#     bash web/setup_gcloud.sh PROJECT_ID
#
# It turns on the services the site needs, asks for each key and stores it in
# Secret Manager (typed values are not shown or saved anywhere else), and lets
# Cloud Run read them. Safe to run again: a secret that exists gets a new
# version only if you type a new value.
set -euo pipefail

PROJECT="${1:?usage: bash web/setup_gcloud.sh PROJECT_ID}"

echo "== Using project $PROJECT"
gcloud config set project "$PROJECT" >/dev/null

echo "== Turning on Cloud Run, Cloud Build, Artifact Registry and Secret Manager"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com --project "$PROJECT"

store() {
  local name="$1" prompt="$2" optional="${3:-}"
  local exists=""
  gcloud secrets describe "$name" --project "$PROJECT" >/dev/null 2>&1 && exists=1
  local hint="required"
  [ -n "$exists" ] && hint="Enter keeps the saved one"
  [ -n "$optional" ] && [ -z "$exists" ] && hint="optional, Enter to skip"
  local value=""
  read -r -s -p "$prompt ($hint): " value
  echo
  if [ -z "$value" ]; then
    if [ -z "$exists" ] && [ -z "$optional" ]; then
      echo "   $name is needed. Run this script again when you have it."
      exit 1
    fi
    return
  fi
  if [ -n "$exists" ]; then
    printf '%s' "$value" | gcloud secrets versions add "$name" --data-file=- --project "$PROJECT" >/dev/null
  else
    printf '%s' "$value" | gcloud secrets create "$name" --data-file=- --project "$PROJECT" >/dev/null
  fi
  echo "   saved $name"
}

echo "== Keys (copy them from ~/liza/.env on the Pi)"
store liza-openrouter "OPENROUTER_API_KEY"
store liza-groq "GROQ_API_KEY"
store liza-cartesia "CARTESIA_API_KEY"
store liza-cartesia-voice "CARTESIA_VOICE_ID"
store liza-weather "WEATHER_API_KEY" optional
echo "== The database: paste a PostgreSQL connection string, e.g. from neon.tech"
echo "   (postgresql://user:password@host/dbname?sslmode=require)"
store liza-web-db "WEB_DATABASE_URL"

echo "== Letting Cloud Run read the secrets"
NUMBER="$(gcloud projects describe "$PROJECT" --format 'value(projectNumber)')"
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member "serviceAccount:$NUMBER-compute@developer.gserviceaccount.com" \
  --role roles/secretmanager.secretAccessor --condition=None >/dev/null
# Builds from source run as the same account on new projects.
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member "serviceAccount:$NUMBER-compute@developer.gserviceaccount.com" \
  --role roles/run.builder --condition=None >/dev/null

echo "== Done. Now publish the site:"
echo "   bash web/deploy.sh $PROJECT"
