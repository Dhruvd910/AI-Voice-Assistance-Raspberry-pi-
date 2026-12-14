# Liza on the web

The same Liza, in a browser, for showing her where the Pi can't go. It opens on
**Who's learning today?** (no sign-in), and from there it is the device: the
home screen with TUTOR / CO-TELL / RE-TELL, SPEAK / STOP / SLEEP, the
Transcribe Board, the Chats, and for a KG student the Kindergarten home with its
lessons and the Workbook (all ten pages, Colouring with the 50 pictures).

Every screen is laid out on the device's own 800x480 canvas at `ui.py`'s
positions, with the device's artwork, and the stage is scaled to fit the window.

```
browser (Firebase Hosting)                      backend (Cloud Run)
  web/frontend  ── mic audio, typed text ──►      web/backend  (FastAPI)
   HTML/CSS/JS  ◄── reply, sentence by sentence    ├─ prompts.py, spoken.py, kg_content.py,
   plays her voice, records the mic                │  profiles.py  ← Liza's own modules
                                                   ├─ Groq Whisper   (hearing)
                                                   ├─ OpenRouter     (thinking)
                                                   ├─ Cartesia       (her voice)
                                                   └─ PostgreSQL     (profiles, chats, progress)
```

## What is the same, and what is not

The same: her prompt (`UNIVERSAL_SYSTEM_PROMPT`, the persona, the three modes,
the grade bands, the language rules), the web search, the RE-TELL marking with
its report card, her voice, the KG content, the workbook rules.

Different on the web:

- **The camera and the whiteboard work** (Firebase copy, since 2026-10-17).
  The camera button on the Transcribe Board shows the laptop/phone camera live
  on the board, and each question then carries a picture of that moment
  (the device's CAMERA_LIVE_NOTE). The corner button opens the full-screen
  whiteboard: write or draw, then Ask Liza / Solve it / SPEAK; the page goes
  with the device's BOARD_NOTE, she thinks first, talks through every step,
  and her worked solution is drawn beside the writing.
- **Her own 3D view is here** (Firebase copy, since 2026-10-19). As on the
  device, a reply with no tag still gets **See it in 3D** / **Run the
  simulation** when the question names something that can be shown
  (`backend/model3d.py`, the device's `actions._topic_payload` rules read from
  actions.py). It opens full screen with the device's title, colour key,
  − + Reset Pause, formulas, small print and close, and a still on the board
  after. Models built from shapes (a cube with its formulas, DNA, a neuron,
  the layers of the Earth) and molecules come from the device's own
  models3d/viewer3d data and are drawn with Three.js (`js/model3d.js`): drag
  turns them, orbits and waves move. **The 3D engine's 63 models** (the
  pendulum, projectile motion, the heart) need VTK, so they are recordings
  made on the Pi by `tools/bake_engine.py`, played in the same frame: a spinning
  model turns when dragged by moving through its recording, and each
  simulation's sliders work by playing the recording made nearest to where
  the finger let go (ends, quarters and middle of every slider, one slider at
  a time). When the 3D Explorer has the thing, it opens instead, as on the
  device.
- **No other device actions.** Music, files and the geometry lab stay on the
  device. She is told so (`brain.WEB_ACTIONS`) and says it in one sentence if
  asked.
