import os
import sys
from pathlib import Path


def is_frozen():
    return bool(getattr(sys, "frozen", False))


def bundle_dir():
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def user_data_dir():
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "ShadowLab"


def user_local_dir():
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "ShadowLab"


def bundled_uv():
    exe = "uv.exe" if os.name == "nt" else "uv"
    candidates = [bundle_dir() / exe, Path(sys.executable).parent / exe, Path(sys.executable).parent / "_internal" / exe]
    for c in candidates:
        if c.exists():
            return c
    return None
