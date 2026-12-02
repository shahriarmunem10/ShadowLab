import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "pipes": {}, "voice": None, "dir": None, "device": "cpu"}
REPO = "hexgrad/Kokoro-82M"


def load(req, emit):
    from kokoro import KModel

    device = common.pick_device(req.get("device", "auto"))
    d = req["model_dir"]
    emit(message=f"Loading Kokoro on {device}")
    model = KModel(repo_id=REPO, config=os.path.join(d, "config.json"), model=os.path.join(d, "kokoro-v1_0.pth"))
    STATE["model"] = model.to(device).eval()
    STATE["pipes"] = {}
    STATE["dir"] = d
    STATE["device"] = device
    STATE["voice"] = None
    return {"device": device}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["pipes"] = {}
    common.free_memory()
    return {}


def _pipe(lang):
    from kokoro import KPipeline

    if lang not in STATE["pipes"]:
        STATE["pipes"][lang] = KPipeline(lang_code=lang, repo_id=REPO, model=STATE["model"])
    return STATE["pipes"][lang]


def set_voice(req, emit):
    ref = req.get("ref_audio")
    if not ref:
        ref = os.path.join(STATE["dir"], "voices", "af_heart.pt")
    STATE["voice"] = ref
    return {"voice": ref}


def _synth_text(text, out):
    import numpy as np
    import soundfile as sf

    voice = STATE["voice"] or os.path.join(STATE["dir"], "voices", "af_heart.pt")
    lang = os.path.basename(voice)[0]
    if lang not in ("a", "b"):
        lang = "a"
    chunks = []
    for result in _pipe(lang)(text, voice=voice, speed=1.0, split_pattern=None):
        if result.audio is not None:
            chunks.append(common.to_numpy(result.audio))
    if not chunks:
        raise RuntimeError("Kokoro returned no audio")
    audio = np.concatenate(chunks)
    sf.write(out, audio, 24000)
    return int(audio.shape[0])


def synth(req, emit):
    n = _synth_text(req["text"], req["out"])
    return {"sr": 24000, "samples": n}


def check(req, emit):
    import tempfile

    info = common.torch_report()
    res = load(req, emit)
    info["device"] = res["device"]
    set_voice({"ref_audio": None}, emit)
    out = os.path.join(tempfile.gettempdir(), "shadowlab_kokoro_check.wav")
    emit(message="Running a short test phrase (the first run prepares the English language helper)")
    _synth_text("Hello from ShadowLab.", out)
    if os.path.exists(out):
        os.remove(out)
    unload()
    return info


def describe(req, emit):
    return {"info": common.torch_report()}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
