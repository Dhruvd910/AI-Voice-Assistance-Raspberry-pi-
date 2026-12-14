"""The explorer as one object: the local server, the Chromium window, and
the conversation between them and Liza.

Why a separate Chromium window and not something inside Tk: Tk cannot host a
WebGL page (no maintained webview binds to it on this Pi), and pywebview
would mean GTK + WebKit on top of Liza's Tk. Chromium is already installed,
draws WebGL on the Pi 5's GPU, and in --kiosk mode covers the screen the way
Liza's own full-screen views do. Closing it puts Liza's screen back exactly
as it was, because Liza's window was never touched.

The browser gets a fresh, throwaway profile under ~/.cache/liza-holo, so it
shares nothing with whoever uses Chromium on this Pi, and it is started in
its own process group so closing it closes every helper it spawned.
"""

import os
import secrets
import signal
import subprocess
import threading
import time

from . import assets, catalog, schemas
from .server import Hub, Server

CHROMIUM = os.getenv("HOLO_BROWSER", "/usr/bin/chromium")


def chromium_args(url):
    """The kiosk window. The profile is throwaway and kept small: without
    --disable-component-update Chromium filled it with 110 MB of extras
    (a speech engine, DRM, suggestion models) the viewer never uses."""
    profile = os.path.join(assets.cache_root(), "chromium-profile")
    os.makedirs(profile, exist_ok=True)
    return [CHROMIUM, "--kiosk", f"--app={url}", f"--user-data-dir={profile}",
            "--no-first-run", "--no-default-browser-check", "--noerrdialogs",
            "--disable-infobars", "--disable-session-crashed-bubble",
            "--disable-component-update", "--disable-background-networking", "--disable-sync",
            "--disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication",
            "--disable-pinch", "--overscroll-history-navigation=0", "--touch-events=enabled",
            "--password-store=basic", "--disk-cache-size=8000000",
            "--autoplay-policy=user-gesture-required",
            "--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--enable-precise-memory-info"]


