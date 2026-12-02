import fnmatch
import hashlib
import json
import threading
import time
from collections import deque
from pathlib import Path

import requests

from system.sysinfo import disk_free, fmt_bytes

API_URL = "https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
FILE_URL = "https://huggingface.co/{repo}/resolve/{rev}/{path}"
MANIFEST_NAME = "install.json"
CHUNK = 1 << 20
MAX_ATTEMPTS = 6


class DownloadCancelled(Exception):
    pass


class DownloadError(Exception):
    pass


class DownloadControl:
    def __init__(self):
        self._paused = threading.Event()
        self._cancelled = threading.Event()

    def pause(self):
        self._paused.set()

    def resume(self):
        self._paused.clear()

    def cancel(self):
        self._cancelled.set()
        self._paused.clear()

    @property
    def paused(self):
        return self._paused.is_set()

    @property
    def cancelled(self):
        return self._cancelled.is_set()


def path_allowed(path, allow, ignore):
    if allow and not any(fnmatch.fnmatch(path, p) for p in allow):
        return False
    if any(fnmatch.fnmatch(path, p) for p in ignore):
        return False
    return True


def sha256_file(path, cancel_check=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK * 4)
            if not block:
                break
            h.update(block)
            if cancel_check:
                cancel_check()
    return h.hexdigest()


