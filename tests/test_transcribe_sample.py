import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import soundfile as sf

import engines.engine_manager as em
from model_manager.catalog import ModelDef
from pipeline.sample import synthesize_sample
from pipeline.transcribe import TranscribeOptions, Transcriber
from system.settings import Settings
from tests.test_pipeline import make_env

em.WORKER_DIR = ROOT / "tests" / "fake_workers"


def run():
    tmp = Path(tempfile.mkdtemp())
    s = Settings()
    s.data["data_root"] = str(tmp)
    s.ensure_dirs()
    tts = ModelDef(id="fake_tts", name="Fake TTS", kind="tts", languages=["en"], repo="x/x", worker="fake_tts.py", supports_cloning=True)
    asr = ModelDef(id="fake_asr", name="Fake ASR", kind="asr", languages=["en"], repo="x/y", worker="fake_asr.py", multilingual=True)
    make_env(s, tts)
    make_env(s, asr)
    out = tmp / "sample.wav"
    synthesize_sample(s, tts, None, "Hello there, this is a test.", "en", {}, out)
    assert out.exists() and sf.info(str(out)).frames > 1000
    print("sample synthesis OK")
    media = tmp / "clip.wav"
    sr = 16000
    sf.write(str(media), (0.2 * np.sin(2 * np.pi * 330 * np.arange(sr * 8) / sr)).astype("float32"), sr)
    opt = TranscribeOptions(model_id="fake_asr", want_txt=True, want_srt=True, want_vtt=True, files=[str(media)], out_dir=str(tmp / "out"))
    results = Transcriber(s, {"fake_asr": asr}, opt).run()
    r = results[0]
    assert Path(r["srt"]).exists() and Path(r["vtt"]).exists() and Path(r["txt"]).exists()
    assert Path(r["vtt"]).read_text().startswith("WEBVTT")
    opt2 = TranscribeOptions(model_id="fake_asr", task="translate", files=[str(media)], out_dir=str(tmp / "out"))
    asr.multilingual = False
    try:
        Transcriber(s, {"fake_asr": asr}, opt2).run()
        raise SystemExit("translate should be rejected on English-only models")
    except Exception as e:
        assert "multilingual" in str(e).lower()
    print("TRANSCRIBE/SAMPLE OK")


if __name__ == "__main__":
    run()
