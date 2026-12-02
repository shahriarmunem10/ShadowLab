import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import engines.engine_manager as em
from model_manager.catalog import ModelDef
from model_manager import status
from pipeline.generator import Generator, JobConfig
from system.settings import Settings

em.WORKER_DIR = ROOT / "tests" / "fake_workers"


def make_env(settings, model):
    py = status.env_python(settings, model)
    py.parent.mkdir(parents=True, exist_ok=True)
    if py.exists() or py.is_symlink():
        py.unlink()
    os.symlink(sys.executable, py)
    d = status.model_dir(settings, model)
    d.mkdir(parents=True, exist_ok=True)
    (d / "install.json").write_text('{"repo":"x","complete":true,"files":{}}')
    status.write_ready(d, {"ok": True})


def run():
    tmp = Path(tempfile.mkdtemp())
    s = Settings()
    s.data["data_root"] = str(tmp)
    s.data["models_dir"] = ""
    s.data["outputs_dir"] = ""
    s.ensure_dirs()
    tts = ModelDef(id="fake_tts", name="Fake TTS", kind="tts", languages=["en"], repo="x/x", worker="fake_tts.py", supports_cloning=True)
    asr = ModelDef(id="fake_asr", name="Fake ASR", kind="asr", languages=["en"], repo="x/y", worker="fake_asr.py")
    catalog = {tts.id: tts, asr.id: asr}
    make_env(s, tts)
    make_env(s, asr)
    script = "First paragraph here. It has two sentences, and a comma.\n\nSecond paragraph is a little longer, so that it needs to be split into more than one chunk when the limit is small. Another sentence follows it.\n\nThird."
    log = []
    pcts = []
    job = JobConfig(project_name="Test Project", script=script, language="en", tts_model_id="fake_tts", speed=1.25, output_format="both", subtitles=True, asr_model_id="fake_asr", chunk_chars=80)
    g = Generator(s, catalog, job, progress=lambda p, m: pcts.append((p, m)), log=log.append)
    res = g.run()
    pd = Path(res["project_dir"])
    names = sorted(p.name for p in pd.iterdir())
    print("files:", names)
    print("para files:", sorted(p.name for p in (pd / "paragraph_audio").iterdir()))
    print("duration:", round(res["duration"], 2), "cues:", res["cues"])
    print((pd / "subtitles.srt").read_text()[:400])
    assert (pd / "voiceover.wav").exists() and (pd / "voiceover.mp3").exists() and (pd / "subtitles.srt").exists()
    assert pcts[-1][0] == 100
    log2 = []
    job2 = JobConfig(project_name="Test Project", script=script, language="en", tts_model_id="fake_tts", speed=1.25, output_format="wav", subtitles=False, chunk_chars=80)
    g2 = Generator(s, catalog, job2, log=log2.append)
    g2.run()
    assert any("already generated" in l for l in log2), log2
    job3 = JobConfig(project_name="Test Project", script=script, language="en", tts_model_id="fake_tts", speed=1.25, subtitles=True, asr_model_id="fake_asr", timing="script", chunk_chars=80, only_paragraphs=[1])
    g3 = Generator(s, catalog, job3, log=log2.append)
    r3 = g3.run()
    print("script timing cues:", r3["cues"])
    print((pd / "subtitles.srt").read_text()[:300])
    os.environ["FAKE_ASR_MODE"] = "echo"
    script2 = "In 1969, Dr. Smith paid $5 million for it.\n\nThe second paragraph ends here, and it is long enough to need more than one chunk."
    job4 = JobConfig(project_name="Aligned", script=script2, language="en", tts_model_id="fake_tts", subtitles=True, asr_model_id="fake_asr", timing="aligned", write_vtt=True, chunk_chars=60)
    log4 = []
    g4 = Generator(s, catalog, job4, log=log4.append)
    r4 = g4.run()
    pd4 = Path(r4["project_dir"])
    text4 = (pd4 / "subtitles.srt").read_text()
    print(text4)
    assert "1969," in text4 and "Dr. Smith" in text4 and "$5 million" in text4, text4
    assert (pd4 / "subtitles.vtt").read_text().startswith("WEBVTT")
    assert any("Script alignment" in l for l in log4), log4
    spoken_meta = (pd4 / "paragraph_audio" / "paragraphs.json").read_text()
    assert "nineteen sixty nine" in spoken_meta
    job5 = JobConfig(project_name="Aligned", script=script2, language="en", tts_model_id="fake_tts", subtitles=True, asr_model_id="fake_asr", timing="script", chunk_chars=60)
    r5 = Generator(s, catalog, job5, log=log4.append).run()
    t5 = (pd4 / "subtitles.srt").read_text()
    assert "1969," in t5 and "Dr. Smith" in t5, t5
    shutil.rmtree(tmp, ignore_errors=True)
    print("PIPELINE TEST OK")


if __name__ == "__main__":
    run()
