"""Getting a model's file onto the device, and keeping the cache bounded.

Bundled models (the 3D engine's GLBs) are read where they are. Remote models
are downloaded only when somebody opens one, into a cache under the user's
cache directory -- never into the source tree -- and the cache is held under
a size limit by throwing out whatever was used least recently.

A download goes to <id>.part, is checked (size, sha256, GLB header) and only
then renamed into place, so a half-downloaded file can never be loaded. A
.part left by a crash is deleted at start-up. Cache clean-up only ever
touches files this module wrote: names come from validated model ids, and
nothing outside the cache directory is listed or removed.
"""

import hashlib
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request

from . import catalog, schemas

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(HERE, "settings.json")
DEFAULTS = {"cache_limit_mb": 500, "min_free_mb": 2048, "download_timeout_s": 30,
            "download_retries": 2, "installed": []}


def settings():
    s = dict(DEFAULTS)
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            s.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if os.getenv("HOLO_CACHE_MB", "").isdigit():
        s["cache_limit_mb"] = int(os.environ["HOLO_CACHE_MB"])
    return s


def cache_root():
    base = os.getenv("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "liza-holo")


class DownloadError(Exception):
    pass


class AssetManager:
    def __init__(self, root=None, opener=None):
        self.root = root or os.path.join(cache_root(), "assets")
        self.index_path = os.path.join(self.root, "index.json")
        self._lock = threading.RLock()
        self._busy = {}          # model_id -> Event while downloading
        self._open = opener or urllib.request.urlopen
        os.makedirs(self.root, exist_ok=True)
        self._clean_partials()

    # ---------- the index ----------
    def _read_index(self):
        try:
            with open(self.index_path, encoding="utf-8") as f:
                data = json.load(f)
            return {k: v for k, v in data.items() if schemas.RE_ID.match(k)}
        except (OSError, ValueError):
            return {}

    def _write_index(self, index):
        tmp = self.index_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1)
        os.replace(tmp, self.index_path)

    def _file(self, model_id, fmt="glb"):
        schemas.check_id(model_id, "model_id")
        if fmt not in schemas.FORMATS + schemas.TEXTURE_FORMATS:
            raise ValueError(f"bad format {fmt!r}")
        return os.path.join(self.root, f"{model_id}.{fmt}")

    def _clean_partials(self):
        for name in os.listdir(self.root):
            if name.endswith(".part"):
                try:
                    os.remove(os.path.join(self.root, name))
                    print(f"[HOLO] Removed an unfinished download: {name}", flush=True)
                except OSError:
                    pass

    # ---------- what is here ----------
    def local_path(self, manifest):
        """The file to serve, if it is on the device and intact; else None."""
        asset = manifest["asset"]
        if asset["kind"] == "bundled":
            return asset["full_path"] if os.path.isfile(asset["full_path"]) else None
        if asset["kind"] != "remote":
            return None
        with self._lock:
            index = self._read_index()
            entry = index.get(manifest["model_id"])
            path = self._file(manifest["model_id"], asset["format"])
            if not entry or entry.get("sha256") != asset["sha256"] or not os.path.isfile(path) \
                    or os.path.getsize(path) != entry.get("size"):
                return None
            entry["last_used"] = time.time()
            self._write_index(index)
            return path

    def status(self, manifest):
        """"bundled", "procedural", "cached", "downloading" or "not_downloaded"."""
        kind = manifest["asset"]["kind"]
        if kind != "remote":
            return kind
        if manifest["model_id"] in self._busy:
            return "downloading"
        return "cached" if self.local_path(manifest) else "not_downloaded"

    def usage(self):
        s = settings()
        index = self._read_index()
        used = sum(e.get("size", 0) for e in index.values())
        free = shutil.disk_usage(self.root).free
        return {"cache_bytes": used, "limit_bytes": s["cache_limit_mb"] * 1024 * 1024,
                "free_disk_bytes": free, "min_free_bytes": s["min_free_mb"] * 1024 * 1024,
                "entries": {k: {"size": v.get("size"), "pinned": bool(v.get("pinned")),
                                "last_used": v.get("last_used")} for k, v in index.items()},
                "cache_dir": self.root,
                "browser_profile_bytes": _tree_size(os.path.join(cache_root(), "chromium-profile"))}

    # ---------- making room ----------
    def _evict_for(self, need, keep):
        """LRU eviction until `need` more bytes fit under the limit."""
        limit = settings()["cache_limit_mb"] * 1024 * 1024
        if need > limit:
            raise DownloadError(f"the model ({need // 1024} KB) is bigger than the whole cache limit")
        index = self._read_index()
        used = sum(e.get("size", 0) for e in index.values())
        for mid, entry in sorted(index.items(), key=lambda kv: kv[1].get("last_used", 0)):
            if used + need <= limit:
                break
            if mid == keep or entry.get("pinned"):
                continue
            try:
                os.remove(self._file(mid, entry.get("format", "glb")))
            except FileNotFoundError:
                pass
            used -= entry.get("size", 0)
            del index[mid]
            print(f"[HOLO] Cache full: evicted {mid} ({entry.get('size', 0) // 1024} KB)", flush=True)
        self._write_index(index)
        if used + need > limit:
            raise DownloadError("the cache is full of installed models; clear some first")

    def clear(self, include_installed=False):
        """Remove cached downloads (not installed ones unless asked). Bytes freed."""
        with self._lock:
            index = self._read_index()
            freed = 0
            for mid in list(index):
                if index[mid].get("pinned") and not include_installed:
                    continue
                try:
                    path = self._file(mid, index[mid].get("format", "glb"))
                    freed += os.path.getsize(path)
                    os.remove(path)
                except FileNotFoundError:
                    pass
                del index[mid]
            self._write_index(index)
            self._clean_partials()
            return freed

    # ---------- downloading ----------
    def ensure(self, manifest, progress=None):
        """A local path for this model, downloading it first if needed.
        Raises DownloadError with a sentence a child can be told."""
        path = self.local_path(manifest)
        if path:
            return path
        asset = manifest["asset"]
        if asset["kind"] != "remote":
            raise DownloadError("this model's file is missing from the device")
        mid = manifest["model_id"]
        with self._lock:
            waiter = self._busy.get(mid)
            if waiter is None:
                self._busy[mid] = threading.Event()
        if waiter is not None:
            waiter.wait(120)
            path = self.local_path(manifest)
            if path:
                return path
            raise DownloadError("the download did not finish")
        try:
            return self._download(manifest, progress)
        finally:
            with self._lock:
                self._busy.pop(mid).set()

    def _download(self, manifest, progress):
        s = settings()
        asset, mid = manifest["asset"], manifest["model_id"]
        size = asset["size_bytes"]
        if not schemas.trusted_url(asset["url"]):
            raise DownloadError("that address is not on the trusted list")
        free = shutil.disk_usage(self.root).free
        if free - size < s["min_free_mb"] * 1024 * 1024:
            raise DownloadError(f"not enough free space on the device ({free // 2**20} MB free)")
        with self._lock:
            self._evict_for(size, keep=mid)
        final = self._file(mid, asset["format"])
        part = final + ".part"
        last = None
        for attempt in range(1 + int(s["download_retries"])):
            try:
                started = time.time()
                digest = hashlib.sha256()
                got = 0
                request = urllib.request.Request(asset["url"], headers={"User-Agent": "liza-holo/1"})
                with self._open(request, timeout=s["download_timeout_s"]) as response, \
                        open(part, "wb") as out:
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        got += len(chunk)
                        if got > size:
                            raise DownloadError("the file is bigger than the catalogue says")
                        digest.update(chunk)
                        out.write(chunk)
                        if progress:
                            progress(got, size)
                if got != size:
                    raise DownloadError(f"the download stopped early ({got} of {size} bytes)")
                if digest.hexdigest() != asset["sha256"]:
                    raise DownloadError("the file did not match its checksum")
                with open(part, "rb") as f:
                    head = f.read(8)
                if asset["format"] == "jpg":
                    if head[:3] != b"\xff\xd8\xff":
                        raise DownloadError("the file is not a JPEG picture")
                elif head[:4] != b"glTF" or int.from_bytes(head[4:8], "little") != 2:
                    raise DownloadError("the file is not a glTF 2 model")
                os.replace(part, final)
                with self._lock:
                    index = self._read_index()
                    index[mid] = {"size": size, "sha256": asset["sha256"], "last_used": time.time(),
                                  "format": asset["format"],
                                  "downloaded": time.time(),
                                  "pinned": mid in settings()["installed"]}
                    self._write_index(index)
                print(f"[HOLO] Downloaded {mid}: {size // 1024} KB in {time.time() - started:.1f}s",
                      flush=True)
                return final
            except DownloadError as exc:
                last = exc
                break               # a wrong file does not get better by asking again
            except (urllib.error.URLError, OSError, TimeoutError) as exc:
                print(f"[HOLO] Download attempt {attempt + 1} failed: {exc}", flush=True)
                last = DownloadError("the internet did not answer")
                code = getattr(exc, "code", None)
                if code in (403, 404, 410):
                    break
                time.sleep(1.5 * (attempt + 1) * (3 if code == 429 else 1))
            finally:
                if os.path.exists(part):
                    os.remove(part)
        raise last or DownloadError("the download failed")

    def install(self, manifest):
        """Download and pin a model so it is there offline and never evicted."""
        path = self.ensure(manifest)
        with self._lock:
            index = self._read_index()
            if manifest["model_id"] in index:
                index[manifest["model_id"]]["pinned"] = True
                self._write_index(index)
        return path


def _tree_size(path):
    total = 0
    for dirpath, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, f))
            except OSError:
                pass
    return total


_manager = None


def manager():
    global _manager
    if _manager is None:
        _manager = AssetManager()
    return _manager


def describe(manifest):
    """One line for the catalogue page: what this is and whether it is here."""
    return {"model_id": manifest["model_id"], "title": manifest["title"],
            "visualization_type": manifest["visualization_type"],
            "status": manager().status(manifest),
            "size_bytes": manifest["asset"].get("size_bytes")
            or (os.path.getsize(manifest["asset"]["full_path"])
                if manifest["asset"]["kind"] == "bundled"
                and os.path.isfile(manifest["asset"]["full_path"]) else 0)}


__all__ = ["AssetManager", "DownloadError", "manager", "settings", "describe", "catalog"]
