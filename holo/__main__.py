"""Run the explorer on its own, without Liza.

    .venv/bin/python -m holo list                 the catalogue and what is on the device
    .venv/bin/python -m holo open heart_bp3d_v1   open one model full screen (Ctrl-C closes)
    .venv/bin/python -m holo selftest [--rounds N] [--download] [--only a,b]
                                                  load every model, select, focus, measure
    .venv/bin/python -m holo cache                cache usage and free disk
    .venv/bin/python -m holo clear-cache [--all] [--browser]
                                                  delete downloaded models (--all: installed too;
                                                  --browser: the viewer's Chromium profile too)
    .venv/bin/python -m holo install MODEL_ID     download and keep a model for offline use
    .venv/bin/python -m holo verify               check every catalogue mesh name against its file
"""

import argparse
import json
import os
import struct
import sys
import time

from . import assets, catalog
from .controller import chromium_args, explorer


def _mb(n):
    return f"{(n or 0) / 1048576:.1f} MB"


def cmd_list(_):
    for mid, m in sorted(catalog.load().items()):
        d = assets.describe(m)
        print(f"{mid:28} {m['visualization_type']:18} {d['status']:15} {_mb(d['size_bytes']):>9}  "
              f"{len(m['components']):2} parts  {m['title']}")
    for err in catalog.errors():
        print("REJECTED:", err)


def cmd_cache(_):
    u = assets.manager().usage()
    print(json.dumps({**u, "cache": _mb(u["cache_bytes"]), "limit": _mb(u["limit_bytes"]),
                      "free_disk": _mb(u["free_disk_bytes"]),
                      "browser_profile": _mb(u["browser_profile_bytes"])}, indent=1))


def cmd_clear(args):
    print("freed", _mb(assets.manager().clear(include_installed=args.all)), "of downloaded models")
    if args.browser:
        import shutil
        profile = os.path.join(assets.cache_root(), "chromium-profile")
        size = assets._tree_size(profile)
        shutil.rmtree(profile, ignore_errors=True)
        print("freed", _mb(size), "of the viewer's browser profile")


def cmd_install(args):
    m = catalog.get(args.model_id)
    if not m:
        sys.exit(f"unknown model {args.model_id}")
    print(assets.manager().install(m))


def _glb_names(path):
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + n])
    return {node.get("name") for node in j.get("nodes", [])}


def cmd_verify(_):
    bad = 0
    for mid, m in sorted(catalog.load().items()):
        path = assets.manager().local_path(m)
        if m["asset"]["kind"] == "procedural":
            print(f"{mid}: procedural -- checked by the viewer self-test")
            continue
        if not path:
            print(f"{mid}: not on the device, skipped")
            continue
        names = _glb_names(path)
        missing = [f"{c['id']}:{n}" for c in m["components"] for n in c["mesh_names"] if n not in names]
        bad += bool(missing)
        print(f"{mid}: {len(m['components'])} components, "
              + (f"MISSING {missing}" if missing else "all mesh names present"))
    sys.exit(1 if bad else 0)


def cmd_open(args):
    ex = explorer()
    ok, msg = ex.open(args.model_id, focus=args.focus, language=args.lang)
    if not ok:
        sys.exit(msg)
    ex.speak_fn = lambda text: print("[SAY]", text)
    ex.ask_fn = lambda m, c, q, lang: f"(no AI when run alone) {c['description'] if c else m['summary']}"
    try:
        while ex.is_open():
            time.sleep(0.5)
    except KeyboardInterrupt:
        ex.close("Ctrl-C")


def cmd_selftest(args):
    ex = explorer()
    extra = "&selftest=1" + (f"&rounds={args.rounds}") + ("&download=1" if args.download else "") \
        + (f"&only={args.only}" if args.only else "")
    ex.start_server()
    ex.model_id = None
    import subprocess
    started = time.time()
    proc = subprocess.Popen(chromium_args(ex.url(extra=extra)),
                            env={**os.environ, "DISPLAY": os.environ.get("DISPLAY", ":0")},
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    peak_rss = 0
    try:
        while time.time() - started < args.timeout:
            peak_rss = max(peak_rss, _tree_rss(proc.pid))
            if any(r.get("kind") == "selftest_done" for r in ex.hub.reports):
                break
            time.sleep(1)
    finally:
        import signal
        os.killpg(proc.pid, signal.SIGTERM)
    results = [r for r in ex.hub.reports if r.get("kind") in ("selftest_model", "selftest_done", "load_failed")]
    out = {"ran_on": os.uname().nodename, "seconds": round(time.time() - started, 1),
           "browser_peak_rss_mb": round(peak_rss / 1024), "results": results}
    print(json.dumps(out, indent=1))
    if args.save:
        with open(args.save, "w") as f:
            json.dump(out, f, indent=1)


def _tree_rss(pid):
    """Resident memory (KB) of a process and all its children, from /proc."""
    total, group = 0, _pgid(pid)
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return 0
    for p in pids:
        try:
            with open(f"/proc/{p}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
            if int(fields[2]) != group:      # after the name: state, ppid, pgrp
                continue
            with open(f"/proc/{p}/status") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        total += int(line.split()[1])
        except (OSError, ValueError, IndexError):
            continue
    return total


def _pgid(pid):
    try:
        return os.getpgid(pid)
    except OSError:
        return -1


def main():
    ap = argparse.ArgumentParser(prog="python -m holo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("cache").set_defaults(fn=cmd_cache)
    p = sub.add_parser("clear-cache"); p.add_argument("--all", action="store_true")
    p.add_argument("--browser", action="store_true"); p.set_defaults(fn=cmd_clear)
    p = sub.add_parser("install"); p.add_argument("model_id"); p.set_defaults(fn=cmd_install)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    p = sub.add_parser("open"); p.add_argument("model_id"); p.add_argument("--focus")
    p.add_argument("--lang", default="en"); p.set_defaults(fn=cmd_open)
    p = sub.add_parser("selftest"); p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--download", action="store_true"); p.add_argument("--only")
    p.add_argument("--timeout", type=int, default=600); p.add_argument("--save")
    p.set_defaults(fn=cmd_selftest)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
