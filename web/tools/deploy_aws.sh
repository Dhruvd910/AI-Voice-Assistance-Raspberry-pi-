#!/bin/bash
# Publish Liza's website to its AWS server (Lightsail "liza-web", Mumbai):
# pages, media and API together behind Caddy at https://mynobi.in.
#
#   bash web/tools/deploy_aws.sh
#
# Builds the same files as the Vercel build (pages in public/, backend and the
# device modules in server/), adds web/aws/ (Dockerfile, compose, Caddyfile),
# writes the server's .env from Liza's own keys, copies it all over and
# rebuilds. The server's Postgres keeps its data between deploys.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WEB="$ROOT/web"
OUT="$WEB/build/liza-aws"
HOST="${LIZA_AWS_HOST:-3.108.162.179}"
KEY="${LIZA_AWS_KEY:-$HOME/.ssh/liza-web.pem}"
SSH=(ssh -i "$KEY" -o StrictHostKeyChecking=accept-new "ubuntu@$HOST")

# Pages and backend, exactly as the cloud build makes them; apiBase "" means
# the API is on the same address as the pages.
LIZA_BUILD_DIR="$OUT" LIZA_API_BASE="" bash "$WEB/tools/build_vercel.sh" >/dev/null
rm -f "$OUT/index.py" "$OUT/vercel.json" "$OUT/.vercelignore"
cp "$OUT/requirements.txt" "$OUT/server/requirements.txt"
cp "$WEB/aws/Dockerfile" "$WEB/aws/docker-compose.yml" "$WEB/aws/Caddyfile" "$OUT/"

# The keys the backend reads, taken from Liza's .env; never printed.
python3 - "$ROOT/.env" "$OUT/.env" <<'PY'
import os, secrets, sys
wanted = ["OPENROUTER_API_KEY", "GROQ_API_KEY", "GROQ_STT_KEYS", "GROQ_STT_MODEL",
          "CARTESIA_API_KEY", "CARTESIA_API_KEYS", "CARTESIA_VOICE_ID", "CARTESIA_MODEL", "CARTESIA_SPEED",
          "LLM_MODEL", "FIREBASE_API_KEY", "TEKURIOUS_API_KEY", "GOOGLE_WEB_CLIENT_ID", "SESSION_SECRET", "WEATHER_API_KEY", "WEATHER_CITY", "FAL_KEY", "IMAGINE_API_KEY"]
found = {}
# Liza's own keys first, then the website's own where it has them
# (~/.config/liza-web/web.env, e.g. a Cartesia key just for the website).
for path in (sys.argv[1], os.path.expanduser("~/.config/liza-web/web.env")):
    if not os.path.exists(path):
        continue
    for line in open(path, encoding="utf-8"):
        key, sep, value = line.strip().partition("=")
        if sep and key in wanted:
            found[key] = value
found["ALLOWED_ORIGINS"] = ("https://mynobi.in,https://www.mynobi.in,https://3-108-162-179.sslip.io,"
                            "https://liza-tutor-web.web.app,https://liza-tutor-web.firebaseapp.com")
found["SERVE_FRONTEND"] = "0"
# The database password stays the one the server already has.
found["DB_PASSWORD"] = os.environ.get("DB_PASSWORD") or secrets.token_urlsafe(24)
with open(sys.argv[2], "w", encoding="utf-8") as out:
    out.writelines(f"{k}={v}\n" for k, v in found.items())
os.chmod(sys.argv[2], 0o600)
PY
# Keep the password the server's database was made with.
OLD_PW="$("${SSH[@]}" "grep -s '^DB_PASSWORD=' liza-web/.env | cut -d= -f2-" || true)"
if [ -n "$OLD_PW" ]; then
  sed -i "s|^DB_PASSWORD=.*|DB_PASSWORD=$OLD_PW|" "$OUT/.env"
fi

echo "Copying $(du -sh "$OUT" | cut -f1) to $HOST"
rsync -az --delete -e "ssh -i $KEY -o StrictHostKeyChecking=accept-new" \
  --exclude .vercel "$OUT/" "ubuntu@$HOST:liza-web/"
"${SSH[@]}" "cd liza-web && sudo docker compose up -d --build --remove-orphans && sudo docker compose restart caddy && sudo docker image prune -f >/dev/null"
echo "Live: https://3-108-162-179.sslip.io (https://mynobi.in once its DNS points at $HOST)"
