import glob
import os
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"synth": None}

DECOMPOSE = {"\u09dc": "\u09a1\u09bc", "\u09dd": "\u09a2\u09bc", "\u09df": "\u09af\u09bc"}


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    for k, v in DECOMPOSE.items():
        text = text.replace(k, v)
    return text


def _find_files(model_dir):
    files = [p for p in glob.glob(os.path.join(model_dir, "**", "*"), recursive=True) if os.path.isfile(p)]
    ckpts = [p for p in files if p.lower().endswith((".pth", ".pt")) and "_hf_cache" not in p]
    configs = [p for p in files if os.path.basename(p).lower() in ("config.json", "config.yaml") and "_hf_cache" not in p]
    return files, ckpts, configs


def load(req, emit):
    from TTS.utils.synthesizer import Synthesizer

    model_dir = req["model_dir"]
    device = common.pick_device(req.get("device", "auto"))
    files, ckpts, configs = _find_files(model_dir)
    emit(message="Model files: " + ", ".join(sorted(os.path.relpath(p, model_dir) for p in files)[:40]))
    if not ckpts or not configs:
        raise FileNotFoundError("Could not find a .pth checkpoint and config.json in the model folder")
    best = sorted(ckpts, key=lambda p: ("best" not in os.path.basename(p).lower(), -os.path.getsize(p)))[0]
    emit(message=f"Using checkpoint {os.path.relpath(best, model_dir)} and config {os.path.relpath(configs[0], model_dir)}")
    STATE["synth"] = Synthesizer(tts_checkpoint=best, tts_config_path=configs[0], use_cuda=(device == "cuda"))
    return {"device": device}


def unload(req=None, emit=None):
    STATE["synth"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    return {}


def synth(req, emit):
    import numpy as np
    import soundfile as sf

    s = STATE["synth"]
    wav = s.tts(normalize(req["text"]))
    audio = np.asarray(wav, dtype="float32")
    sr = int(s.output_sample_rate)
    sf.write(req["out"], audio, sr)
    return {"sr": sr, "samples": int(audio.shape[0])}


def check(req, emit):
    info = common.torch_report()
    res = load(req, emit)
    info.update(res)
    unload()
    return info


def describe(req, emit):
    return {"info": common.torch_report()}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
