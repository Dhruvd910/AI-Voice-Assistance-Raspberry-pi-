"""Record the 3D engine's models as looping videos for the website.

The engine (3d_education_engine) draws with VTK in its own Python, which no
free host runs, so the website plays recordings of it instead: the same
worker the device uses (app.liza_worker), the same sizes as the device's big
3D view, the same 24 frames a second. A model that spins on the device spins
one whole turn (30 degrees a second, twelve seconds); a simulation runs one
throw, swing or pass and its pause, the way it repeats on the device.

Run with the engine's interpreter, on the Pi:
    3d_education_engine/.venv/bin/python web/tools/bake_engine.py [model_id ...]

Writes web/frontend/media3d/<model_id>.mp4 and .jpg, and
web/backend/engine_catalog.json: the engine's catalogue, cut down to the
models that have a recording, with where it is and the simulation's settings.
"""
import json
import math
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENGINE = os.path.join(ROOT, "3d_education_engine")
WEB = os.path.join(ROOT, "web")
MEDIA = os.path.join(WEB, "frontend", "media3d")
CATALOG_IN = os.path.join(ENGINE, "data", "liza_catalog.json")
CATALOG_OUT = os.path.join(WEB, "backend", "engine_catalog.json")
sys.path.insert(0, ENGINE)
os.chdir(ENGINE)

FPS = 24
SPIN_DEG_PER_S = 30.0               # viewer3d.Renderer.SPIN_DEG_PER_S
# ui.py: BIG_MODEL3D_BOX is the whole width under the title, 360 high; a
# simulation's picture is 236 narrower, for the sliders beside it.
BIG = (800, 360)
SIM = (800 - 236, 360)
LONGEST_S = 16.0
PERIODIC_S = 8.0


def loop_seconds(eng, spins):
    if spins:
        return 360.0 / SPIN_DEG_PER_S
    sim = eng.simulation
    if sim is None:
        animator = getattr(eng, "animator", None)
        length = getattr(animator, "duration", None) if animator else None
        return min(float(length), LONGEST_S) if length and math.isfinite(length) else PERIODIC_S
    if not math.isfinite(sim.duration):
        return PERIODIC_S
    length = sim.duration + (0.0 if sim.loop else sim.END_PAUSE if sim.repeat else 0.0)
    return min(length, LONGEST_S)


def slider_step(param):
    """ui.py _sim_step: the slider's step."""
    step = float(param.get("step") or 0.0)
    if step > 0:
        return step
    raw = (param["max"] - param["min"]) / 100.0
    for nice in (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100):
        if nice >= raw:
            return nice
    return raw


def stops(param):
    """Where a slider is recorded: its ends, its quarters and its middle, in
    whole steps as the slider moves; not where it starts (the main recording)."""
    step = slider_step(param)
    lo, hi = float(param["min"]), float(param["max"])
    found = []
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        value = lo if f == 0 else hi if f == 1 else round((lo + f * (hi - lo)) / step) * step
        value = round(min(hi, max(lo, value)), 6)
        if abs(value - float(param["value"])) > 1e-9 and value not in found:
            found.append(value)
    return found


def record(worker, model_id, info, setting=None, name=None):
    simulation = info.get("kind") == "simulation"
    size = SIM if simulation else BIG
    spins = not simulation
    scene = {"kind": "engine", "model_id": model_id, "title": info.get("name", model_id)}
    reply = worker.run([("show", scene, size)])
    if reply[0] == "error":
        raise RuntimeError(reply[1])
    answer = None
    if setting:
        answer = worker.set_from_slider(setting)
        if not answer.get("handled"):
            raise RuntimeError(answer.get("reason"))
        reply = worker.run([("resize", size)])
    eng = worker.engine
    seconds = loop_seconds(eng, spins)
    frames = max(1, round(seconds * FPS))
    settings = []
    if simulation:
        controls = worker.sim_controls()
        if controls.get("handled"):
            settings = {"params": controls["params"], "measurements": controls["measurements"]}
    name = name or model_id
    out = os.path.join(MEDIA, f"{name}.mp4")
    still = os.path.join(MEDIA, f"{name}.jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    w, h = size
    encoder = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
         "-preset", "veryslow", "-crf", "30", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-an", out], stdin=subprocess.PIPE)
    first = None
    started = time.time()
    for i in range(frames):
        batch = [("tick", 1.0 / FPS)]
        if spins:
            batch.append(("turn", SPIN_DEG_PER_S / FPS, 0.0))
        reply = worker.run(batch) if i else reply
        if reply[0] != "frame":
            reply = worker.run([("resize", size)])
        rgb = reply[3]
        if first is None:
            first = rgb
        encoder.stdin.write(rgb)
    encoder.stdin.close()
    encoder.wait()
    from PIL import Image
    Image.frombytes("RGB", size, first).save(still, quality=82)
    print(f"  {name}: {frames} frames, {seconds:.1f} s, "
          f"{os.path.getsize(out) // 1024} KB, {time.time() - started:.0f} s to record", flush=True)
    done = {"video": f"media3d/{name}.mp4", "still": f"media3d/{name}.jpg",
            "size": list(size), "seconds": round(frames / FPS, 3), "settings": settings}
    if answer:
        done["measurements"] = answer.get("measurements") or {}
        done["title"] = answer.get("board") or ""
    return done


def record_takes(worker, model_id, info, params):
    """A recording per slider stop, every other setting as it starts: the
    page plays the one nearest where the finger let go."""
    takes = []
    for pname, param in params.items():
        for value in stops(param):
            try:
                take = record(worker, model_id, info, f"{pname}={value:g}",
                              f"takes/{model_id}/{pname}={value:g}")
            except Exception as exc:
                print(f"  {model_id} {pname}={value:g}: not recorded ({exc})", flush=True)
                continue
            takes.append({"values": {pname: value}, "video": take["video"], "still": take["still"],
                          "measurements": take.get("measurements", {}),
                          "title": take.get("title", "")})
    return takes


def main():
    os.makedirs(MEDIA, exist_ok=True)
    with open(CATALOG_IN, encoding="utf-8") as handle:
        models = json.load(handle)["models"]
    try:
        with open(CATALOG_OUT, encoding="utf-8") as handle:
            done = json.load(handle)["models"]
    except (OSError, ValueError, KeyError):
        done = {}
    args = sys.argv[1:]
    only_takes = "--takes" in args
    with_takes = only_takes or "--with-takes" in args
    wanted = [a for a in args if not a.startswith("--")] or list(models)
    from app.liza_worker import LizaWorker
    worker = LizaWorker()
    for model_id in wanted:
        info = models[model_id]
        if not only_takes or model_id not in done:
            try:
                baked = record(worker, model_id, info)
            except Exception as exc:
                print(f"  {model_id}: not recorded ({exc})", flush=True)
                continue
            done[model_id] = {**info, **baked, "takes": done.get(model_id, {}).get("takes", [])}
        params = (done[model_id].get("settings") or {}).get("params") or {}
        if with_takes and params:
            done[model_id]["takes"] = record_takes(worker, model_id, info, params)
        # Written as it goes: a long run stopped part-way keeps what it made.
        _write(models, done)
    _write(models, done)


def _write(models, done):
    # Only models that are still in the engine's catalogue and have a file.
    kept = {mid: entry for mid, entry in done.items()
            if mid in models and os.path.isfile(os.path.join(WEB, "frontend", entry["video"]))}
    with open(CATALOG_OUT, "w", encoding="utf-8") as handle:
        json.dump({"models": kept}, handle, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