class Explorer:
    def __init__(self):
        self.token = secrets.token_urlsafe(24)
        self.hub = Hub()
        self.server = None
        self.proc = None
        self.model_id = None
        self._lock = threading.RLock()
        # Set by the bridge: (manifest, component, question, language) -> str
        self.ask_fn = None
        # Set by the bridge: called with the viewer's reported state.
        self.on_state = None
        self.on_close = None
        # Set by the bridge: say this aloud in Liza's voice.
        self.speak_fn = None
        # Set by the bridge: "stop" her talking, or "talk" (her Speak button).
        self.liza_fn = None
        self.language = "en"
        self.opened_at = None

    # ---------- lifecycle ----------
    def start_server(self):
        with self._lock:
            if self.server is None:
                self.server = Server(self, port=int(os.getenv("HOLO_PORT", "0")))
                print(f"[HOLO] Viewer server on 127.0.0.1:{self.server.port}", flush=True)
        return self.server.port

    def url(self, model_id=None, extra=""):
        port = self.start_server()
        q = f"?t={self.token}" + (f"&model={model_id}" if model_id else "") + extra
        return f"http://127.0.0.1:{port}/index.html{q}"

    def is_open(self):
        return self.proc is not None and self.proc.poll() is None

    def open(self, model_id, focus=None, language="en", actions=()):
        """Show this model. Launches the window if it is not up, else tells the
        open viewer to switch. Returns (ok, message)."""
        manifest = catalog.get(model_id)
        if not manifest:
            return False, "unknown model"
        self.language = language
        with self._lock:
            before = self.hub.seq
            self.model_id = model_id
            self.hub.state = {"model_id": model_id}
            event = {"type": "load", "model_id": model_id, "language": language}
            if focus:
                event["focus"] = focus
            self.hub.push(event)
            for a in actions:
                clean = schemas.validate_action({"action": a, "component_id": focus}, manifest)
                if clean and clean["action"] not in ("load_model", "close"):
                    self.hub.push({"type": "action", **clean})
            if self.is_open():
                return True, "switched"
            self._launch(before)
        return True, "opened"

    def _launch(self, since):
        args = chromium_args(self.url(extra="&since=" + str(since)))
        env = dict(os.environ)
        env.setdefault("DISPLAY", ":0")
        self.proc = subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
        self.opened_at = time.time()
        print(f"[HOLO] Chromium started (pid {self.proc.pid}) for {self.model_id}", flush=True)
        threading.Thread(target=self._watch, args=(self.proc,), daemon=True,
                         name="holo-watch").start()

    def _watch(self, proc):
        proc.wait()
        if proc is self.proc:
            print(f"[HOLO] Viewer window gone (exit {proc.returncode})", flush=True)
            self.proc = None
            self.model_id = None
            self.hub.state = {}
            if self.on_close:
                self.on_close()

    def send(self, action, component_id=None):
        """A validated viewer action. False when it is not allowed."""
        manifest = catalog.get(self.model_id) if self.model_id else None
        clean = schemas.validate_action({"action": action, "component_id": component_id}, manifest)
        if not clean or not self.is_open():
            return False
        if clean["action"] == "close":
            self.close("asked to close")
            return True
        self.hub.push({"type": "action", **clean})
        return True

    def say_in_viewer(self, text):
        """Put a line in the viewer's answer box (what she is saying)."""
        if self.is_open():
            self.hub.push({"type": "caption", "text": schemas.clean_text(text, 400)})

    def close(self, reason=""):
        with self._lock:
            proc, self.proc = self.proc, None
            self.model_id = None
            self.hub.state = {}
        if proc and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(4)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            print(f"[HOLO] Viewer closed ({reason})", flush=True)
            if self.on_close:
                self.on_close()

    # ---------- from the viewer ----------
    def viewer_state(self, body):
        mid = body.get("model_id")
        if not (isinstance(mid, str) and catalog.get(mid)):
            return
        manifest = catalog.get(mid)
        ids = {c["id"] for c in manifest["components"]} | set(manifest.get("groups") or {})
        sel = body.get("selected")
        hidden = [h for h in body.get("hidden") or [] if h in ids][:40]
        self.hub.state = {"model_id": mid, "selected": sel if sel in ids else None,
                          "hidden": hidden, "labels": bool(body.get("labels")),
                          "guided_step": body.get("guided_step") if isinstance(body.get("guided_step"), int) else None,
                          "fps": body.get("fps") if isinstance(body.get("fps"), (int, float)) else None}
        self.model_id = mid
        if self.on_state:
            self.on_state(self.hub.state)

    def liza(self, body):
        what = body.get("do")
        if what not in ("stop", "talk") or not self.liza_fn:
            return {"ok": False}
        return {"ok": bool(self.liza_fn(what))}

    def narrate(self, body):
        """A guided step was shown: speak ITS text from the manifest (the
        browser only names the step, it never supplies words to say)."""
        manifest = catalog.get(body.get("model_id")) if isinstance(body.get("model_id"), str) else None
        step = body.get("step")
        if not manifest or not isinstance(step, int) or not 0 <= step < len(manifest["guided"]):
            return
        s = manifest["guided"][step]
        text = (self.language == "hi" and s.get("say_hi")) or s["say"]
        if self.speak_fn and text:
            self.speak_fn(text)

    def ask(self, body):
        mid, cid = body.get("model_id"), body.get("component_id")
        manifest = catalog.get(mid) if isinstance(mid, str) else None
        if not manifest:
            return {"error": "unknown model"}
        comp = next((c for c in manifest["components"] if c["id"] == cid), None)
        question = schemas.clean_text(body.get("question"), 300)
        if not self.ask_fn:
            return {"error": "AI is not connected"}
        try:
            return {"answer": self.ask_fn(manifest, comp, question, self.language)}
        except Exception as exc:
            print(f"[HOLO] Ask failed: {exc}", flush=True)
            return {"error": "I couldn't reach the AI just now. The model still works."}


_explorer = None


def explorer():
    global _explorer
    if _explorer is None:
        _explorer = Explorer()
    return _explorer
