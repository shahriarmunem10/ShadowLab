import json
import os
import subprocess
import threading
from collections import deque
from pathlib import Path

from model_manager.status import env_python, model_dir

WORKER_DIR = Path(__file__).resolve().parent / "workers"


class WorkerError(Exception):
    def __init__(self, message, oom=False, trace=""):
        super().__init__(message)
        self.oom = oom
        self.trace = trace


class WorkerClient:
    def __init__(self, settings, model, log=None, device=None):
        self.settings = settings
        self.model = model
        self.log = log or (lambda s: None)
        self.device = device or settings.get("device")
        self.proc = None
        self._id = 0
        self._stderr_tail = deque(maxlen=40)
        self._killed = False

    def start(self):
        py = env_python(self.settings, self.model)
        if not py.exists():
            raise WorkerError(f"The environment for {self.model.name} is not installed")
        script = WORKER_DIR / self.model.worker
        mdir = model_dir(self.settings, self.model)
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env["HF_HOME"] = str(mdir / "_hf_cache")
        env["HF_HUB_DISABLE_TELEMETRY"] = "1"
        env["TOKENIZERS_PARALLELISM"] = "false"
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        self.proc = subprocess.Popen(
            [str(py), "-u", str(script)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(mdir),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=flags,
        )
        self._killed = False
        threading.Thread(target=self._pump_stderr, daemon=True).start()

    def _pump_stderr(self):
        try:
            for line in self.proc.stderr:
                line = line.rstrip()
                if line:
                    self._stderr_tail.append(line)
                    self.log("[worker] " + line)
        except Exception:
            pass

    def request(self, cmd, on_event=None, **payload):
        if not self.proc or self.proc.poll() is not None:
            raise WorkerError("Worker process is not running")
        self._id += 1
        rid = self._id
        msg = {"id": rid, "cmd": cmd}
        msg.update(payload)
        try:
            self.proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except Exception as e:
            raise WorkerError(f"Could not talk to the worker: {e}")
        while True:
            line = self.proc.stdout.readline()
            if not line:
                if self._killed:
                    raise WorkerError("Cancelled")
                tail = "\n".join(list(self._stderr_tail)[-12:])
                oom = "out of memory" in tail.lower()
                raise WorkerError("The worker process stopped unexpectedly.\n" + tail, oom=oom)
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except Exception:
                self.log("[worker] " + line)
                continue
            if data.get("id") != rid:
                continue
            if data.get("event"):
                if on_event:
                    on_event(data)
                elif data.get("message"):
                    self.log("[worker] " + data["message"])
                continue
            if data.get("done"):
                if data.get("ok"):
                    return data
                if data.get("trace"):
                    self.log(data["trace"])
                raise WorkerError(data.get("error", "Unknown worker error"), oom=bool(data.get("oom")), trace=data.get("trace", ""))

    def kill(self):
        self._killed = True
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass

    def stop(self):
        if not self.proc:
            return
        if self.proc.poll() is None:
            try:
                self.proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=8)
            except Exception:
                self.kill()
        self.proc = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()
