from engines.engine_manager import WorkerClient, WorkerError
from model_manager.status import READY, compute_status, model_dir

LANG_NAMES = {"en": ("English", "en"), "bn": ("Bengali", "bn")}


class SampleError(Exception):
    pass


def synthesize_sample(settings, model, voice, text, language, params, out_path, device="auto", precision="bf16", log=None, holder=None):
    log = log or (lambda s: None)
    if compute_status(settings, model) != READY:
        raise SampleError(f"{model.name} is not ready. Download or repair it in the Model Library first.")
    if model.needs_reference and not voice:
        raise SampleError(f"{model.name} needs a reference voice.")
    if model.voice_mode == "design" and not (voice or {}).get("instruct", "").strip():
        raise SampleError("Describe the voice you want first.")
    lang_name, lang_id = LANG_NAMES.get(language, ("English", "en"))
    client = WorkerClient(settings, model, log, device=device)
    if holder is not None:
        holder["client"] = client
    client.start()
    try:
        client.request("load", model_dir=str(model_dir(settings, model)), device=device, precision=precision)
        client.request("set_voice", ref_audio=(voice or {}).get("path"), ref_text=(voice or {}).get("ref_text", ""), params=params or {}, voice=voice or {})
        client.request("synth", text=text, out=str(out_path), language=lang_name, language_id=lang_id, params=params or {})
    except WorkerError as e:
        raise SampleError(str(e))
    finally:
        client.stop()
    return str(out_path)
