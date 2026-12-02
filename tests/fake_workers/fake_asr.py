import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "engines", "workers"))
import common


def load(req, emit):
    return {"device": "cpu"}


def transcribe(req, emit):
    import soundfile as sf

    info = sf.info(req["audio"])
    dur = info.frames / info.samplerate
    script = os.path.join(os.path.dirname(req["audio"]), "script.txt")
    if os.path.exists(script) and os.environ.get("FAKE_ASR_MODE") == "echo":
        words = open(script, encoding="utf-8").read().split()
    else:
        words = "this is a fake transcript produced for testing the subtitle pipeline end to end".split()
    step = dur / len(words)
    wl = [{"start": i * step, "end": (i + 1) * step, "word": " " + w} for i, w in enumerate(words)]
    emit(progress=0.5)
    return {"segments": [{"start": 0.0, "end": dur, "text": " ".join(words), "words": wl}], "duration": dur, "language": "en"}


if __name__ == "__main__":
    common.serve({"load": load, "transcribe": transcribe, "unload": lambda r, e: {}})