- **The 3D Explorer is here** (holo/, all 50 models). A question that names
  one of its models puts **Visualize in 3D** under her answer; "show me Mars
  in 3D" opens it straight away; while it is open, "zoom in", "show me the
  left ventricle", "hide the aorta", "start the tour", "next" and "close" work
  by voice without the model (holo/bridge.py's commands, in `js/explorer.js`),
  and any other question is answered with the model and the picked part in
  mind. Talk, Ask Liza and the tour's narration use her voice. The viewer is
  holo/viewer unchanged: `tools/build_holo.py` copies it with every model
  file as static files, and `js/holo-shim.js` answers the calls it would make
  to holo's loopback server.
- **No textbooks.** They cannot be published.
- **Demo students.** Aarav (KG), Meera (3), Kabir (6) and Anaya (10) are
  made-up names; the device's real students never leave it. A visitor can add
  their own; the picker shows the demo students plus the ones *this browser*
  added. Everything visitors add is wiped after `DEMO_RESET_HOURS` (24).
- **Push to talk.** Tap SPEAK (no wake word in a noisy hall). She listens
  again once after answering, as on the device. Tapping SPEAK while she
  listens means "I'm done"; in RE-TELL that is how a recitation ends.
- **Typing.** The keyboard icon on the Transcribe Board, for a hall too loud
  for the microphone.
- **Echo cancelling.** The browser removes her own voice from the microphone,
  which the Pi never could.
- If Cartesia fails (no credits, offline), the browser's own voice reads the
  line, so the demo keeps talking.

## Run it on the Pi

```bash
cd ~/liza/web
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
createdb liza_web          # once
python3 tools/build_holo.py   # once, and after changing holo/ (the 3D Explorer's files)
cd backend && ../.venv/bin/uvicorn app:app --host 0.0.0.0 --port 8090
```

Open `http://<pi-address>:8090`. Keys come from `~/liza/.env`; anything in
`web/.env` overrides them (see `.env.example`). The microphone needs HTTPS or
`localhost`, so from another machine use the deployed site, or type.

Links straight to a screen, handy at a demo:

| | |
|---|---|
| Kabir's home | `#open=home&profile=demo-6` |
| …asking a question at once | `#open=home&profile=demo-6&ask=Why is the sky blue?` |
| …with the 3D Explorer open | `#open=home&profile=demo-6&model=heart_bp3d_v1` |
| Kindergarten home | `#open=kg&profile=demo-kg` |
| Workbook / Colouring | `#open=workbook&profile=demo-kg`, `#open=wb-page&key=colour&profile=demo-kg` |

After changing anything under `UI/` or `Animations/`, rebuild the artwork
(about three minutes on the Pi):

```bash
~/liza/.venv/bin/python ~/liza/web/tools/build_assets.py
```

`web/frontend/assets` is kept in git because the mascot sheets are made from
`Animations/cache`, which only exists on the Pi.

## How it is online now (Vercel + the Pi)

**Link to share: https://liza-three-weld.vercel.app**

```
visitor's browser ──► Vercel (free)            the pages, artwork, 3D models
        │
        └── /api/... ──► https://liza-pi.tailc169fd.ts.net   (Tailscale Funnel)
                              └─► the Pi: liza-web.service, uvicorn on 127.0.0.1:8090
                                    keys from ~/liza/.env, database liza_web
```

- The **backend runs on the Pi** (`liza-web.service`, starts at boot, logs:
  `journalctl -u liza-web -f`). When the Pi is off, the page says Liza is
  offline and offers Try again.
- **Tailscale Funnel** gives the Pi a fixed public HTTPS address with nothing
  opened on the router. Only port 8090 (this backend) is published.
  `tailscale funnel status` shows it; `sudo tailscale funnel --https=443 off`
  takes it offline. `liza-tailscale-watchdog.timer` restarts Tailscale if it
  loses its server twice in a row (the Pi's Wi-Fi changes its IPv6 address
  often, and that once left the address unpublished).
- **Vercel holds only the pages** (no keys, no backend). The backend only
  accepts calls from that site (`ALLOWED_ORIGINS` in `liza-web.service`).
- Opening the page **on the Pi itself**, Chromium asks to "access other
  devices on your local network": there the address is the Pi's own. Visitors
  don't see this.

After changing the website, publish the pages again:

```bash
cd ~/liza && LIZA_API_BASE=https://liza-pi.tailc169fd.ts.net bash web/tools/build_vercel.sh
cd web/build/liza && ~/.local/vercel/node_modules/.bin/vercel deploy --prod --yes
```

After changing the backend: `sudo systemctl restart liza-web`.

### The AWS copy (fastest; since 2026-10-21)

**https://3-108-162-179.sslip.io** now, **https://mynobi.in** once the domain
points here. One Lightsail server in Mumbai (`liza-web`, 2 GB, static IP
3.108.162.179, AWS account shared with other services: touch only resources
tagged `Project=liza-web`). It runs `web/aws/docker-compose.yml`: Caddy
(pages, media, HTTPS certificates), the API, and its own Postgres, so a reply
starts in about 0.15 s instead of up to 10 s on Vercel. sslip.io is a free name
that always means this server's address, so HTTPS (and with it the microphone
and camera) works before the domain does.

Publish after changes: `bash web/tools/deploy_aws.sh` (keys come from
Liza's `.env`; SSH key `~/.ssh/liza-web.pem`).

To finish the domain: verify mynobi.in's WHOIS at GoDaddy (DNS edits are
locked until then), then set its `A @` record to `3.108.162.179`. `www` is
already a CNAME to it, and Caddy gets the certificate by itself.

### The Firebase copy (works with the Pi off)

