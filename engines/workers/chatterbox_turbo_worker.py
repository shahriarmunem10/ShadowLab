import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "voice": None}


def load(req, emit):
    common.ensure_watermarker(emit)
    from chatterbox.tts_turbo import ChatterboxTurboTTS

    device = common.pick_device(req.get("device", "auto"))
    emit(message=f"Loading Chatterbox-Turbo on {device}")
    STATE["model"] = ChatterboxTurboTTS.from_local(req["model_dir"], device)
    STATE["voice"] = None
    return {"device": device}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["voice"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    ref = req.get("ref_audio")
    if ref:
        STATE["model"].prepare_conditionals(ref)
        STATE["voice"] = ref
    return {}


def synth(req, emit):
    import soundfile as sf

    params = req.get("params") or {}
    model = STATE["model"]
    if STATE["voice"] is None and model.conds is None:
        raise RuntimeError("This model needs a reference voice longer than 5 seconds")
    wav = model.generate(
        req["text"],
        temperature=float(params.get("temperature", 0.8)),
        top_p=float(params.get("top_p", 0.95)),
        repetition_penalty=float(params.get("repetition_penalty", 1.2)),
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
