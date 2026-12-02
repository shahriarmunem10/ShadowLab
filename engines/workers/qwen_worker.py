import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "mode": "base", "prompt": None, "key": None, "speaker": None, "instruct": ""}


def load(req, emit):
    from qwen_tts import Qwen3TTSModel

    device = common.pick_device(req.get("device", "auto"))
    precision = req.get("precision", "bf16")
    dtype = common.torch_dtype(precision, device)
    emit(message=f"Loading Qwen3-TTS on {device} ({str(dtype).replace('torch.', '')})")
    kwargs = {"dtype": dtype, "device_map": "cuda:0" if device == "cuda" else "cpu"}
    try:
        model = Qwen3TTSModel.from_pretrained(req["model_dir"], attn_implementation="sdpa", **kwargs)
    except TypeError:
        model = Qwen3TTSModel.from_pretrained(req["model_dir"], **kwargs)
    STATE["model"] = model
    STATE["mode"] = getattr(model.model, "tts_model_type", "base")
    STATE["prompt"] = None
    STATE["key"] = None
    emit(message=f"Qwen3-TTS model type: {STATE['mode']}")
    return {"device": device, "mode": STATE["mode"]}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["prompt"] = None
    STATE["key"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    mode = STATE["mode"]
    voice = req.get("voice") or {}
    if mode == "custom_voice":
        speaker = voice.get("speaker") or "Ryan"
        supported = STATE["model"].get_supported_speakers()
        if supported and speaker not in supported:
            raise RuntimeError(f"Speaker '{speaker}' is not available. Choose one of: {', '.join(supported)}")
        STATE["speaker"] = speaker
        STATE["instruct"] = (voice.get("instruct") or "").strip()
        return {"speaker": speaker}
    if mode == "voice_design":
        instruct = (voice.get("instruct") or "").strip()
        if not instruct:
            raise RuntimeError("Describe the voice you want first, for example: a warm, deep male narrator with a calm documentary tone")
        STATE["instruct"] = instruct
        return {}
    ref = req.get("ref_audio")
    if not ref:
        raise RuntimeError("This Qwen3-TTS model needs a reference voice")
    text = (req.get("ref_text") or "").strip()
    key = (ref, text)
    if STATE["key"] == key and STATE["prompt"] is not None:
        return {"icl": bool(text)}
    STATE["prompt"] = STATE["model"].create_voice_clone_prompt(ref_audio=ref, ref_text=text or None, x_vector_only_mode=not text)
    STATE["key"] = key
    return {"icl": bool(text)}


def synth(req, emit):
    import soundfile as sf

    model = STATE["model"]
    mode = STATE["mode"]
    language = req.get("language", "English")
    params = req.get("params") or {}
    kw = {k: params[k] for k in ("temperature", "top_p", "top_k", "repetition_penalty", "max_new_tokens") if k in params}
    if mode == "custom_voice":
        wavs, sr = model.generate_custom_voice(text=req["text"], language=language, speaker=STATE["speaker"], instruct=STATE["instruct"] or None, **kw)
    elif mode == "voice_design":
        wavs, sr = model.generate_voice_design(text=req["text"], language=language, instruct=STATE["instruct"], **kw)
    else:
        if STATE["prompt"] is None:
            raise RuntimeError("No reference voice has been set for Qwen3-TTS")
        wavs, sr = model.generate_voice_clone(text=req["text"], language=language, voice_clone_prompt=STATE["prompt"], **kw)
    audio = common.to_numpy(wavs[0])
    sf.write(req["out"], audio, int(sr))
    return {"sr": int(sr), "samples": int(audio.shape[0])}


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
