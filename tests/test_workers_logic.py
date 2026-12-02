import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engines" / "workers"))

import numpy as np
import soundfile as sf


class FakeInner:
    def __init__(self, kind):
        self.tts_model_type = kind


class FakeModel:
    calls = []

    def __init__(self, kind):
        self.model = FakeInner(kind)

    @classmethod
    def from_pretrained(cls, path, **kw):
        kind = Path(path).name
        return cls(kind)

    def get_supported_speakers(self):
        return ["Ryan", "Aiden"]

    def create_voice_clone_prompt(self, **kw):
        FakeModel.calls.append(("prompt", kw))
        return "PROMPT"

    def generate_voice_clone(self, **kw):
        FakeModel.calls.append(("clone", kw))
        return [np.zeros(2400, dtype="float32")], 24000

    def generate_custom_voice(self, **kw):
        FakeModel.calls.append(("custom", kw))
        return [np.zeros(2400, dtype="float32")], 24000

    def generate_voice_design(self, **kw):
        FakeModel.calls.append(("design", kw))
        return [np.zeros(2400, dtype="float32")], 24000


def run():
    torch_stub = types.ModuleType("torch")
    torch_stub.float32 = "float32"
    torch_stub.float16 = "float16"
    torch_stub.bfloat16 = "bfloat16"
    torch_stub.__version__ = "0"
    torch_stub.version = types.SimpleNamespace(cuda=None)
    torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False, empty_cache=lambda: None)
    sys.modules["torch"] = torch_stub
    stub = types.ModuleType("qwen_tts")
    stub.Qwen3TTSModel = FakeModel
    sys.modules["qwen_tts"] = stub
    import qwen_worker as qw

    tmp = Path(tempfile.mkdtemp())
    out = str(tmp / "o.wav")
    emit = lambda **kw: None
    FakeModel.from_pretrained = classmethod(lambda cls, path, **kw: cls(Path(path).name))
    d = tmp / "custom_voice"
    qw.load({"model_dir": str(d), "device": "cpu"}, emit)
    assert qw.STATE["mode"] == "custom_voice"
    qw.set_voice({"voice": {"speaker": "Aiden", "instruct": "Very calm"}}, emit)
    qw.synth({"text": "Hello", "out": out, "language": "English"}, emit)
    kind, kw = FakeModel.calls[-1]
    assert kind == "custom" and kw["speaker"] == "Aiden" and kw["instruct"] == "Very calm"
    try:
        qw.set_voice({"voice": {"speaker": "Nobody"}}, emit)
        raise SystemExit("unknown speaker should fail")
    except RuntimeError as e:
        assert "Ryan" in str(e)
    qw.load({"model_dir": str(tmp / "voice_design"), "device": "cpu"}, emit)
    assert qw.STATE["mode"] == "voice_design"
    try:
        qw.set_voice({"voice": {"instruct": ""}}, emit)
        raise SystemExit("empty description should fail")
    except RuntimeError:
        pass
    qw.set_voice({"voice": {"instruct": "A deep calm narrator"}}, emit)
    qw.synth({"text": "Hello", "out": out, "language": "English"}, emit)
    kind, kw = FakeModel.calls[-1]
    assert kind == "design" and kw["instruct"] == "A deep calm narrator"
    qw.load({"model_dir": str(tmp / "base"), "device": "cpu"}, emit)
    assert qw.STATE["mode"] == "base"
    ref = tmp / "ref.wav"
    sf.write(str(ref), np.zeros(24000, dtype="float32"), 24000)
    qw.set_voice({"ref_audio": str(ref), "ref_text": "hi"}, emit)
    qw.synth({"text": "Hello", "out": out, "language": "English"}, emit)
    assert FakeModel.calls[-1][0] == "clone"
    print("qwen modes OK")

    import faster_whisper_worker as fw

    wav = tmp / "stereo.wav"
    sf.write(str(wav), np.random.randn(44100 * 2, 2).astype("float32") * 0.1, 44100)
    arr = fw._load_audio(str(wav))
    assert arr.ndim == 1 and abs(len(arr) - 32000) < 5 and arr.dtype == np.float32
    print("whisper audio loading OK")
    print("WORKER LOGIC OK")


if __name__ == "__main__":
    run()
