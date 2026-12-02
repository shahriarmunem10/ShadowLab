import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "voice": None}


def load(req, emit):
    common.ensure_watermarker(emit)
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    device = common.pick_device(req.get("device", "auto"))
    emit(message=f"Loading Chatterbox Multilingual V3 on {device}")
    STATE["model"] = ChatterboxMultilingualTTS.from_local(req["model_dir"], device, t3_model="v3")
    STATE["voice"] = None
    return {"device": device}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["voice"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    ref = req.get("ref_audio")
    exaggeration = float((req.get("params") or {}).get("exaggeration", 0.5))
    if ref:
        STATE["model"].prepare_conditionals(ref, exaggeration=exaggeration)
        STATE["voice"] = ref
    return {}


def synth(req, emit):
    import soundfile as sf

    params = req.get("params") or {}
    model = STATE["model"]
    if STATE["voice"] is None and model.conds is None:
        raise RuntimeError("This model needs a reference voice")
    wav = model.generate(
        req["text"],
        language_id=req.get("language_id", "en"),
        exaggeration=float(params.get("exaggeration", 0.5)),
        cfg_weight=float(params.get("cfg_weight", 0.5)),
        temperature=float(params.get("temperature", 0.8)),
    )
    audio = common.to_numpy(wav)
    sf.write(req["out"], audio, int(model.sr))
    return {"sr": int(model.sr), "samples": int(audio.shape[0])}


def check(req, emit):
    info = common.torch_report()
    res = load(req, emit)
    info["device"] = res["device"]
    unload()
    return info


def describe(req, emit):
    return {"info": common.torch_report()}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
