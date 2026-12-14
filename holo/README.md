# 3D Explorer (trial)

A JARVIS-style interactive 3D viewer for Liza. When a student asks about
something the catalogue has, a **Visualize in 3D** button appears beside her
answer. Tapping it, or saying "yes" or "visualize the heart", opens a full-screen
Three.js scene. In it the student can turn, zoom, tap parts, read about them,
hide or isolate them, cut the model open, take a guided tour, and ask Liza about
the part they picked. **Back** (or saying "close") returns to the conversation.

This is a **trial**: it lives in this folder plus a few small hooks, and it can
be switched off or removed in a minute (see [Rollback](#rollback)).

## How it fits into Liza

```
voice / touch ─► ai_loop (assistant.py) ─► holo_bridge.try_command ─► voice commands, no LLM
                     │                                   (open, zoom, hide, tour, close)
                     ├─► LLM answer (unchanged)
                     └─► holo_bridge.after_reply ─► "Visualize in 3D" button (catalog.match)
button tapped ─► actions.run_offer ─► bridge.open_model ─► controller.Explorer
                                                            ├─ server.py   127.0.0.1, per-run token
                                                            └─ Chromium --kiosk ─► viewer/ (Three.js)
viewer ─► /api/state (what's selected) ─► actions.on_board_line ─► the LLM's ON_BOARD context
viewer ─► /api/ask ─► bridge._ask ─► assistant.memory_completion (OpenRouter) ─► spoken + shown
```

**Why Chromium and not Tk:** Liza is Tkinter, and Tk can't host WebGL. pywebview
would add GTK and WebKit on top of Tk. Chromium is already installed, draws
WebGL on the Pi 5's GPU, and in kiosk mode covers the screen like Liza's own
full-screen views. Liza's window is never touched. When the viewer closes, the
bridge re-asks openbox to make Liza full screen and active; without that, the
taskbar came back over her.

**Why HTTP long-poll and not WebSockets:** the viewer needs a few requests and one
stream of commands. The standard library does that. Nothing extra is installed,
and nothing listens beyond loopback.

**What the browser can and can't do.** It holds no API keys. It talks only to
`127.0.0.1` with a random per-run token, and the Host header must be loopback.
It receives catalogue ids and actions from a fixed list, never code, paths or URLs.
The LLM can only *choose* a model id from the catalogue (`schemas.validate_plan`).
Anything else is dropped. Pages are served with a strict CSP: no inline script
except the import map, which is allowed by its hash.

## Files

| file | what it does |
|---|---|
| `bridge.py` | **every join to Liza**: button, voice commands, ON_BOARD line, Ask-Liza, focus back to Liza on close |
| `controller.py` | the server + Chromium window as one object; viewer state; narration |
| `server.py` | the loopback HTTP API and static files |
| `catalog.py` | loads and validates `catalog/*.json`; topic and part matching |
| `schemas.py` | validation of manifests, LLM plans and viewer actions; trusted hosts |
| `assets.py` | bundled / downloaded files, bounded LRU cache, disk checks |
| `catalog/*.json` | one manifest per model |
| `settings.json` | cache limit, free-space reserve, timeouts, models pinned for offline |
| `viewer/` | `index.html`, `app.js` (UI), `scene_manager.js`, `model_loader.js`, `interaction.js`, `labels.js`, `guided.js`, `procedural.js`, `styles.css` |
| `viewer/vendor/three/` | **three.js r170 (0.170.0)**, MIT. `three.module.min.js`, OrbitControls, GLTFLoader, DRACOLoader + decoder, BufferGeometryUtils, all served locally |
| `tools/import_engine.py` | builds the anatomy manifests from the 3D engine's own and checks every mesh name |
| `tests/test_holo.py` | 33 unit tests (no network, browser or Liza needed) |
| `__main__.py` | `python -m holo …`: list, open, selftest, cache, clear-cache, install, verify |

Hooks outside this folder: `actions.py` (import, `set_offers`, `run_offer`,
`_WHICH`, `on_board_line`) and `assistant.py` (import, the fast path before the
3D engine's, `after_reply` after the topic button).

## Running it

Nothing to install: Python's standard library, the Chromium already on the Pi,
and the vendored three.js.

```bash
liza restart                                    # Liza picks up the hooks
.venv/bin/python -m holo list                   # what the catalogue has, and what is downloaded
.venv/bin/python -m holo open heart_bp3d_v1     # just the viewer, without Liza (Ctrl-C closes)
.venv/bin/python -m holo selftest --download    # load every model, select, focus, measure fps
.venv/bin/python -m unittest holo.tests.test_holo
```

Try saying: *"Explain photosynthesis"* (then tap **Visualize in 3D**),
*"Visualize the human heart"*, *"zoom in on the left ventricle"*, *"start the tour"*,
*"next"*, *"what does this part do?"*, *"hide the outer layer"*, *"look inside the
mitochondria"*, *"switch to the solar system"*, *"close"*.

The existing APIs need no new configuration. Ask-Liza and the LLM plan use
`assistant.memory_completion`, which is the same OpenRouter key, model and
provider pin as her replies. Speech goes through her normal Cartesia queue. STT is
unchanged.

**Off switch:** `HOLO_ENABLED=0` in `.env`, then `liza restart`. Every hook then
does nothing.

## On screen

- **Talking to Liza while a model is open:** her microphone keeps working as usual
  (wake word, or the **Talk** button top right, which is her Speak button). The
  button follows her: **Talk** → **Listening…** → **Thinking…** → a red **Stop**
  while she speaks (her own Stop button, which the viewer covers). What she heard
  and what she says appear as captions above the bottom bar. Questions about the
  model ("what does this part do?") are answered with the picked part in mind.
- Top: **‹ Back**, the title, and a badge saying honestly what it is: *Real 3D model*,
  *3D schematic*, *Animated diagram* or *Picture only*. Then **ⓘ**: source,
  licence, attribution, reference, and the model's honesty note.
- Bottom: **⌂** home view · **− +** zoom · **⟳ Turn / ✥ Move** (one finger turns or
  pans; the resistive panel has no pinch) · **Labels** · **Show all** · **▶ Tour** ·
  **⋯** (Cut open / See inside, Pull apart, Fade others, Animate, model controls
  such as *True sizes* or *Lower control rods*).
- Tapping a part highlights it and opens the panel: name, description, job,
  facts, key terms, **Zoom to it**, **Only this**, **Hide**, **Look inside ›**
  (nested models), **Ask Liza**, and **‹ parent** to go back up.
- Labels: major parts first, more as you zoom in. They're placed so they don't
  overlap, and a label that would collide is left out.

## Adding a model

1. **Find a file you may use.** Check the licence page itself, not a summary.
   Free-to-view isn't the same as free to download, change and redistribute.
   Prefer GLB under 10 MB with named parts.
2. **Check it has parts.** `python3 -c "import json,struct;b=open('x.glb','rb').read();n=struct.unpack('<I',b[12:16])[0];print([x.get('name') for x in json.loads(b[20:20+n])['nodes']])"`.
   One node means the model is shown **whole only**: leave `components` empty and
   say so in `fidelity_note`. Never invent parts it doesn't have.
3. **Write `catalog/<model_id>.json`** (copy `perseverance_nasa_v1.json` for a
   remote file, or `heart_bp3d_v1.json` for one shipped with the engine).
   - `asset.kind: "remote"` needs `url` (on a host and repository listed in
     `schemas.TRUSTED_HOSTS` / `TRUSTED_PREFIXES`; pin it to a commit),
     `sha256` and `size_bytes`. `"bundled"` takes a `path` under
     `3d_education_engine/assets`. `"procedural"` names a builder in
     `viewer/procedural.js`.
   - `draco: true` if `extensionsUsed` lists `KHR_draco_mesh_compression`.
   - `license`: id, url, attribution, source.
4. **Run** `.venv/bin/python -m holo install <id>`, then `verify` (it checks every
   `mesh_names` entry against the file), then `selftest --only <id>`
   (`missing: []` means every component resolved to real meshes).

### Components, labels and tours

```json
{"id": "left_ventricle", "label": "Left ventricle", "label_hi": "बायाँ निलय",
 "mesh_names": ["left_ventricle"], "description": "…", "function": "…",
 "facts": ["…"], "terms": ["…"], "aliases": ["lv"], "color": "#c0392b",
 "parent_id": null, "major": true, "outer": false, "nested_model": null}
```

- `mesh_names`: GLB node names. Several nodes can make one component, and every
  mesh under a named node belongs to it. A child component (with a `parent_id`)
  claims its own meshes first, so a tap lands on the most specific part.
- `major` shows the label at the home view; others appear on zoom-in.
  `outer` marks skins that *See inside* fades and *Cut open* clips.
- `groups`: named sets of ids ("valves", "cameras") that voice commands can use.
- `guided`: steps of `{"component_id": <id or "whole">, "say": "…", "say_hi": "…"}`.
  Liza speaks the step's own text; the browser only names the step number.
- `cutaway`: `clip_plane`, `transparent_outer` or none. `explode: true` only for
  separate solid parts. On schematics with pipes between parts it looks broken.
- Descriptions must be accurate and suitable for the age group. Add a `reference`.

## Cache and storage

- Downloads go to `~/.cache/liza-holo/assets/`, never into the source tree, with
  an `index.json`. The limit is `cache_limit_mb` (500, or `HOLO_CACHE_MB` in
  `.env`). Least-recently-used models are evicted first; models listed in
  `installed` are never evicted.
- A download is refused if it would leave less than `min_free_mb` (2 GB) free. It
  goes to `<id>.part`, is checked for size, sha256 and the glTF-2 header, then
  renamed. A `.part` left by a crash is deleted at start-up. Clean-up only touches
  files the cache wrote.
- `python -m holo cache` shows usage, free disk and the browser profile size.
  `clear-cache` removes downloads, `--all` removes installed ones too, and
  `--browser` wipes the viewer's Chromium profile.
- The profile under `~/.cache/liza-holo/chromium-profile` is kept small by
  `--disable-component-update`. Without it, Chromium filled the profile with
  121 MB of extras in one afternoon. With it, the profile stays at 4–9 MB.

## The models (verified 2026-10-15)

50 models. **Which viewer answers:** if the question or "show me X in 3D" names
something below, the new explorer opens. Anything else (molecules, simulations,
the plant cell, DNA, layers of the Earth, geometry solids) goes to Liza's older
3D view, exactly as before.

| subject | models | source and licence | parts |
|---|---|---|---|
| Human body | heart, brain, skeleton, **respiratory system**, **digestive system**, **excretory system**, **eye** | BodyParts3D © DBCLS, **CC BY 4.0**, built by the 3D engine from the database (`3d_education_engine/biology/anatomy_systems.py`) | 15 / 16 / 27 / 8 / 12 / 7 / 7 |
| Cells and body fluids | animal cell → mitochondrion, blood cells | drawn in code (schematics) | 11 → 6, 4 |
| Planets and moons | Earth, Moon, Mars, Venus, Jupiter, Saturn, Neptune, Pluto, Europa | **NASA** global maps on a sphere (texture download 0.2–3 MB), tilt and spin shown | 1 each |
| Spacecraft | Perseverance, **Ingenuity**, Hubble, JWST, ISS, Apollo Lunar Module, Saturn V, Voyager, Cassini, Gemini, Skylab, Juno, Kepler, Spitzer, Galileo, spacesuit | **NASA 3D Resources**, "free and without copyright" (no endorsement) | Perseverance 19, Ingenuity 5, others whole |
| Museum scans | woolly mammoth, Triceratops, trilobite, shark, Apollo 11 Command Module, Bell X-1, Space Shuttle Discovery, Chandra X-ray Observatory | **Smithsonian 3D**, each object's Open Access record checked: **CC0** | whole (single scans) |
| Stars and galaxies | **black hole** (event horizon, photon sphere, spinning accretion disk, lensed light, jets) and the **Milky Way** (bulge, bar, spiral arms, Sagittarius A*, the Sun, halo) | drawn in code, clearly marked as schematics | 5 / 6 |
| Physics, chemistry, earth science | carbon atom, nuclear power plant, water cycle, photosynthesis, solar system | drawn in code | 6 / 11 / 7 / 8 / 9 |

- NASA files are pinned to commit `11ebb4e`; Smithsonian files to their 3D
  package ids. Every file has a sha256 in its manifest and is refused if it
  changes.
- Models whose files only have exporter names ("group13", "pCylinder1") are
  shown **whole** -- parts are never guessed.
- `tools/import_web.py` re-downloads and re-checks all web models;
  `tools/import_engine.py` regenerates the anatomy entries from the engine.
- Orientation: BodyParts3D and some scans are Z-up; each manifest's
  `view.up` / `view.from` stands them up and picks the first viewpoint.
- Looked at and **not** added: Smithsonian's Wright Flyer and Davenport motor
  (their download links are broken); NIH 3D (no public API, per-model licences,
  mostly STL); Sketchfab (needs an account key).

## Test results

**All measured on this Raspberry Pi 5 (8 GB)**: 800×480 display, ADS7846
resistive touch, X11 + openbox, Chromium 154.0.8037.57, three.js r170. No
development machine was used.

| what | result |
|---|---|
| Chromium cold start → model on screen | 0.92–1.03 s |
| switching model in the open viewer | 0.15 s |
| opening a model on the device (12 of them) | 46–107 ms |
| frame rate, every model except the rover | 56–60 fps (heaviest: skeleton, 124k triangles, 59 fps) |
| Perseverance (200k triangles, 24 textures) | 36–38 fps → **56–59 fps** after replacing glass "transmission" with plain transparency |
| downloads (first open) | Hubble 1.7 MB 4.1 s · JWST 1.0 MB 1.3 s · Perseverance 4.9 MB 4.8 s |
| tap → select + focus | 14–96 ms; the rover 160–290 ms |
| 45 scene changes (3 rounds × 15 models) | geometry back to baseline after every unload; JS heap 7–54 MB with no upward trend; system RAM +112 MB over the run |
| browser memory | 1.2–1.3 GB peak, summed over all Chromium processes (counts shared pages more than once) |
| offline (downloads blocked) | on-device models open; a not-downloaded one shows "the internet did not answer" after 10 s with Try again / Back; no partial file left |
| LLM failure | panel says Liza couldn't answer; the model keeps working (unit test) |
| CPU busy (simulated speech load) | 56–59 fps |
| Liza's real `ai_loop` (typed turns, real OpenRouter) | photosynthesis button → "yes, visualize it" opened it → "show me the chloroplasts" (no LLM) → "what does this part do?" answered about chloroplasts → close → "visualize the human heart" → focus, tour, narration → question answered → close → "visualize a water pump" → honest refusal |
| window stacking | viewer covers Liza; after close, Liza is full screen again with no taskbar (checked with a full-screen Tk stand-in) |
| all 50 models (`selftest --download`) | every one loads, no missing parts, 52–60 fps; first download of a Smithsonian scan 4–14 s (their server), NASA 0.4–1.3 s, cached after that |
| routing through Liza's real loop | "show me the lungs in 3D" → new viewer without asking the LLM; "a 3D model of a plant cell", "methane in 3D" → her older 3D view |
| unit tests | 36 pass |

**Not tested yet:** a finger on the real panel (the tests drove the viewer
programmatically and by synthetic events), speech actually playing out of the
speaker while the viewer runs (simulated with CPU load and silent audio
instead), and the full Liza process with her own window, rather than the stand-in.

## Known limitations

- One finger only: the resistive panel can't pinch. Zoom is the **− +** buttons;
  **Turn/Move** switches what a drag does.
- Each open of the Perseverance model leaves about one renderer-internal texture
  behind (3 after 45 scene changes). Geometry and heap don't grow.
- While the viewer is open, anything Liza draws on her own board is hidden behind
  it. She's told to answer in words while it's open.
- The LLM itself is not told the explorer's catalogue; requests for a 3D model of a
  catalogue topic are caught before it (bridge.try_command), and other questions
  get the **Visualize in 3D** button.
- Voice commands are English plus a few Hindi words (दिखाओ, छुपाओ, बंद करो, आगे,
  पीछे). Other Hindi phrasing goes to the LLM as a question.
- Part names in Hindi exist only where `label_hi` is filled in (the cell, the
  solar system and some others).
- Schematics are simplified. Each one says so on screen and in **ⓘ**.

**Ideas for later:** more BodyParts3D systems (muscles, ear, teeth, reproductive system); more Smithsonian scans once their licences are checked; Hindi
text for every part and tour; keeping Chromium warm to save the 1 s start;
Liza pointing at parts during her own answers (a `[ACTION: holo_do …]` tag).

## Rollback

- **Switch off, keep the code:** `HOLO_ENABLED=0` in `.env`, then `liza restart`.
- **Remove completely:** all of it is on branch `holo-3d-trial`.
  ```bash
  git checkout kg-lessons            # back to the branch before the trial
  git branch -D holo-3d-trial        # only once you're sure
  rm -rf ~/.cache/liza-holo          # downloaded models and the viewer's browser profile
  liza restart
  ```
  If the trial was never committed: `git checkout -- actions.py assistant.py && rm -rf holo`.
