import json
import shutil
import time
import uuid
from pathlib import Path

from audio.processing import convert_to_wav, duration_of


class VoiceStore:
    def __init__(self, settings):
        self.settings = settings

    @property
    def root(self):
        return self.settings.voices_dir

    def _meta_path(self, voice_id):
        return self.root / voice_id / "voice.json"

    def list(self):
        voices = []
        if not self.root.exists():
            return voices
        for d in sorted(self.root.iterdir()):
            meta = d / "voice.json"
            if meta.exists():
                try:
                    data = json.loads(meta.read_text(encoding="utf-8"))
                    data["path"] = str(d / data["file"])
                    voices.append(data)
                except Exception:
                    continue
        voices.sort(key=lambda v: v.get("created", 0))
        return voices

    def get(self, voice_id):
        for v in self.list():
            if v["id"] == voice_id:
                return v
        return None

    def import_audio(self, source, name, models, ref_text=""):
        voice_id = uuid.uuid4().hex[:10]
        d = self.root / voice_id
        d.mkdir(parents=True, exist_ok=True)
        original = d / ("original" + Path(source).suffix.lower())
        shutil.copy2(source, original)
        wav = d / "reference.wav"
        convert_to_wav(str(original), str(wav), sample_rate=24000, mono=True)
        data = {
            "id": voice_id,
            "name": name,
            "file": "reference.wav",
            "models": list(models),
            "ref_text": ref_text,
            "duration": round(duration_of(str(wav)), 2),
            "created": time.time(),
            "source_name": Path(source).name,
        }
        self._meta_path(voice_id).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return data

    def update(self, voice_id, **fields):
        p = self._meta_path(voice_id)
        data = json.loads(p.read_text(encoding="utf-8"))
        data.update(fields)
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return data

    def delete(self, voice_id):
        d = self.root / voice_id
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)

    def for_model(self, model_id):
        return [v for v in self.list() if model_id in v.get("models", [])]
