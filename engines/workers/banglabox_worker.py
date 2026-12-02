import glob
import inspect
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "mode": None, "dir": None, "ref": None, "device": "cpu", "synth_fn": None, "sr": 24000}

REF_NAMES = ("ref", "reference", "ref_audio", "ref_wav", "audio_prompt", "audio_prompt_path", "prompt", "speaker_wav", "voice")
TEXT_NAMES = ("text", "sentence", "prompt_text")
OUT_NAMES = ("out", "output", "out_path", "output_path", "save_path", "path")
METHOD_NAMES = ("synthesize", "generate", "tts", "infer", "synth", "__call__")


def _describe_module(mod, emit):
    cls = getattr(mod, "BanglaTTS", None)
    if cls is None:
        emit(message="infer.py has no BanglaTTS class. Module members: " + ", ".join(n for n in dir(mod) if not n.startswith("_")))
        return
    try:
        emit(message=f"BanglaTTS.__init__{inspect.signature(cls.__init__)}")
    except Exception:
        pass
    for n in dir(cls):
        if n.startswith("_") and n != "__call__":
            continue
        fn = getattr(cls, n)
        if callable(fn):
            try:
                emit(message=f"BanglaTTS.{n}{inspect.signature(fn)}")
            except Exception:
                pass


def _build_instance(cls, model_dir, device, emit):
    sig = inspect.signature(cls.__init__)
    kwargs = {}
    for name, p in sig.parameters.items():
        if name == "self" or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        low = name.lower()
        if "device" in low:
            kwargs[name] = device
        elif low in ("ckpt_dir", "checkpoint_dir", "checkpoint", "ckpt", "root", "repo_dir", "model_dir", "base_dir"):
            if p.default is inspect.Parameter.empty:
                kwargs[name] = model_dir
        elif p.default is inspect.Parameter.empty:
            raise TypeError(f"Cannot fill required parameter '{name}'")
    emit(message=f"Constructing BanglaTTS with {kwargs}")
    return cls(**kwargs)


def _make_api_synth(instance):
    for mname in METHOD_NAMES:
        fn = getattr(instance, mname, None)
        if not callable(fn):
            continue
        sig = inspect.signature(fn)
        names = list(sig.parameters)
        text_p = next((n for n in names if n.lower() in TEXT_NAMES), None)
        ref_p = next((n for n in names if n.lower() in REF_NAMES), None)
        out_p = next((n for n in names if n.lower() in OUT_NAMES), None)
        if text_p is None:
            continue

        def call(text, ref, out, fn=fn, text_p=text_p, ref_p=ref_p, out_p=out_p):
            kwargs = {text_p: text}
            if ref_p:
                kwargs[ref_p] = ref
            if out_p:
                kwargs[out_p] = out
            res = fn(**kwargs)
            return res, bool(out_p)

        return mname, call
    return None, None


def load(req, emit):
    model_dir = req["model_dir"]
    device = common.pick_device(req.get("device", "auto"))
    STATE.update({"dir": model_dir, "device": device, "model": None, "mode": "cli", "synth_fn": None})
    infer_dir = os.path.join(model_dir, "inference")
    infer_py = os.path.join(infer_dir, "infer.py")
    if not os.path.exists(infer_py):
        raise FileNotFoundError(f"inference/infer.py not found in {model_dir}")
    os.chdir(model_dir)
    if infer_dir not in sys.path:
        sys.path.insert(0, infer_dir)
    try:
        import importlib

        mod = importlib.import_module("infer")
        _describe_module(mod, emit)
        cls = getattr(mod, "BanglaTTS")
        instance = _build_instance(cls, model_dir, device, emit)
        mname, call = _make_api_synth(instance)
        if call is None:
            raise RuntimeError("No usable synthesis method found on BanglaTTS")
        STATE["model"] = instance
        STATE["synth_fn"] = call
        STATE["mode"] = "api"
        emit(message=f"BanglaTTS loaded in API mode using method '{mname}' on {device}")
    except Exception as e:
        emit(message=f"API mode unavailable ({type(e).__name__}: {e}). Falling back to the command-line script, which reloads the model for every chunk and is slower.")
        STATE["mode"] = "cli"
    return {"device": device, "mode": STATE["mode"]}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["synth_fn"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    ref = req.get("ref_audio")
    if not ref:
        default = os.path.join(STATE["dir"], "voices", "reference_merged.wav")
        ref = default if os.path.exists(default) else None
    STATE["ref"] = ref
    return {"ref": ref}


def _write_result(res, out):
    import numpy as np
    import soundfile as sf

    sr = STATE["sr"]
    if isinstance(res, tuple) and len(res) == 2 and isinstance(res[1], int):
        res, sr = res
    elif isinstance(res, tuple):
        res = res[0]
    model = STATE["model"]
    for attr in ("sr", "sample_rate", "sampling_rate"):
        if hasattr(model, attr) and isinstance(getattr(model, attr), int):
            sr = getattr(model, attr)
            break
    audio = common.to_numpy(res)
    if audio.size == 0:
        raise RuntimeError("The model returned empty audio")
    sf.write(out, audio, int(sr))
    return int(sr), int(audio.shape[0])


def _synth_cli(text, ref, out):
    script = os.path.join(STATE["dir"], "inference", "infer.py")
    cmd = [sys.executable, script, "--text", text, "--out", out]
    if ref:
        cmd += ["--ref", ref]
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run(cmd, cwd=STATE["dir"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if r.returncode != 0:
        raise RuntimeError("infer.py failed: " + (r.stderr or r.stdout)[-800:])
    import soundfile as sf

    info = sf.info(out)
    return int(info.samplerate), int(info.frames)


def synth(req, emit):
    text = req["text"]
    out = req["out"]
    ref = STATE.get("ref")
    if STATE["mode"] == "api":
        res, wrote = STATE["synth_fn"](text, ref, out)
        if wrote and os.path.exists(out):
            import soundfile as sf

            info = sf.info(out)
            return {"sr": int(info.samplerate), "samples": int(info.frames)}
        sr, n = _write_result(res, out)
        return {"sr": sr, "samples": n}
    sr, n = _synth_cli(text, ref, out)
    return {"sr": sr, "samples": n}


def check(req, emit):
    info = common.torch_report()
    res = load(req, emit)
    info.update(res)
    files = sorted(os.path.relpath(p, req["model_dir"]) for p in glob.glob(os.path.join(req["model_dir"], "**", "*"), recursive=True) if os.path.isfile(p))
    emit(message="Model files: " + ", ".join(files[:40]))
    unload()
    return info


def describe(req, emit):
    return {"info": common.torch_report()}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
