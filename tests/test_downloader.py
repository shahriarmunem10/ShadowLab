import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import model_manager.downloader as dl
from model_manager.catalog import ModelDef
from model_manager.status import compute_status
from system.settings import Settings

FILES = {
    "config.json": b'{"a": 1}',
    "weights/model.bin": os.urandom(6 * 1024 * 1024),
    "weights/extra.bin": os.urandom(1024 * 1024),
    "ignored.md": b"readme",
}
FAIL_ONCE = {"count": 0}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/api/models/"):
            siblings = []
            for k, v in FILES.items():
                item = {"rfilename": k, "size": len(v)}
                if k.endswith(".bin"):
                    item["lfs"] = {"sha256": hashlib.sha256(v).hexdigest(), "size": len(v)}
                siblings.append(item)
            body = json.dumps({"sha": "abc123", "siblings": siblings}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        path = self.path.split("/resolve/abc123/", 1)[1]
        data = FILES[path]
        start = 0
        rng = self.headers.get("Range")
        if rng:
            start = int(rng.split("=")[1].split("-")[0])
        chunk = data[start:]
        self.send_response(206 if rng else 200)
        self.send_header("Content-Length", str(len(chunk)))
        self.end_headers()
        try:
            if path == "weights/model.bin" and start == 0 and FAIL_ONCE["count"] == 0:
                FAIL_ONCE["count"] = 1
                self.wfile.write(chunk[: 2 * 1024 * 1024])
                self.wfile.flush()
                self.connection.close()
                return
            step = 256 * 1024
            for i in range(0, len(chunk), step):
                self.wfile.write(chunk[i:i + step])
                time.sleep(0.01)
        except Exception:
            pass


def run():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    dl.API_URL = f"http://127.0.0.1:{port}/api/models/{{repo}}/revision/{{rev}}?blobs=true"
    dl.FILE_URL = f"http://127.0.0.1:{port}/{{repo}}/resolve/{{rev}}/{{path}}"
    tmp = Path(tempfile.mkdtemp())
    s = Settings()
    s.data["data_root"] = str(tmp)
    s.ensure_dirs()
    m = ModelDef(id="t", name="T", kind="tts", languages=["en"], repo="o/r", ignore_patterns=["*.md"])
    target = s.models_dir / "t"
    logs = []
    ctl = dl.DownloadControl()
    events = []
    d = dl.Downloader(m, target, ctl, progress_cb=events.append, log_cb=logs.append)
    d.run()
    assert (target / "weights/model.bin").read_bytes() == FILES["weights/model.bin"]
    assert not (target / "ignored.md").exists()
    assert any("Retrying" in l for l in logs), logs
    print("download with interrupted connection OK; last event:", events[-1]["phase"], events[-1]["done"], events[-1]["total"])
    assert compute_status(s, m).startswith("Downloaded"), compute_status(s, m)
    logs.clear()
    d2 = dl.Downloader(m, target, dl.DownloadControl(), log_cb=logs.append)
    d2.run()
    print("second run (nothing to do) OK")

    shutil.rmtree(target)
    ctl = dl.DownloadControl()
    state = {"paused_seen": False}

    def cb(ev):
        if ev["done"] > 1_500_000 and not state["paused_seen"]:
            state["paused_seen"] = True
            ctl.pause()
            threading.Timer(1.0, ctl.resume).start()

    d3 = dl.Downloader(m, target, ctl, progress_cb=cb, log_cb=logs.append)
    d3.run()
    assert (target / "weights/model.bin").read_bytes() == FILES["weights/model.bin"]
    print("pause/resume OK")

    shutil.rmtree(target)
    ctl = dl.DownloadControl()

    def cb2(ev):
        if ev["done"] > 1_000_000:
            ctl.cancel()

    try:
        dl.Downloader(m, target, ctl, progress_cb=cb2, log_cb=logs.append).run()
        raise SystemExit("cancel did not raise")
    except dl.DownloadCancelled:
        pass
    assert compute_status(s, m) == "Paused", compute_status(s, m)
    d5 = dl.Downloader(m, target, dl.DownloadControl(), log_cb=logs.append)
    d5.run()
    assert (target / "weights/model.bin").read_bytes() == FILES["weights/model.bin"]
    print("cancel then resume from .part OK")

    (target / "weights/extra.bin").write_bytes(b"corrupt")
    m2 = ModelDef(id="t", name="T", kind="tts", languages=["en"], repo="o/r", ignore_patterns=["*.md"])
    manifest = dl.read_manifest(target)
    manifest["files"].pop("weights/extra.bin")
    manifest["complete"] = False
    dl.write_manifest(target, manifest)
    dl.Downloader(m2, target, dl.DownloadControl(), log_cb=logs.append).run()
    assert (target / "weights/extra.bin").read_bytes() == FILES["weights/extra.bin"]
    assert list((target / "weights").glob("extra.bin.conflict*")), "conflicting file should be moved aside"
    print("conflicting existing file moved aside OK")

    server.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)
    print("DOWNLOADER TESTS OK")


if __name__ == "__main__":
    run()
