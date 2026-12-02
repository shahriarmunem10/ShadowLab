import json
import os
from pathlib import Path

from model_manager.downloader import read_manifest

NOT_DOWNLOADED = "Not Downloaded"
DOWNLOADING = "Downloading"
PAUSED = "Paused"
DOWNLOADED = "Downloaded"
VERIFYING = "Verifying"
READY = "Ready"
ERROR = "Error / Incomplete"

READY_FILE = "ready.json"


def model_dir(settings, model):
    return settings.models_dir / model.id


def env_dir(settings, model):
    return settings.envs_dir / model.env_key


def env_python(settings, model):
    base = env_dir(settings, model)
    if os.name == "nt":
        return base / "Scripts" / "python.exe"
    return base / "bin" / "python"


def has_partial(directory):
    d = Path(directory)
    if not d.exists():
        return False
    return any(d.rglob("*.part"))


def files_complete(directory):
    m = read_manifest(directory)
    if not m or not m.get("complete"):
        return False
    d = Path(directory)
    for path, entry in m.get("files", {}).items():
        f = d / path
        if not f.exists() or f.stat().st_size != entry.get("size", -1):
            return False
    return True


def read_ready(directory):
    p = Path(directory) / READY_FILE
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def write_ready(directory, info):
    Path(directory).mkdir(parents=True, exist_ok=True)
    (Path(directory) / READY_FILE).write_text(json.dumps(info, indent=2), encoding="utf-8")


def clear_ready(directory):
    p = Path(directory) / READY_FILE
    if p.exists():
        p.unlink()


def compute_status(settings, model, runtime=None):
    if runtime:
        return runtime
    d = model_dir(settings, model)
    if not d.exists():
        return NOT_DOWNLOADED
    if has_partial(d):
        return PAUSED
    if not files_complete(d):
        return ERROR if read_manifest(d) else NOT_DOWNLOADED
    ready = read_ready(d)
    if ready and ready.get("ok") and env_python(settings, model).exists():
        return READY
    return DOWNLOADED
