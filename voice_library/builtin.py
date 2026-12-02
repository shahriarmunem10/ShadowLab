from pathlib import Path

from model_manager.status import model_dir

PREFIX = {"af": "American, female", "am": "American, male", "bf": "British, female", "bm": "British, male"}
PREFERRED = ["af_heart", "af_bella", "af_nicole", "am_michael", "am_adam", "bf_emma", "bm_george"]


def builtin_voices(settings, model):
    if not model.builtin_voices:
        return []
    d = model_dir(settings, model)
    files = sorted(Path(d).glob(model.builtin_voices)) if d.exists() else []
    voices = []
    for f in files:
        stem = f.stem
        prefix = stem.split("_")[0]
        name = stem.split("_", 1)[-1].replace("_", " ").title()
        region = PREFIX.get(prefix)
        label = f"{name}  ({region})" if region else name
        voices.append({"id": f"builtin:{stem}", "name": label, "path": str(f), "builtin": True, "stem": stem, "ref_text": ""})
    voices.sort(key=lambda v: (PREFERRED.index(v["stem"]) if v["stem"] in PREFERRED else 99, v["stem"]))
    return voices


def list_voices(settings, store, model):
    entries = []
    if model is None:
        return entries
    if model.voice_mode == "speakers":
        for name, desc in model.speakers:
            entries.append((f"{name}  -  {desc}", {"id": f"speaker:{name}", "name": name, "speaker": name, "builtin": True, "instruct": "", "ref_text": ""}))
        return entries
    if model.voice_mode == "design":
        entries.append(("Described in the Studio", {"id": "design", "name": "Designed voice", "design": True, "instruct": "A calm, warm, clear narrator voice with steady documentary pacing", "ref_text": ""}))
        return entries
    built = builtin_voices(settings, model)
    if model.builtin_voices:
        for v in built:
            entries.append((v["name"], v))
        return entries
    if model.supports_cloning:
        if not model.needs_reference:
            entries.append(("Built-in default voice", None))
        for v in store.for_model(model.id):
            entries.append((v["name"], v))
    return entries
