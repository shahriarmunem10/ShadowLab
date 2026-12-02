import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "device": "cpu"}
CPU_THREADS = os.cpu_count() or 4


def _add_dll_dirs():
    if os.name != "nt":
        return
    for p in sys.path:
        nv = os.path.join(p, "nvidia")
        if os.path.isdir(nv):
            for sub in os.listdir(nv):
                b = os.path.join(nv, sub, "bin")
                if os.path.isdir(b):
                    try:
                        os.add_dll_directory(b)
                    except Exception:
                        pass
                    os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")


def load(req, emit):
    _add_dll_dirs()
    from faster_whisper import WhisperModel

    pref = req.get("device", "auto")
    attempts = []
    if pref != "cpu":
        attempts.append(("cuda", "float16"))
    attempts.append(("cpu", "int8"))
    last = None
    for device, ctype in attempts:
        try:
            emit(message=f"Loading Whisper Large-v3 on {device} ({ctype})")
            STATE["model"] = WhisperModel(req["model_dir"], device=device, compute_type=ctype, cpu_threads=CPU_THREADS)
            STATE["device"] = device
            return {"device": device}
        except Exception as e:
            last = e
            emit(message=f"Could not load on {device}: {e}")
    raise last


def unload(req=None, emit=None):
    STATE["model"] = None
    common.free_memory()
    return {}


def _load_audio(path):
    import numpy as np
    import soundfile as sf

    data, sr = sf.read(path, dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    if sr != 16000:
        n = int(len(data) * 16000 / sr)
        data = np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data).astype("float32")
    return data


def transcribe(req, emit):
    model = STATE["model"]
    audio = _load_audio(req["audio"])
    language = req.get("language")
    if language in ("", "auto", "detect"):
        language = None
    segments, info = model.transcribe(
        audio,
        language=language,
        task=req.get("task", "transcribe"),
        word_timestamps=bool(req.get("word_timestamps", True)),
        vad_filter=bool(req.get("vad_filter", False)),
        beam_size=int(req.get("beam_size", 5)),
        condition_on_previous_text=False,
    )
    total = float(info.duration or 0.0)
    out = []
    for seg in segments:
        words = [{"start": float(w.start), "end": float(w.end), "word": w.word} for w in (seg.words or [])]
        out.append({"start": float(seg.start), "end": float(seg.end), "text": seg.text.strip(), "words": words})
        if total > 0:
            emit(progress=min(float(seg.end) / total, 1.0))
    return {"segments": out, "duration": total, "language": info.language}


def check(req, emit):
    info = common.torch_report()
    res = load(req, emit)
    info.update(res)
    unload()
    return info


def describe(req, emit):
    return {"info": common.torch_report()}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "transcribe": transcribe, "check": check, "describe": describe})
