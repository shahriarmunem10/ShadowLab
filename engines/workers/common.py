import gc
import json
import os
import sys
import traceback

_proto = None


def _init_streams():
    global _proto
    try:
        sys.stdin.reconfigure(encoding="utf-8")
    except Exception:
        pass
    fd = os.dup(1)
    os.dup2(2, 1)
    _proto = os.fdopen(fd, "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr


def send(obj):
    _proto.write(json.dumps(obj, ensure_ascii=False) + "\n")
    _proto.flush()


def serve(handlers):
    _init_streams()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        rid = req.get("id")
        cmd = req.get("cmd")
        if cmd == "quit":
            break

        def emit(_rid=rid, **kw):
            payload = {"id": _rid, "event": True}
            payload.update(kw)
            send(payload)

        try:
            fn = handlers.get(cmd)
            if fn is None:
                raise ValueError(f"Unknown command: {cmd}")
            res = fn(req, emit) or {}
            out = {"id": rid, "done": True, "ok": True}
            out.update(res)
            send(out)
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            send({
                "id": rid,
                "done": True,
                "ok": False,
                "error": msg,
                "trace": traceback.format_exc(),
                "oom": "out of memory" in msg.lower(),
            })


def pick_device(pref):
    try:
        import torch

        if pref == "cpu":
            return "cpu"
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def torch_dtype(name, device):
    import torch

    if device == "cpu":
        return torch.float32
    return {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}.get(name, torch.bfloat16)


def free_memory():
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def to_numpy(audio):
    import numpy as np

    if hasattr(audio, "detach"):
        audio = audio.detach().float().cpu().numpy()
    audio = np.asarray(audio, dtype="float32")
    if audio.ndim > 1:
        audio = audio.squeeze()
    if audio.ndim > 1:
        audio = audio.mean(axis=0)
    return audio


def torch_report():
    try:
        import torch

        return {"torch": torch.__version__, "cuda_build": torch.version.cuda, "cuda_available": bool(torch.cuda.is_available())}
    except Exception as e:
        return {"torch": f"unavailable ({e})", "cuda_available": False}


def ensure_watermarker(emit):
    import perth

    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        perth.PerthImplicitWatermarker = perth.DummyWatermarker
        emit(message="The Perth watermark library could not be loaded, continuing without the invisible watermark")