def read_manifest(model_dir):
    p = Path(model_dir) / MANIFEST_NAME
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def write_manifest(model_dir, data):
    p = Path(model_dir)
    p.mkdir(parents=True, exist_ok=True)
    tmp = p / (MANIFEST_NAME + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(p / MANIFEST_NAME)


def fetch_file_list(session, repo, revision, allow, ignore):
    url = API_URL.format(repo=repo, rev=revision or "main")
    r = session.get(url, timeout=30)
    if r.status_code in (401, 403):
        raise DownloadError(f"Access denied for {repo} (HTTP {r.status_code}). The repository may require accepting terms or a token.")
    if r.status_code == 404:
        raise DownloadError(f"Repository not found: {repo}")
    r.raise_for_status()
    info = r.json()
    files = []
    for s in info.get("siblings", []):
        p = s["rfilename"]
        if not path_allowed(p, allow, ignore):
            continue
        lfs = s.get("lfs") or {}
        files.append({"path": p, "size": int(s.get("size") or lfs.get("size") or 0), "sha256": lfs.get("sha256")})
    if not files:
        raise DownloadError(f"No files matched for {repo}")
    return info.get("sha") or revision or "main", files


class Downloader:
    def __init__(self, model, target_dir, control, progress_cb=None, log_cb=None, token=""):
        self.model = model
        self.target = Path(target_dir)
        self.control = control
        self.progress_cb = progress_cb or (lambda d: None)
        self.log = log_cb or (lambda s: None)
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "LocalVoiceStudio/1.0"
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        self._done_bytes = 0
        self._completed_bytes = 0
        self._total = 0
        self._samples = deque()
        self._current = ""

    def _check(self):
        if self.control.cancelled:
            raise DownloadCancelled()

    def _emit(self, phase="download"):
        now = time.time()
        self._samples.append((now, self._done_bytes))
        while self._samples and now - self._samples[0][0] > 4:
            self._samples.popleft()
        speed = 0.0
        if len(self._samples) > 1:
            dt = self._samples[-1][0] - self._samples[0][0]
            if dt > 0:
                speed = (self._samples[-1][1] - self._samples[0][1]) / dt
        remaining = max(self._total - self._done_bytes, 0)
        eta = remaining / speed if speed > 1 else None
        self.progress_cb({
            "phase": phase,
            "done": self._done_bytes,
            "total": self._total,
            "speed": speed,
            "remaining": remaining,
            "eta": eta,
            "file": self._current,
            "paused": self.control.paused,
        })

    def _with_retry(self, fn, what):
        last = None
        for attempt in range(MAX_ATTEMPTS):
            self._check()
            try:
                return fn()
            except DownloadCancelled:
                raise
            except DownloadError:
                raise
            except requests.RequestException as e:
                last = e
                wait = min(2 ** attempt, 30)
                self.log(f"{what} failed ({e}). Retrying in {wait}s ({attempt + 1}/{MAX_ATTEMPTS})")
                end = time.time() + wait
                while time.time() < end:
                    self._check()
                    time.sleep(0.25)
        raise DownloadError(f"{what} failed after {MAX_ATTEMPTS} attempts: {last}")

    def run(self):
        self.target.mkdir(parents=True, exist_ok=True)
        sha, files = self._with_retry(
            lambda: fetch_file_list(self.session, self.model.repo, self.model.revision, self.model.allow_patterns, self.model.ignore_patterns),
            "Fetching file list",
        )
        manifest = read_manifest(self.target) or {}
        if manifest.get("repo") != self.model.repo:
            manifest = {"repo": self.model.repo, "files": {}}
        manifest["revision"] = sha
        manifest["complete"] = False
        manifest.setdefault("files", {})
        self._total = sum(f["size"] for f in files)
        self._done_bytes = 0
        self._completed_bytes = 0
        pending = []
        for f in files:
            entry = manifest["files"].get(f["path"])
            dest = self.target / f["path"]
            if entry and entry.get("verified") and dest.exists() and dest.stat().st_size == f["size"]:
                self._completed_bytes += f["size"]
            else:
                pending.append(f)
        self._done_bytes = self._completed_bytes
        remaining = sum(f["size"] for f in pending)
        for f in pending:
            part = self.target / (f["path"] + ".part")
            if part.exists():
                remaining -= min(part.stat().st_size, f["size"])
        free = disk_free(self.target)
        needed = remaining + 1024 ** 3
        if free < needed:
            raise DownloadError(f"Not enough disk space: need about {fmt_bytes(needed)}, only {fmt_bytes(free)} free on the target drive.")
        self.log(f"{self.model.name}: {len(files)} files, {fmt_bytes(self._total)} total, {len(pending)} to download")
        write_manifest(self.target, manifest)
        self._emit()
        for f in pending:
            self._download_file(f, sha, manifest)
        manifest["complete"] = True
        write_manifest(self.target, manifest)
        self._current = ""
        self._emit("done")
        return manifest

    def _adopt_or_move_aside(self, f, dest, manifest):
        if not dest.exists():
            return False
        if dest.stat().st_size == f["size"]:
            self._emit("verify")
            self._current = f["path"]
            if not f["sha256"] or sha256_file(dest, self._check) == f["sha256"]:
                manifest["files"][f["path"]] = {"size": f["size"], "sha256": f["sha256"], "verified": True}
                write_manifest(self.target, manifest)
                self._completed_bytes += f["size"]
                self._done_bytes = self._completed_bytes
                self.log(f"Adopted existing file {f['path']}")
                return True
        n = 1
        while True:
            alt = dest.with_name(dest.name + f".conflict{n}")
            if not alt.exists():
                break
            n += 1
        dest.replace(alt)
        self.log(f"Existing file {f['path']} did not match, moved aside as {alt.name}")
        return False

    def _download_file(self, f, rev, manifest):
        path = f["path"]
        dest = self.target / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        self._current = path
        if self._adopt_or_move_aside(f, dest, manifest):
            self._emit()
            return
        part = dest.with_name(dest.name + ".part")
        size = f["size"]
        url = FILE_URL.format(repo=self.model.repo, rev=rev, path=path)
        attempts = 0
        while True:
            self._check()
            pos = part.stat().st_size if part.exists() else 0
            if size and pos > size:
                part.unlink()
                pos = 0
            if size and pos == size:
                break
            headers = {"Range": f"bytes={pos}-"} if pos else {}
            try:
                resp = self.session.get(url, headers=headers, stream=True, timeout=(15, 60), allow_redirects=True)
                if resp.status_code == 416:
                    resp.close()
                    part.unlink(missing_ok=True)
                    continue
                if resp.status_code in (401, 403):
                    raise DownloadError(f"Access denied for {path} (HTTP {resp.status_code})")
                resp.raise_for_status()
                mode = "ab"
                if pos and resp.status_code == 200:
                    mode = "wb"
                    pos = 0
                self._done_bytes = self._completed_bytes + pos
                interrupted = False
                with open(part, mode) as out:
                    for block in resp.iter_content(CHUNK):
                        self._check()
                        if self.control.paused:
                            interrupted = True
                            break
                        if not block:
                            continue
                        out.write(block)
                        self._done_bytes += len(block)
                        self._emit()
                resp.close()
                if interrupted:
                    self._wait_resume()
                    continue
                attempts = 0
                final = part.stat().st_size
                if size and final != size:
                    raise requests.RequestException(f"size mismatch {final} != {size}")
                break
            except DownloadCancelled:
                raise
            except DownloadError:
                raise
            except requests.RequestException as e:
                attempts += 1
                got = part.stat().st_size if part.exists() else 0
                self._done_bytes = self._completed_bytes + got
                if attempts >= MAX_ATTEMPTS:
                    raise DownloadError(f"Download of {path} failed: {e}")
                wait = min(2 ** attempts, 30)
                self.log(f"{path}: {e}. Retrying in {wait}s ({attempts}/{MAX_ATTEMPTS})")
                end = time.time() + wait
                while time.time() < end:
                    self._check()
                    time.sleep(0.25)
        self._emit("verify")
        if f["sha256"]:
            digest = sha256_file(part, self._check)
            if digest != f["sha256"]:
                part.unlink(missing_ok=True)
                raise DownloadError(f"Checksum mismatch for {path}. The partial file was removed, please retry the download.")
        part.replace(dest)
        manifest["files"][path] = {"size": size, "sha256": f["sha256"], "verified": True}
        write_manifest(self.target, manifest)
        self._completed_bytes += size
        self._done_bytes = self._completed_bytes
        self._emit()

    def _wait_resume(self):
        self._emit()
        while self.control.paused:
            self._check()
            time.sleep(0.2)
            self._emit()
