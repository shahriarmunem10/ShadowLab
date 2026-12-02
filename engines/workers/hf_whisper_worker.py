import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"pipe": None, "device": "cpu"}


def load(req, emit):
    from transformers import pipeline

    device = common.pick_device(req.get("device", "auto"))
    dtype = common.torch_dtype("fp16" if device == "cuda" else "fp32", device)
    emit(message=f"Loading Whisper Large-v3-Turbo-BN on {device}")
    STATE["pipe"] = pipeline(
        "automatic-speech-recognition",
        model=req["model_dir"],
        torch_dtype=dtype,
        device="cuda:0" if device == "cuda" else "cpu",
    )
    STATE["device"] = device
    return {"device": device}


def unload(req=None, emit=None):
    STATE["pipe"] = None
    common.free_memory()
    return {}


def transcribe(req, emit):
    import numpy as np
    import soundfile as sf

    audio, sr = sf.read(req["audio"], dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    duration = float(len(audio)) / float(sr)
    emit(message=f"Transcribing {duration:.0f}s of audio")
    result = STATE["pipe"](
        {"raw": np.asarray(audio), "sampling_rate": int(sr)},
        chunk_length_s=30,
        stride_length_s=5,
        batch_size=4,
        return_timestamps=True,
        generate_kwargs={"language": "bengali", "task": "transcribe"},
    )
    segments = []
    for ch in result.get("chunks", []):
        start, end = ch.get("timestamp", (None, None))
        if start is None:
            continue
        if end is None:
            end = duration
        text = (ch.get("text") or "").strip()
        if text:
            segments.append({"start": float(start), "end": float(end), "text": text, "words": []})
    if not segments and result.get("text"):
        segments.append({"start": 0.0, "end": duration, "text": result["text"].strip(), "words": []})
    return {"segments": segments, "duration": duration}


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
