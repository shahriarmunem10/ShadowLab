import hashlib
import json
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from audio import processing as ap
from audio.chunker import count_words, make_chunks, split_paragraphs
from engines.engine_manager import WorkerClient, WorkerError
from model_manager.status import READY, compute_status, model_dir
from subtitles import srt
from subtitles.align import align_tokens, segments_to_asr_words
from system.sysinfo import fmt_bytes, gpu_info, ram_info
from textnorm.normalizer import normalize, original_text_for_chunks, original_words

LANG_NAMES = {"en": ("English", "en"), "bn": ("Bengali", "bn")}


class Cancelled(Exception):
    pass


class JobError(Exception):
    pass


@dataclass
class JobConfig:
    project_name: str
    script: str
    language: str
    tts_model_id: str
    voice: dict = None
    speed: float = 1.0
    tts_params: dict = field(default_factory=dict)
    output_format: str = "wav"
    sample_rate: int = 0
    mp3_bitrate: str = "192k"
    subtitles: bool = True
    asr_model_id: str = ""
    write_srt: bool = True
    write_txt: bool = True
    write_vtt: bool = False
    timing: str = "aligned"
    normalize_text: bool = True
    lexicon: dict = field(default_factory=dict)
    max_chars: int = 42
    max_lines: int = 2
    max_duration: float = 6.0
    chunk_chars: int = 280
    paragraph_pause_ms: int = 700
    chunk_gap_ms: int = 250
    reuse_existing: bool = True
    only_paragraphs: list = None
    device: str = "auto"
    precision: str = "bf16"
    cpu_fallback: bool = True


def safe_name(name):
    name = re.sub(r"[^\w\-. ]+", "_", name.strip(), flags=re.UNICODE).strip(" .")
    return name or "Project"


