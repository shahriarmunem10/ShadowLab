import os
import subprocess
import sys
from pathlib import Path

from system.settings import APP_FOLDER, LEGACY_FOLDER, legacy_root


def _pairs(old_root, new_root):
    o, n = str(old_root), str(new_root)
    return [(o.replace("/", "\\"), n.replace("/", "\\")), (o.replace("\\", "/"), n.replace("\\", "/"))]


def _patch_cfg(envs_dir, old_root, new_root):
    changed = []
    if not envs_dir.exists():
        return changed
    for cfg in envs_dir.glob("*/pyvenv.cfg"):
        text = cfg.read_text(encoding="utf-8", errors="replace")
        new = text
        for a, b in _pairs(old_root, new_root):
            new = new.replace(a, b)
        if new != text:
            cfg.write_text(new, encoding="utf-8")
            changed.append(cfg)
    return changed


def _check_envs(envs_dir):
    bad = []
    if not envs_dir.exists():
        return bad
    for d in envs_dir.iterdir():
        py = d / "Scripts" / "python.exe" if os.name == "nt" else d / "bin" / "python"
        if py.exists():
            try:
                r = subprocess.run([str(py), "-c", "print(1)"], capture_output=True, timeout=60)
                if r.returncode != 0:
                    bad.append(d.name)
            except Exception:
                bad.append(d.name)
    return bad


def migrate_legacy(settings):
    old = legacy_root()
    if old is None:
        return False, "No old folder to rename."
    new = old.parent / APP_FOLDER
    try:
        old.rename(new)
    except Exception as e:
        return False, f"Could not rename the folder: {e}"
    _patch_cfg(new / "Envs", old, new)
    bad = _check_envs(new / "Envs")
    if bad:
        _patch_cfg(new / "Envs", new, old)
        try:
            new.rename(old)
        except Exception:
            pass
        return False, "Some model environments did not start after the move (" + ", ".join(bad) + "). Nothing was changed."
    settings.set("data_root", str(new))
    for key in ("models_dir", "outputs_dir", "exports_dir"):
        v = settings.data.get(key) or ""
        if v and Path(v).as_posix().startswith(Path(old).as_posix()):
            settings.set(key, str(new / Path(v).relative_to(old)))
    settings.save()
    return True, f"Your data folder is now {new}"
