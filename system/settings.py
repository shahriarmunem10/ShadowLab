import json
import os
from pathlib import Path

from system.frozen import bundle_dir, is_frozen, user_data_dir, user_local_dir

APP_DIR = bundle_dir()
CONFIG_DIR = user_data_dir() if is_frozen() else APP_DIR / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"


APP_FOLDER = "ShadowLab"
LEGACY_FOLDER = "LocalVoiceStudio"


def _base_drive():
    if os.name == "nt" and Path("D:/").exists():
        return Path("D:/")
    return None


def legacy_root():
    base = _base_drive()
    if base is not None and (base / LEGACY_FOLDER).exists() and not (base / APP_FOLDER).exists():
        return base / LEGACY_FOLDER
    return None


def _default_root():
    base = _base_drive()
    if base is None:
        return str(user_local_dir() if is_frozen() else APP_DIR / "data")
    legacy = legacy_root()
    if legacy is not None:
        return str(legacy)
    return str(base / APP_FOLDER)


DEFAULTS = {
    "data_root": "",
    "models_dir": "",
    "outputs_dir": "",
    "device": "auto",
    "precision": "bf16",
    "cpu_fallback": True,
    "torch_indexes": ["cu126", "cu128", "cu124"],
    "hf_token": "",
    "mp3_bitrate": "192k",
    "sample_rate": 0,
    "paragraph_pause_ms": 700,
    "chunk_gap_ms": 250,
    "max_chunk_chars": 280,
    "last_language": "en",
    "star_prompt_enabled": True,
    "success_count": 0,
    "star_shown_count": 0,
    "star_last_shown": 0.0,
    "star_done": False,
    "first_run_done": False,
    "theme": "shadow_violet",
    "last_dark_theme": "shadow_violet",
    "sidebar_collapsed": False,
    "notify": True,
    "notify_sound": True,
    "exports_dir": "",
    "last_export_dir": "",
}


class Settings:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        if SETTINGS_FILE.exists():
            try:
                self.data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
            except Exception:
                pass
        if not self.data.get("data_root"):
            self.data["data_root"] = _default_root()
        self.ensure_dirs()

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.data[key] = value

    @property
    def root(self):
        return Path(self.data["data_root"])

    @property
    def models_dir(self):
        return Path(self.data["models_dir"]) if self.data.get("models_dir") else self.root / "Models"

    @property
    def outputs_dir(self):
        return Path(self.data["outputs_dir"]) if self.data.get("outputs_dir") else self.root / "Outputs"

    @property
    def exports_dir(self):
        return Path(self.data["exports_dir"]) if self.data.get("exports_dir") else self.root / "Exports"

    @property
    def voices_dir(self):
        return self.root / "Voices"

    @property
    def envs_dir(self):
        return self.root / "Envs"

    @property
    def logs_dir(self):
        return self.root / "Logs"

    @property
    def cache_dir(self):
        return self.root / "Cache"

    def ensure_dirs(self):
        for p in (self.models_dir, self.outputs_dir, self.exports_dir, self.voices_dir, self.envs_dir, self.logs_dir, self.cache_dir):
            try:
                p.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
