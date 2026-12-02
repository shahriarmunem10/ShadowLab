import threading
import time
from PySide6.QtCore import QThread, Signal

from engines.engine_manager import WorkerClient, WorkerError
from model_manager import env_manager
from model_manager.downloader import DownloadCancelled, DownloadControl, DownloadError, Downloader
from model_manager.status import files_complete, model_dir, write_ready
from pipeline.generator import Cancelled, Generator, JobError
from pipeline.sample import SampleError, synthesize_sample
from pipeline.transcribe import TranscribeCancelled, TranscribeError, Transcriber


class InstallThread(QThread):
    progress = Signal(str, dict)
    stage = Signal(str, str)
    log = Signal(str, str)
    succeeded = Signal(str)
    failed = Signal(str, str)
    cancelled = Signal(str)

    def __init__(self, settings, model, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.model = model
        self.control = DownloadControl()
        self.cancel_flag = threading.Event()

    def _log(self, text):
        self.log.emit(self.model.id, text)

    def cancel(self):
        self.control.cancel()
        self.cancel_flag.set()

    def run(self):
        m = self.model
        mid = m.id
        try:
            mdir = model_dir(self.settings, m)
            if not files_complete(mdir):
                self.stage.emit(mid, "Downloading")
                dl = Downloader(m, mdir, self.control, progress_cb=lambda d: self.progress.emit(mid, d), log_cb=self._log, token=self.settings.get("hf_token"))
                dl.run()
            self._log("Model files downloaded and verified")
            self.stage.emit(mid, "Installing environment")
            env_manager.install_env(self.settings, m, self._log, self.cancel_flag)
            self.stage.emit(mid, "Verifying")
            client = WorkerClient(self.settings, m, self._log)
            client.start()
            try:
                info = client.request("check", model_dir=str(mdir), device=self.settings.get("device"), precision=self.settings.get("precision"))
            finally:
                client.stop()
            info = {k: v for k, v in info.items() if k not in ("id", "done", "ok")}
            write_ready(mdir, {"ok": True, "time": time.time(), "info": info})
            self._log(f"Verification passed: {info}")
            self.succeeded.emit(mid)
        except DownloadCancelled:
            self.cancelled.emit(mid)
        except env_manager.EnvError as e:
            if self.cancel_flag.is_set():
                self.cancelled.emit(mid)
            else:
                self.failed.emit(mid, str(e))
        except (DownloadError, WorkerError) as e:
            self.failed.emit(mid, str(e))
        except Exception as e:
            self.failed.emit(mid, f"{type(e).__name__}: {e}")


class GenerateThread(QThread):
    progress = Signal(int, str)
    log = Signal(str)
    succeeded = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, settings, catalog, job, parent=None):
        super().__init__(parent)
        self.generator = Generator(settings, catalog, job, progress=lambda p, m: self.progress.emit(p, m), log=lambda s: self.log.emit(s))

    def cancel(self):
        self.generator.cancel()

    def run(self):
        try:
            res = self.generator.run()
            self.succeeded.emit(res)
        except Cancelled:
            self.cancelled.emit()
        except JobError as e:
            self.failed.emit(str(e))
        except Exception as e:
            import traceback

            self.log.emit(traceback.format_exc())
            self.failed.emit(f"{type(e).__name__}: {e}")


class SampleThread(QThread):
    done = Signal(str)
    failed = Signal(str)
    log = Signal(str)

    def __init__(self, settings, model, voice, text, language, params, out_path, parent=None):
        super().__init__(parent)
        self.args = (settings, model, voice, text, language, params, out_path)
        self.settings = settings
        self.holder = {}

    def cancel(self):
        c = self.holder.get("client")
        if c:
            c.kill()

    def run(self):
        settings, model, voice, text, language, params, out_path = self.args
        try:
            path = synthesize_sample(
                settings, model, voice, text, language, params, out_path,
                device=settings.get("device"), precision=settings.get("precision"),
                log=lambda s: self.log.emit(s), holder=self.holder,
            )
            self.done.emit(path)
        except SampleError as e:
            self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")


class TranscribeThread(QThread):
    progress = Signal(int, str)
    log = Signal(str)
    succeeded = Signal(list)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, settings, catalog, options, parent=None):
        super().__init__(parent)
        self.tr = Transcriber(settings, catalog, options, progress=lambda p, m: self.progress.emit(p, m), log=lambda s: self.log.emit(s))

    def cancel(self):
        self.tr.cancel()

    def run(self):
        try:
            self.succeeded.emit(self.tr.run())
        except TranscribeCancelled:
            self.cancelled.emit()
        except TranscribeError as e:
            self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}")
