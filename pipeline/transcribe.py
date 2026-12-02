import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from audio import processing as ap
from engines.engine_manager import WorkerClient, WorkerError
from model_manager.status import READY, compute_status, model_dir
from subtitles import srt

LANGUAGES = [
    ("Detect language", ""), ("English", "en"), ("Bengali", "bn"), ("Hindi", "hi"), ("Urdu", "ur"), ("Arabic", "ar"),
    ("Spanish", "es"), ("French", "fr"), ("German", "de"), ("Portuguese", "pt"), ("Italian", "it"), ("Russian", "ru"),
    ("Turkish", "tr"), ("Japanese", "ja"), ("Korean", "ko"), ("Chinese", "zh"), ("Indonesian", "id"),
]
AUDIO_VIDEO_EXT = "*.wav *.mp3 *.m4a *.flac *.ogg *.opus *.aac *.mp4 *.mkv *.mov *.avi *.webm"


class TranscribeCancelled(Exception):
    pass


class TranscribeError(Exception):
    pass


@dataclass
class TranscribeOptions:
    model_id: str
    task: str = "transcribe"
    language: str = ""
    word_timestamps: bool = False
    vad_filter: bool = False
    beam_size: int = 5
    want_txt: bool = False
    want_srt: bool = True
    want_vtt: bool = False
    max_chars: int = 42
    max_lines: int = 2
    max_duration: float = 6.0
    out_dir: str = ""
    device: str = "auto"
    precision: str = "bf16"
    cpu_fallback: bool = True
    files: list = field(default_factory=list)


class Transcriber:
    def __init__(self, settings, catalog, options, progress=None, log=None):
        self.settings = settings
        self.model = catalog[options.model_id]
        self.opt = options
        self.progress = progress or (lambda pct, msg: None)
        self.log = log or (lambda s: None)
        self.client = None
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        if self.client:
            self.client.kill()

    def run(self):
        o = self.opt
        if not o.files:
            raise TranscribeError("Add at least one audio or video file.")
        if compute_status(self.settings, self.model) != READY:
            raise TranscribeError(f"{self.model.name} is not ready. Download it in the Model Library first.")
        if not (o.want_txt or o.want_srt or o.want_vtt):
            raise TranscribeError("Choose at least one export format.")
        if o.task == "translate" and not self.model.multilingual:
            raise TranscribeError("Translate needs a multilingual Whisper model. Pick Whisper Small, Large-v3 or Large-v3-Turbo.")
        out_dir = Path(o.out_dir) if o.out_dir else self.settings.outputs_dir / "Transcriptions"
        out_dir.mkdir(parents=True, exist_ok=True)
        results = []
        self.client = WorkerClient(self.settings, self.model, self.log, device=o.device)
        self.client.start()
        try:
            self.progress(2, f"Loading {self.model.name}")
            self._load(o.device)
            total = len(o.files)
            for i, f in enumerate(o.files):
                if self.cancelled:
                    raise TranscribeCancelled()
                base = 5 + int(90 * i / total)
                top = 5 + int(90 * (i + 1) / total)
                self.progress(base, f"Reading {Path(f).name}")
                results.append(self._one(f, out_dir, base, top))
        except WorkerError as e:
            if self.cancelled:
                raise TranscribeCancelled()
            raise TranscribeError(str(e))
        finally:
            self.client.stop()
            self.client = None
        self.progress(100, "Done")
        return results

    def _load(self, device):
        try:
            self.client.request("load", model_dir=str(model_dir(self.settings, self.model)), device=device, precision=self.opt.precision)
        except WorkerError as e:
            if e.oom and self.opt.cpu_fallback and device != "cpu":
                self.log("GPU memory ran out. Retrying on the CPU.")
                self.client.kill()
                self.client.stop()
                self.client = WorkerClient(self.settings, self.model, self.log, device="cpu")
                self.client.start()
                self.client.request("load", model_dir=str(model_dir(self.settings, self.model)), device="cpu", precision=self.opt.precision)
            else:
                raise

    def _one(self, path, out_dir, base, top):
        o = self.opt
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "audio16k.wav"
            ap.convert_for_asr(str(path), str(wav))

            def on_event(ev):
                if "progress" in ev:
                    self.progress(int(base + (top - base) * float(ev["progress"])), f"Transcribing {Path(path).name}")
                elif ev.get("message"):
                    self.log("[worker] " + ev["message"])

            res = self.client.request(
                "transcribe",
                on_event=on_event,
                audio=str(wav),
                language=o.language,
                task=o.task,
                word_timestamps=o.word_timestamps or o.want_srt or o.want_vtt,
                vad_filter=o.vad_filter,
                beam_size=o.beam_size,
            )
        segments = res["segments"]
        stem = Path(path).stem
        outputs = {"file": str(path), "language": res.get("language", "")}
        cues = srt.segments_to_cues(segments, o.max_chars, o.max_lines, o.max_duration)
        if o.want_srt:
            p = out_dir / f"{stem}.srt"
            p.write_text(srt.to_srt(cues), encoding="utf-8")
            outputs["srt"] = str(p)
        if o.want_vtt:
            p = out_dir / f"{stem}.vtt"
            p.write_text(srt.to_vtt(cues), encoding="utf-8")
            outputs["vtt"] = str(p)
        if o.want_txt:
            p = out_dir / f"{stem}.txt"
            p.write_text(srt.transcript_text(segments), encoding="utf-8")
            outputs["txt"] = str(p)
        return outputs
