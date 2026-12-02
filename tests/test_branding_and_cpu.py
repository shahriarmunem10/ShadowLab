import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import branding
from model_manager import env_manager
from model_manager.catalog import load_catalog
from system.settings import Settings


def run():
    tmp = tempfile.mkdtemp()
    s = Settings()
    s.data["data_root"] = tmp
    s.ensure_dirs()
    s.save = lambda: None
    assert not branding.should_show_star_prompt(s)
    for _ in range(branding.STAR_MIN_SUCCESSES):
        branding.record_success(s)
    assert branding.should_show_star_prompt(s)
    branding.record_shown(s)
    assert not branding.should_show_star_prompt(s)
    later = time.time() + (branding.STAR_MIN_INTERVAL_DAYS + 1) * 86400
    assert branding.should_show_star_prompt(s, later)
    branding.mark_done(s)
    assert not branding.should_show_star_prompt(s, later)
    s.set("star_done", False)
    s.set("star_prompt_enabled", False)
    assert not branding.should_show_star_prompt(s, later)
    print("star prompt policy OK")

    catalog = load_catalog()
    calls = []

    def fake_run(cmd, log, env, cwd=None, cancel=None):
        calls.append([str(c) for c in cmd])
        return 0

    env_manager.run_stream = fake_run
    env_manager._swap_torch_to_cuda = lambda *a, **k: calls.append(["SWAP"])
    s.data["device"] = "cpu"
    py = env_manager.env_python(s, catalog["whisper_large_v3"])
    py.parent.mkdir(parents=True, exist_ok=True)
    py.write_text("")
    env_manager.install_env(s, catalog["whisper_large_v3"], lambda x: None)
    joined = " ".join(" ".join(c) for c in calls)
    assert "nvidia-cublas-cu12" not in joined and "SWAP" not in joined, joined
    print("cpu mode skips GPU libraries OK")
    calls.clear()
    s.data["device"] = "auto"
    env_manager.install_env(s, catalog["whisper_large_v3"], lambda x: None)
    assert "nvidia-cublas-cu12" in " ".join(" ".join(c) for c in calls)
    py2 = env_manager.env_python(s, catalog["chatterbox_mtl_v3"])
    py2.parent.mkdir(parents=True, exist_ok=True)
    py2.write_text("")
    calls.clear()
    env_manager.install_env(s, catalog["chatterbox_mtl_v3"], lambda x: None)
    assert any("setuptools<81" in c for call in calls for c in call), calls
    assert ["SWAP"] in calls
    print("auto mode and setuptools pin OK")
    print("BRANDING/CPU TESTS OK")


if __name__ == "__main__":
    run()
