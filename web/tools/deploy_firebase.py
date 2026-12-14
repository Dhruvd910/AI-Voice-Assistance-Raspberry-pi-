"""Publish Liza's pages to Firebase Hosting, pointed at the backend on the Pi.

    python3 web/tools/deploy_firebase.py [SITE] [API_BASE]

SITE defaults to liza-tutor-web (https://liza-tutor-web.web.app) and API_BASE
to the cloud backend, the Vercel project liza-api (https://liza-api.vercel.app,
with its own free Neon database), so this copy works with the Pi switched
off. Only the pages go to Firebase. (The other copy, on Vercel's `liza`
project, uses the backend on the Pi through Tailscale instead.)

This talks to the Firebase Hosting REST API directly with the gcloud sign-in
(`gcloud auth print-access-token`), because the firebase command-line tool's
own sign-in does not work on this Pi. It does what `firebase deploy --only
hosting` does: create a version with the headers from web/firebase.json, send
the gzipped files Firebase does not already have, finalise, release.
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
ROOT = os.path.dirname(WEB)
OUT = os.path.join(WEB, "build", "firebase")
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
HOSTING = "https://firebasehosting.googleapis.com/v1beta1"

SITE = sys.argv[1] if len(sys.argv) > 1 else "liza-tutor-web"
API_BASE = sys.argv[2] if len(sys.argv) > 2 else "https://liza-api.vercel.app"
PROJECT = os.getenv("FIREBASE_PROJECT", "liza-tutor-web")


def token():
    return subprocess.run([GCLOUD, "auth", "print-access-token"], check=True,
                          capture_output=True, text=True).stdout.strip()


def call(method, url, body=None, raw=None, content_type="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "x-goog-user-project": PROJECT,
        "Content-Type": content_type})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            text = response.read().decode() or "{}"
            return json.loads(text) if text.strip().startswith("{") else {}
    except urllib.error.HTTPError as exc:
        sys.exit(f"{method} {url} failed: {exc.code} {exc.read().decode()[:400]}")


def assemble():
    """The pages, the artwork and the 3D Explorer, with config.js pointed at the Pi."""
    if os.path.isdir(os.path.join(ROOT, "holo")):
        subprocess.run([sys.executable, os.path.join(HERE, "build_holo.py")], check=True)
    subprocess.run([sys.executable, os.path.join(HERE, "build_kg.py")], check=True)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(WEB, "frontend"), OUT)
    with open(os.path.join(OUT, "config.js"), "w") as handle:
        handle.write("// Written by tools/deploy_firebase.py: where the backend is.\n"
                     f'window.LIZA_CONFIG = {{\n  apiBase: "{API_BASE}",\n}};\n')


def main():
    global TOKEN
    assemble()
    TOKEN = token()
    hosting = json.load(open(os.path.join(WEB, "firebase.json")))["hosting"]
    config = {"cleanUrls": hosting.get("cleanUrls", False),
              "headers": [{"glob": h["source"], "headers": {x["key"]: x["value"] for x in h["headers"]}}
                          for h in hosting.get("headers", [])]}
    version = call("POST", f"{HOSTING}/sites/{SITE}/versions", {"config": config})["name"]
    print(f"Version {version.split('/')[-1]}")

    # Every file, gzipped, keyed by the hash of the gzipped bytes.
    files, blobs = {}, {}
    for folder, _dirs, names in os.walk(OUT):
        for name in names:
            if name.startswith("."):
                continue
            full = os.path.join(folder, name)
            with open(full, "rb") as handle:
                packed = gzip.compress(handle.read(), compresslevel=9, mtime=0)
            digest = hashlib.sha256(packed).hexdigest()
            files["/" + os.path.relpath(full, OUT).replace(os.sep, "/")] = digest
            blobs[digest] = packed
    print(f"{len(files)} files ({sum(len(b) for b in blobs.values()) / 1e6:.1f} MB gzipped)")

    needed, upload_url = set(), None
    items = list(files.items())
    for start in range(0, len(items), 1000):
        reply = call("POST", f"{HOSTING}/{version}:populateFiles", {"files": dict(items[start:start + 1000])})
        needed.update(reply.get("uploadRequiredHashes", []))
        upload_url = reply.get("uploadUrl", upload_url)
    print(f"Uploading {len(needed)} new files")
    for n, digest in enumerate(sorted(needed), 1):
        call("POST", f"{upload_url}/{digest}", raw=blobs[digest], content_type="application/octet-stream")
        if n % 50 == 0:
            print(f"  {n}/{len(needed)}")

    call("PATCH", f"{HOSTING}/{version}?update_mask=status", {"status": "FINALIZED"})
    call("POST", f"{HOSTING}/sites/{SITE}/releases?versionName={version}", {})
    print(f"Live: https://{SITE}.web.app (backend {API_BASE})")


if __name__ == "__main__":
    main()
