import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "engines", "workers"))
import common

STATE = {"voice": None}


def load(req, emit):
    emit(message="fake tts loaded")
    return {"device": "cpu"}


def set_voice(req, emit):
    STATE["voice"] = req.get("ref_audio")
    return {}


def synth(req, emit):
    import numpy as np
    import soundfile as sf

    text = req["text"]
    sr = 24000
    dur = max(len(text) * 0.05, 0.5)
    t = np.arange(int(sr * dur)) / sr
    audio = (0.3 * np.sin(2 * np.pi * 220 * t)).astype("float32")
    pad = np.zeros(int(sr * 0.3), dtype="float32")
    sf.write(req["out"], np.concatenate([pad, audio, pad]), sr)
    return {"sr": sr}


def unload(req, emit):
    return {}


if __name__ == "__main__":
    common.serve({"load": load, "set_voice": set_voice, "synth": synth, "unload": unload, "check": load})