class Generator:
    def __init__(self, settings, catalog, job, progress=None, log=None):
        self.settings = settings
        self.catalog = catalog
        self.job = job
        self.progress = progress or (lambda pct, msg: None)
        self.log = log or (lambda s: None)
        self.cancel_event = threading.Event()
        self._client = None
        self.tts_model = catalog[job.tts_model_id]
        self.asr_model = catalog.get(job.asr_model_id) if job.asr_model_id else None
        self.project_dir = settings.outputs_dir / safe_name(job.project_name)
        self.para_dir = self.project_dir / "paragraph_audio"
        self.meta_path = self.para_dir / "paragraphs.json"
        self.norms = []

    def cancel(self):
        self.cancel_event.set()
        if self._client:
            self._client.kill()

    def _check(self):
        if self.cancel_event.is_set():
            raise Cancelled()

    def validate(self):
        j = self.job
        if not j.script.strip():
            raise JobError("The script is empty.")
        if self.language_mismatch(self.tts_model, j.language):
            raise JobError(f"{self.tts_model.name} does not support the selected language.")
        if compute_status(self.settings, self.tts_model) != READY:
            raise JobError(f"{self.tts_model.name} is not ready. Open the Model Library and download or repair it first.")
        if self.tts_model.needs_reference and not j.voice:
            raise JobError(f"{self.tts_model.name} needs a reference voice. Add one in the Voice Library and select it.")
        if self.tts_model.voice_mode == "design" and not (j.voice or {}).get("instruct", "").strip():
            raise JobError("Describe the voice you want in the Studio before generating.")
        if self.tts_model.voice_mode == "speakers" and not j.voice:
            raise JobError("Choose one of the premium voices first.")
        if j.subtitles:
            if not self.asr_model:
                raise JobError("Select a subtitle model or turn subtitle generation off.")
            if j.timing != "script" and compute_status(self.settings, self.asr_model) != READY:
                raise JobError(f"{self.asr_model.name} is not ready. Open the Model Library and download or repair it first.")
        if not split_paragraphs(j.script):
            raise JobError("No readable text was found in the script.")

    @staticmethod
    def language_mismatch(model, language):
        return language not in model.languages

    def check_resources(self):
        ram = ram_info()
        gpu = gpu_info() if self.job.device != "cpu" else None
        self.log(f"RAM available: {fmt_bytes(ram['available'])} of {fmt_bytes(ram['total'])}")
        if ram["available"] < self.tts_model.ram_gb * 1024 ** 3 * 0.6:
            self.log(f"Warning: {self.tts_model.name} may need about {self.tts_model.ram_gb:g} GB of RAM and little is free. Close other programs if it fails.")
        if gpu:
            self.log(f"GPU: {gpu['name']}, VRAM free {fmt_bytes(gpu['free'])} of {fmt_bytes(gpu['total'])}")
            if gpu["free"] < self.tts_model.vram_gb * 1024 ** 3 * 0.9 and self.job.device != "cpu":
                self.log(f"Warning: {self.tts_model.name} may need about {self.tts_model.vram_gb:g} GB of VRAM. If memory runs out it will switch to CPU when CPU fallback is enabled.")
        elif self.job.device == "cpu":
            self.log("CPU mode is on. Generation runs on the processor and is slower than real time. For long scripts, run a short test first and consider script chunk timing for subtitles, which skips speech recognition.")
        else:
            self.log("GPU information is not available. The model will use whatever device PyTorch finds.")

    def para_key(self, text):
        j = self.job
        voice_id = (j.voice or {}).get("id", "") + "|" + str((j.voice or {}).get("ref_text", "")) + "|" + str((j.voice or {}).get("instruct", ""))
        payload = json.dumps([text, self.tts_model.id, voice_id, round(j.speed, 3), j.tts_params, j.chunk_chars, j.chunk_gap_ms], sort_keys=True, ensure_ascii=False)
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()

    def load_meta(self):
        if self.meta_path.exists():
            try:
                return json.loads(self.meta_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def save_meta(self, meta):
        self.para_dir.mkdir(parents=True, exist_ok=True)
        self.meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    def _start_worker(self, model, device):
        client = WorkerClient(self.settings, model, self.log, device=device)
        client.start()
        self._client = client
        return client

    def _load_tts(self, device):
        client = self._start_worker(self.tts_model, device)
        self.log(f"Loading {self.tts_model.name}...")
        res = client.request("load", model_dir=str(model_dir(self.settings, self.tts_model)), device=device, precision=self.job.precision)
        self.log(f"{self.tts_model.name} loaded on {res.get('device', device)}")
        voice = self.job.voice
        client.request(
            "set_voice",
            ref_audio=(voice or {}).get("path"),
            ref_text=(voice or {}).get("ref_text", ""),
            params=self.job.tts_params,
            voice=voice or {},
        )
        return client, res.get("device", device)

    def _synth_chunk(self, client, text, out):
        lang_name, lang_id = LANG_NAMES.get(self.job.language, ("English", "en"))
        return client.request("synth", text=text, out=str(out), language=lang_name, language_id=lang_id, params=self.job.tts_params)

    def run(self):
        j = self.job
        self.validate()
        self.check_resources()
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self.para_dir.mkdir(parents=True, exist_ok=True)
        (self.project_dir / "script.txt").write_text(j.script, encoding="utf-8")
        settings_dump = asdict(j)
        settings_dump.pop("script", None)
        (self.project_dir / "project_settings.json").write_text(json.dumps(settings_dump, indent=2, ensure_ascii=False), encoding="utf-8")
        paragraphs = split_paragraphs(j.script)
        self.norms = [normalize(p, j.language, j.lexicon, j.normalize_text) for p in paragraphs]
        tts_span = 70 if j.subtitles else 92
        try:
            meta = self.load_meta()
            records = self._synthesize_all(paragraphs, meta, tts_span)
            self._check()
            result = self._finalize_audio(records)
            if j.subtitles:
                self._subtitles(result, records, tts_span)
            self.progress(100, "Done")
            result["project_dir"] = str(self.project_dir)
            result["paragraphs"] = records
            return result
        finally:
            if self._client:
                self._client.stop()
                self._client = None

    def _synthesize_all(self, paragraphs, meta, span):
        j = self.job
        todo = []
        records = []
        only = set(j.only_paragraphs) if j.only_paragraphs is not None else None
        for i, text in enumerate(paragraphs):
            key = self.para_key(self.norms[i].spoken_text)
            prev = meta.get(str(i))
            f = self.para_dir / f"para_{i + 1:04d}.wav"
            force = only is not None and i in only
            reuse = j.reuse_existing and prev and prev.get("key") == key and f.exists() and not force
            if only is not None and not force and prev and f.exists() and prev.get("text") == text:
                reuse = True
            if reuse and "orig" not in (prev.get("chunks") or [{}])[0]:
                reuse = False
            if reuse:
                records.append(prev)
            else:
                records.append(None)
                todo.append(i)
        if not todo:
            self.log("All paragraphs are already generated, reusing them")
            self.progress(span, "Reusing existing paragraph audio")
            return records
        client, device = self._load_tts(j.device)
        total_chars = sum(len(paragraphs[i]) for i in todo) or 1
        done_chars = 0
        for i in todo:
            self._check()
            text = paragraphs[i]
            rec = self._synth_paragraph(client, device, i, text)
            if isinstance(rec, tuple):
                client, device, rec = rec
            records[i] = rec
            meta[str(i)] = rec
            self.save_meta(meta)
            done_chars += len(text)
            self.progress(int(span * done_chars / total_chars), f"Paragraph {i + 1}/{len(paragraphs)} done")
        client.stop()
        self._client = None
        self.log("TTS model unloaded, GPU memory released")
        return records

    def _synth_paragraph(self, client, device, index, text):
        j = self.job
        norm = self.norms[index]
        chunks = make_chunks(norm.spoken_text, j.chunk_chars)
        origs = original_text_for_chunks(norm, chunks)
        parts = []
        durations = []
        sr = None
        switched = False
        for ci, chunk in enumerate(chunks):
            self._check()
            out = self.para_dir / f"chunk_{index + 1:04d}_{ci + 1:03d}.wav"
            attempts = 0
            while True:
                try:
                    self._synth_chunk(client, chunk, out)
                    break
                except WorkerError as e:
                    if self.cancel_event.is_set():
                        raise Cancelled()
                    if e.oom and j.cpu_fallback and device != "cpu" and attempts == 0:
                        attempts += 1
                        self.log("GPU memory ran out. Restarting the model on the CPU, this will be slower.")
                        client.kill()
                        client.stop()
                        client, device = self._load_tts("cpu")
                        switched = True
                        continue
                    raise JobError(f"Voice generation failed on paragraph {index + 1}: {e}")
            audio, sr = ap.read_mono(str(out))
            audio = ap.trim_silence(audio, sr)
            parts.append(audio)
            durations.append(len(audio) / sr)
        gap = j.chunk_gap_ms
        raw = ap.concat_audio(parts, sr, gap)
        raw_path = self.para_dir / f"para_{index + 1:04d}_raw.wav"
        final_path = self.para_dir / f"para_{index + 1:04d}.wav"
        ap.write_wav(str(raw_path), raw, sr)
        ap.change_speed(str(raw_path), str(final_path), j.speed)
        raw_path.unlink(missing_ok=True)
        for ci in range(len(chunks)):
            (self.para_dir / f"chunk_{index + 1:04d}_{ci + 1:03d}.wav").unlink(missing_ok=True)
        speed = j.speed if abs(j.speed - 1.0) >= 0.01 else 1.0
        chunk_times = []
        t = 0.0
        for chunk, orig, d in zip(chunks, origs, durations):
            chunk_times.append({"text": chunk, "orig": orig, "start": t / speed, "end": (t + d) / speed})
            t += d + gap / 1000.0
        rec = {
            "index": index,
            "text": text,
            "key": self.para_key(norm.spoken_text),
            "spoken": norm.spoken_text,
            "file": final_path.name,
            "sr": sr,
            "duration": ap.duration_of(str(final_path)),
            "chunks": chunk_times,
        }
        if switched:
            return client, device, rec
        return rec

    def _finalize_audio(self, records):
        j = self.job
        audios = []
        sr = None
        for rec in records:
            a, s = ap.read_mono(str(self.para_dir / rec["file"]))
            sr = sr or s
            audios.append(a)
        offsets = []
        t = 0.0
        pause = j.paragraph_pause_ms / 1000.0
        for rec, a in zip(records, audios):
            offsets.append(t)
            t += len(a) / sr + pause
        merged = ap.concat_audio(audios, sr, j.paragraph_pause_ms)
        wav_path = self.project_dir / "voiceover.wav"
        ap.write_wav(str(wav_path), merged, sr)
        if j.sample_rate and j.sample_rate != sr:
            tmp = self.project_dir / "_resampled.wav"
            ap.resample_wav(str(wav_path), str(tmp), j.sample_rate)
            tmp.replace(wav_path)
        mp3_path = self.project_dir / "voiceover.mp3"
        if j.output_format in ("mp3", "both"):
            ap.export_mp3(str(wav_path), str(mp3_path), j.mp3_bitrate)
        if j.output_format == "wav" and mp3_path.exists():
            mp3_path.unlink()
        for rec, off in zip(records, offsets):
            rec["offset"] = off
        return {"wav": str(wav_path), "mp3": str(mp3_path) if mp3_path.exists() else None, "duration": len(merged) / sr, "offsets": offsets}

    def _subtitles(self, result, records, span):
        j = self.job
        self._check()
        segments = None
        cues = None
        transcript = "\n".join(r["text"] for r in records) + "\n"
        if j.timing == "script":
            chunk_records = []
            for rec in records:
                for c in rec["chunks"]:
                    chunk_records.append({"text": c.get("orig") or c["text"], "start": rec["offset"] + c["start"], "end": rec["offset"] + c["end"]})
            cues = srt.cues_from_script_chunks(chunk_records, j.max_chars, j.max_lines)
        else:
            segments = self._transcribe(result, span)
            if j.timing == "aligned":
                cues = self._aligned_cues(segments, result)
                if cues is None:
                    self.log("The recognized words matched the script poorly, so the subtitles use the recognized text instead")
            if cues is None:
                cues = srt.segments_to_cues(segments, j.max_chars, j.max_lines, j.max_duration)
                transcript = srt.transcript_text(segments)
        if j.write_srt:
            p = self.project_dir / "subtitles.srt"
            p.write_text(srt.to_srt(cues), encoding="utf-8")
            result["srt"] = str(p)
        if j.write_vtt:
            p = self.project_dir / "subtitles.vtt"
            p.write_text(srt.to_vtt(cues), encoding="utf-8")
            result["vtt"] = str(p)
        if j.write_txt:
            p = self.project_dir / "transcript.txt"
            p.write_text(transcript, encoding="utf-8")
            result["txt"] = str(p)
        result["cues"] = len(cues)
        self.progress(98, "Subtitles saved")

    def _transcribe(self, result, span):
        j = self.job
        self.progress(span, "Preparing audio for transcription")
        asr_wav = self.project_dir / "_asr_16k.wav"
        ap.convert_for_asr(result["wav"], str(asr_wav))
        device = j.device
        client = self._start_worker(self.asr_model, device)
        try:
            self.progress(span + 3, f"Loading {self.asr_model.name}")
            try:
                client.request("load", model_dir=str(model_dir(self.settings, self.asr_model)), device=device, precision=j.precision)
            except WorkerError as e:
                if self.cancel_event.is_set():
                    raise Cancelled()
                if e.oom and j.cpu_fallback and device != "cpu":
                    self.log("GPU memory ran out while loading the subtitle model. Retrying on the CPU.")
                    client.kill()
                    client.stop()
                    client = self._start_worker(self.asr_model, "cpu")
                    client.request("load", model_dir=str(model_dir(self.settings, self.asr_model)), device="cpu", precision=j.precision)
                else:
                    raise JobError(f"Could not load the subtitle model: {e}")
            self.progress(span + 6, "Transcribing")
            lo, hi = span + 6, 96

            def on_event(ev):
                if "progress" in ev:
                    self.progress(int(lo + (hi - lo) * float(ev["progress"])), "Transcribing")
                elif ev.get("message"):
                    self.log("[worker] " + ev["message"])

            try:
                res = client.request("transcribe", on_event=on_event, audio=str(asr_wav), language=j.language, word_timestamps=True)
            except WorkerError as e:
                if self.cancel_event.is_set():
                    raise Cancelled()
                raise JobError(f"Transcription failed: {e}")
        finally:
            client.stop()
            self._client = None
            asr_wav.unlink(missing_ok=True)
        self.log("Subtitle model unloaded, GPU memory released")
        return res["segments"]

    def _aligned_cues(self, segments, result):
        j = self.job
        asr_words = segments_to_asr_words(segments)
        if not asr_words:
            return None
        spoken_all = []
        bounds = []
        for norm in self.norms:
            toks = norm.spoken_tokens()
            bounds.append((len(spoken_all), len(spoken_all) + len(toks)))
            spoken_all.extend(toks)
        times, ratio = align_tokens(spoken_all, asr_words, result["duration"])
        self.log(f"Script alignment: {ratio * 100:.0f}% of the words matched the recognized speech")
        if ratio < 0.5:
            return None
        cues = []
        for norm, (a, b) in zip(self.norms, bounds):
            words = original_words(norm, times[a:b])
            cues.extend(srt.cues_from_words(words, j.max_chars, j.max_lines, j.max_duration))
        return srt.fix_overlaps(cues)
