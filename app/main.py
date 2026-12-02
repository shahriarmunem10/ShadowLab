import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if not getattr(sys, "frozen", False) and str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from app import branding
from app.main_window import MainWindow
from app.theme import apply_theme
from model_manager.catalog import load_catalog
from system.logs import get_logger, setup_logging
from system.settings import Settings


def selftest():
    import tempfile

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("LVS_NO_AUDIO", "1")
    lines = []
    ok = True

    def check(name, fn):
        nonlocal ok
        try:
            detail = fn()
            lines.append(f"OK    {name}" + (f": {detail}" if detail else ""))
        except Exception as e:
            ok = False
            lines.append(f"FAIL  {name}: {type(e).__name__}: {e}")

    from system import frozen

    check("frozen mode", lambda: str(frozen.is_frozen()))
    check("bundle folder", lambda: str(frozen.bundle_dir()))
    app = QApplication([])
    settings = Settings()
    settings.data["data_root"] = tempfile.mkdtemp(prefix="shadowlab_selftest_")
    settings.ensure_dirs()
    settings.save = lambda: None
    check("theme", lambda: apply_theme(app, "shadow_violet") or "applied")
    catalog = load_catalog()
    check("model catalog", lambda: f"{len(catalog)} models")

    def workers():
        from engines.engine_manager import WORKER_DIR

        missing = [m.worker for m in catalog.values() if not (WORKER_DIR / m.worker).exists()]
        if missing:
            raise RuntimeError("missing worker scripts: " + ", ".join(missing))
        return f"{len(list(WORKER_DIR.glob('*.py')))} files"

    check("worker scripts", workers)

    def assets():
        for name in ("logo_dark.png", "logo_light.png", "emblem.png", "icon.png"):
            if not (branding.ASSETS / name).exists():
                raise RuntimeError("missing " + name)
        if not list((branding.ASSETS / "fonts").glob("*.otf")):
            raise RuntimeError("missing fonts")

    check("assets", assets)

    def uv():
        import subprocess

        from model_manager.env_manager import uv_base

        out = subprocess.run(uv_base() + ["--version"], capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            raise RuntimeError(out.stderr.strip() or "uv failed")
        return out.stdout.strip()

    check("uv tool", uv)

    def ffmpeg():
        from system.sysinfo import ffmpeg_path

        p = ffmpeg_path()
        if not p or not Path(p).exists():
            raise RuntimeError("ffmpeg not found")
        return p

    check("ffmpeg", ffmpeg)

    def window():
        from app.main_window import MainWindow

        win = MainWindow(settings, catalog)
        win.show()
        for row in range(5):
            win.sidebar.nav.setCurrentRow(row)
        win.close()

    check("main window", window)
    report = "\n".join(lines)
    out = Path(tempfile.gettempdir()) / "shadowlab_selftest.log"
    out.write_text(report + "\n", encoding="utf-8")
    if sys.stdout is not None:
        print(report)
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    settings = Settings()
    setup_logging(settings)
    log = get_logger()
    log.info("Starting %s %s, data folder %s", branding.APP_NAME, branding.VERSION, settings.root)

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log.error("Unhandled exception:\n%s", text)
        try:
            QMessageBox.critical(None, "Unexpected error", f"{exc}\n\nDetails were saved to the log file in:\n{settings.logs_dir}")
        except Exception:
            pass

    sys.excepthook = hook
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ShadowLab.VoiceoverStudio")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(branding.APP_NAME)
    if branding.ICON.exists():
        app.setWindowIcon(QIcon(str(branding.ICON)))
    apply_theme(app, settings.get('theme'))
    catalog = load_catalog()
    win = MainWindow(settings, catalog)
    win.show()
    code = app.exec()
    log.info("Exited with code %s", code)
    sys.exit(code)


if __name__ == "__main__":
    main()
