"""The viewer's only way to talk to Python: a small HTTP server on 127.0.0.1.

Why HTTP and not a WebSocket: the viewer needs a handful of requests and one
stream of commands, and a long-poll (GET /api/events waits up to 20 s for the
next command) does that with the standard library alone. Nothing to install,
nothing listening beyond loopback.

Every /api/ call carries the per-run token (X-Holo-Token), the Host header
must be the loopback address (no DNS rebinding), and request bodies are
small JSON. Files are served from two places only: the viewer's own folder,
and model files looked up BY MODEL ID -- a path never comes from a request.
"""

import base64
import hashlib
import json
import mimetypes
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import assets, catalog, schemas

VIEWER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer")
MAX_BODY = 16 * 1024
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("model/gltf-binary", ".glb")


class Hub:
    """Commands waiting for the viewer, and what the viewer last reported."""

    def __init__(self):
        self._cond = threading.Condition()
        self._events = []           # (seq, dict)
        self._seq = 0
        self.state = {}
        self.reports = []
        self.progress = {}          # model_id -> (got, size)

    def push(self, event):
        with self._cond:
            self._seq += 1
            self._events.append((self._seq, event))
            self._events = self._events[-50:]
            self._cond.notify_all()
            return self._seq

    def since(self, seq, wait):
        deadline = time.time() + wait
        with self._cond:
            while True:
                fresh = [(s, e) for s, e in self._events if s > seq]
                if fresh or time.time() >= deadline:
                    return fresh, self._seq
                self._cond.wait(max(0.05, deadline - time.time()))

    @property
    def seq(self):
        return self._seq


class Handler(BaseHTTPRequestHandler):
    server_version = "liza-holo"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):      # the log is Liza's, keep it quiet
        if os.getenv("HOLO_HTTP_LOG"):
            print("[HOLO-HTTP] " + fmt % args, flush=True)

    # ---------- plumbing ----------
    @property
    def app(self):
        return self.server.app

    def _send(self, code, body, ctype="application/json", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _token_ok(self):
        return secrets.compare_digest(self.headers.get("X-Holo-Token", ""), self.app.token)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("body too large")
        data = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(data, dict):
            raise ValueError("body must be an object")
        return data

    def _static(self, rel):
        rel = rel.lstrip("/") or "index.html"
        full = schemas.inside(VIEWER_DIR, rel)
        if not full or not os.path.isfile(full):
            return self._send(404, {"error": "not found"})
        with open(full, "rb") as f:
            data = f.read()
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        extra = None
        if rel.endswith(".html"):
            # The one inline script is the import map; it is allowed by its
            # hash, so nothing else inline can run.
            hashes = " ".join(
                "'sha256-" + base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode() + "'"
                for m in re.finditer(rb'<script type="importmap">(.*?)</script>', data, re.S))
            extra = {"Content-Security-Policy":
                     f"default-src 'self'; script-src 'self' 'wasm-unsafe-eval' {hashes}; "
                     "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                     "connect-src 'self' data: blob:; worker-src 'self' blob:; "
                     "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"}
        self._send(200, data, ctype, extra)

    def _prepare(self, mid):
        """Download if needed, and answer in words: the viewer shows this
        sentence, where a failed file fetch would only give a status code."""
        m = catalog.get(mid)
        if not m:
            return self._send(404, {"error": "I don't know that model"})
        hub = self.app.hub
        try:
            assets.manager().ensure(m, progress=lambda got, size: hub.progress.__setitem__(mid, (got, size)))
        except assets.DownloadError as exc:
            return self._send(503, {"error": str(exc)})
        finally:
            hub.progress.pop(mid, None)
        return self._send(200, {"ok": True})

    def _model_file(self, mid):
        m = catalog.get(mid)
        if not m:
            return self._send(404, {"error": "unknown model"})
        hub = self.app.hub
        try:
            path = assets.manager().ensure(
                m, progress=lambda got, size: hub.progress.__setitem__(mid, (got, size)))
        except assets.DownloadError as exc:
            return self._send(503, {"error": str(exc)})
        finally:
            hub.progress.pop(mid, None)
        size = os.path.getsize(path)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg" if m["asset"]["format"] == "jpg" else "model/gltf-binary")
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(262144)
                if not chunk:
                    break
                self.wfile.write(chunk)

    # ---------- routes ----------
    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "bad host"})
        url = urlparse(self.path)
        path = url.path
        if not path.startswith("/api/"):
            return self._static(path)
        if not self._token_ok():
            return self._send(403, {"error": "bad token"})
        q = parse_qs(url.query)
        if path == "/api/events":
            since = int((q.get("since") or ["0"])[0] or 0)
            fresh, last = self.app.hub.since(since, wait=20)
            return self._send(200, {"events": [e for _, e in fresh], "seq": last})
        if path == "/api/catalog":
            return self._send(200, {"models": [assets.describe(m) for m in catalog.load().values()]})
        if path == "/api/cache":
            return self._send(200, assets.manager().usage())
        m = re.match(r"^/api/model/([a-z0-9_]{1,64})(/file|/progress|/prepare)?$", path)
        if m:
            mid, tail = m.group(1), m.group(2)
            if tail == "/file":
                return self._model_file(mid)
            if tail == "/prepare":
                return self._prepare(mid)
            if tail == "/progress":
                got, size = self.app.hub.progress.get(mid, (0, 0))
                return self._send(200, {"got": got, "size": size})
            manifest = catalog.get(mid)
            if not manifest:
                return self._send(404, {"error": "unknown model"})
            return self._send(200, {**schemas.public_manifest(manifest),
                                    "status": assets.manager().status(manifest)})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok() or not self._token_ok():
            return self._send(403, {"error": "forbidden"})
        try:
            body = self._body()
        except (ValueError, json.JSONDecodeError) as exc:
            return self._send(400, {"error": str(exc)})
        path = urlparse(self.path).path
        app = self.app
        if path == "/api/state":
            app.viewer_state(body)
            return self._send(200, {"ok": True})
        if path == "/api/ask":
            return self._send(200, app.ask(body))
        if path == "/api/close":
            threading.Thread(target=app.close, kwargs={"reason": "viewer back button"},
                             daemon=True).start()
            return self._send(200, {"ok": True})
        if path == "/api/liza":
            return self._send(200, app.liza(body))
        if path == "/api/narrate":
            app.narrate(body)
            return self._send(200, {"ok": True})
        if path == "/api/report":
            app.hub.reports.append(body)
            print(f"[HOLO] Viewer report: {json.dumps(body)[:400]}", flush=True)
            return self._send(200, {"ok": True})
        if path == "/api/cache/clear":
            return self._send(200, {"freed": assets.manager().clear()})
        return self._send(404, {"error": "not found"})


class _HTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # The browser closing mid-request (the window shut during a
        # long-poll) is normal, not an error worth a traceback in Liza's log.
        import sys
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class Server:
    def __init__(self, app, port=0):
        self.httpd = _HTTPServer(("127.0.0.1", port), Handler)
        self.httpd.daemon_threads = True
        self.httpd.app = app
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True,
                                       name="holo-http")
        self.thread.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
