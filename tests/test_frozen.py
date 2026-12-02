import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def run():
    tmp = Path(tempfile.mkdtemp())
    exe = "uv.exe" if os.name == "nt" else "uv"
    (tmp / exe).write_text("x")
    sys.frozen = True
    sys._MEIPASS = str(tmp)
    try:
        from model_manager.env_manager import uv_base
        from system import frozen

        assert frozen.is_frozen()
        assert frozen.bundle_dir() == tmp
        assert uv_base() == [str(tmp / exe)]
        os.environ["APPDATA"] = str(tmp / "appdata")
        assert frozen.user_data_dir() == tmp / "appdata" / "ShadowLab"
    finally:
        del sys.frozen
        del sys._MEIPASS
    from model_manager.env_manager import uv_base

    assert uv_base()[1:] == ["-m", "uv"]
    print("FROZEN MODE OK")


if __name__ == "__main__":
    run()