**https://liza-tutor-web.web.app**: the same pages on **Firebase Hosting**
(free plan, project `liza-tutor-web`), but with a
**cloud backend** instead of the Pi: the Vercel project **`liza-api`**
(https://liza-api.vercel.app, free plan) with its own free **Neon** database
`liza-db`, created through Vercel's marketplace. It holds its own copy of the
API keys and accepts only the Firebase site. So this copy keeps working when
the Pi is off; its students and chats are separate from the Pi copy's.

Publish after changes:

```bash
cd ~/liza && LIZA_BUILD_DIR=$PWD/web/build/liza-api bash web/tools/build_vercel.sh
cd web/build/liza-api && ~/.local/vercel/node_modules/.bin/vercel deploy --prod --yes   # the cloud backend
cd ~/liza && python3 web/tools/deploy_firebase.py                                        # the Firebase pages
```

(The firebase command-line tool cannot sign in on this Pi, so
`deploy_firebase.py` publishes through Firebase Hosting's API with the gcloud
sign-in.)


## Put it online (Google Cloud)

The result is a link like `https://PROJECT_ID.web.app` that anyone can open on
a laptop or phone, with nothing to install. Google Cloud rather than AWS
because Firebase Hosting and Cloud Run share one project and one bill, and
Cloud Run scales to zero, so an idle demo costs almost nothing.

Everything is done from **Google Cloud Shell** (shell.cloud.google.com), a
terminal in the browser that already has `gcloud` and `firebase`.

### Once

1. **Firebase project.** At console.firebase.google.com, *Add project*. Note
   its project id. Switch it to the **Blaze** plan (pay as you go): Cloud Run
   and the calls to OpenRouter / Cartesia need it. Set a budget alert in
   Google Cloud billing if you like.
2. **Database.** At neon.tech, create a free project and copy its connection
   string (`postgresql://...?sslmode=require`). The tables are made on the
   first start.
3. **The package.** On the Pi, the zip `web/build/liza-web.zip` is the site,
   the 3D models and the Liza modules the backend needs, without any keys.
   (Rebuild it after changes: see below.) In Cloud Shell, *⋮ → Upload*, pick
   the zip, then:
   ```bash
   unzip -q liza-web.zip && cd liza
   firebase login --no-localhost
   bash web/setup_gcloud.sh PROJECT_ID
   ```
   `setup_gcloud.sh` asks for the OpenRouter, Groq and Cartesia keys and the
   Neon string (paste them from `~/liza/.env` on the Pi; they are stored in
   Secret Manager, never in the files).

### Every time

```bash
bash web/deploy.sh PROJECT_ID          # region defaults to asia-south1 (Mumbai)
```

The first deploy takes about five minutes (it builds the backend image). It
ends with the link to share.

To send an updated site: rebuild the zip on the Pi, upload it to Cloud Shell
again, unzip it over the old folder, and run `deploy.sh` again.

```bash
cd ~/liza && rm -rf /tmp/liza-zip && mkdir -p /tmp/liza-zip/liza \
  && cp prompts.py spoken.py kg_content.py profiles.py store.py /tmp/liza-zip/liza/ \
  && rsync -a --exclude .venv --exclude build --exclude __pycache__ --exclude .env web /tmp/liza-zip/liza/ \
  && (cd /tmp/liza-zip && zip -qr ~/liza/web/build/liza-web.zip liza)
```

Using Cloud SQL instead of Neon: create a PostgreSQL instance with a database
`liza_web`, store
`postgresql://USER:PASSWORD@/liza_web?host=/cloudsql/PROJECT:REGION:INSTANCE`
as the database string, and run `SQL_INSTANCE=PROJECT:REGION:INSTANCE bash web/deploy.sh PROJECT_ID`.

## Cost and limits

Every visitor costs OpenRouter, Groq and Cartesia money. The backend limits
each visitor (by IP) to `TURNS_PER_MINUTE` (8) questions and `TTS_PER_MINUTE`
(90) spoken sentences, and all visitors together to `DAILY_TURN_CAP` (1500)
questions and `DAILY_TTS_CHAR_CAP` (250,000) spoken characters a day. Past a
cap the page says to come back tomorrow. Set them as environment variables
(or before running `deploy.sh`).

## Files

| file | what it is |
|---|---|
| `backend/app.py` | the API: profiles, a conversation turn (streamed), voice, KG content |
| `backend/brain.py` | Liza's prompt filled for the web, and her reply cut into sentences |
| `backend/voice.py` | Groq Whisper in, Cartesia out |
| `backend/db.py` | the tables, the demo students, the 24-hour wipe |
| `backend/limits.py` | per-visitor and daily limits |
| `backend/liza.py` | where the device's modules are imported from |
| `frontend/js/screens/` | the screens: `profiles`, `home`, `kg`, `workbook` |
| `frontend/js/voice.js` | the microphone (with an end-of-speech detector) and the speaker |
| `tools/build_assets.py` | copies and converts the device's artwork |
| `tools/build_holo.py` | the 3D Explorer and its 50 models as static files (48 MB, not in git; `deploy.sh` runs it) |
| `frontend/js/explorer.js`, `frontend/js/holo-shim.js` | the 3D Explorer on the page, and the stand-in for holo's server |
| `backend/explorer.py` | Ask Liza about a part, and what the explorer shows as her on-screen context |
| `backend/model3d.py`, `frontend/js/model3d.js` | her own 3D view: the topic button, the scene, and drawing it |
| `aws/`, `tools/deploy_aws.sh` | the AWS server: Docker, Caddy, Postgres, and publishing to it |
| `tools/bake_engine.py` | records the 3D engine's models and every slider stop as looping videos (`frontend/media3d/`, about 30 MB, not in git) and writes `backend/engine_catalog.json`; run with the engine's `.venv/bin/python`, `--takes` for the sliders |
| `deploy.sh`, `firebase.json` | Cloud Run + Firebase Hosting |
