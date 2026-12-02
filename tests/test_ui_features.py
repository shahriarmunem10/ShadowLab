import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["LVS_NO_AUDIO"] = "1"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import theme
from app.main_window import MainWindow
from app.theme import apply_theme
from model_manager.catalog import load_catalog
from pipeline.export import available_files, export_files
from system.settings import Settings


def run():
    tmp = Path(tempfile.mkdtemp())
    s = Settings()
    s.data["data_root"] = str(tmp)
    s.ensure_dirs()
    s.save = lambda: None
    app = QApplication([])
    apply_theme(app, "shadow_violet")
    w = MainWindow(s, load_catalog())
    w.show()
    for name in theme.THEMES:
        w.change_theme(name)
        QTest.qWait(30)
        assert theme.theme_name() == name
    w.toggle_theme()
    assert theme.theme_name() in theme.THEMES
    w.sidebar.set_collapsed(True, False)
    assert w.sidebar.width() == 78 or w.sidebar.maximumWidth() == 78
    w.sidebar.set_collapsed(False, False)
    assert w.sidebar.maximumWidth() == 232
    w.first_launch_star()
    assert w.star.isVisible() and s.get("first_run_done")
    w.star._never()
    from app import branding
    assert not branding.should_show_first_launch(s)
    st = w.studio
    st.ring.set_value(40)
    st.ring.finish()
    QTest.qWait(700)
    assert st.ring.get_display() > 90
    proj = tmp / "p"
    proj.mkdir()
    for n in ("voiceover.wav", "subtitles.srt", "transcript.txt"):
        (proj / n).write_text("x")
    result = {"wav": str(proj / "voiceover.wav"), "srt": str(proj / "subtitles.srt"), "txt": str(proj / "transcript.txt"), "project_dir": str(proj)}
    assert len(available_files(result)) == 3
    dest, copied = export_files(result, tmp / "out", ["wav", "srt"], True, "Test")
    assert len(copied) == 3 and (tmp / "out" / "Test.zip").exists()
    assert s.exports_dir.name == "Exports"
    st.language.set_value("en", True)
    st.tts.setCurrentIndex(st.tts.findData("qwen3_tts_17b_design"))
    QTest.qWait(50)
    assert not st.design_edit.isHidden() and st.voice.isHidden() and not st.btn_save_designed.isHidden()
    st.design_edit.setPlainText("A warm, deep male narrator with a calm tone")
    v = st.current_voice()
    assert v["instruct"].startswith("A warm") and v["design"]
    st.tts.setCurrentIndex(st.tts.findData("qwen3_tts_17b_custom"))
    QTest.qWait(50)
    assert st.design_edit.isHidden() and not st.voice.isHidden() and not st.instruct_edit.isHidden()
    assert st.voice.count() == 9
    st.instruct_edit.setText("Very calm")
    v = st.current_voice()
    assert v["speaker"] == "Ryan" and v["instruct"] == "Very calm"
    st.tts.setCurrentIndex(st.tts.findData("qwen3_tts_06b_custom"))
    QTest.qWait(50)
    assert st.instruct_edit.isHidden()
    assert st.current_voice()["instruct"] == ""
    st.tts.setCurrentIndex(st.tts.findData("qwen3_tts_06b_base"))
    QTest.qWait(50)
    assert not st.voice_drop.isHidden() and st.design_edit.isHidden()
    w.close()
    print("UI FEATURES OK")


if __name__ == "__main__":
    run()
