import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow
from app.theme import apply_theme
from model_manager.catalog import load_catalog
from system.settings import Settings


def run():
    tmp = tempfile.mkdtemp()
    s = Settings()
    s.data["data_root"] = tmp
    s.data["models_dir"] = ""
    s.data["outputs_dir"] = ""
    s.ensure_dirs()
    app = QApplication([])
    apply_theme(app, 'shadow_violet')
    win = MainWindow(s, load_catalog())
    win.show()
    st = win.studio
    st.editor.setPlainText("Hello world. This is a test.\n\nSecond paragraph.")
    st.update_counts()
    print(st.counts.text())
    for lang in ("bn", "en"):
        st.language.set_value(lang, True)
        print(lang, [st.tts.itemText(i) for i in range(st.tts.count())], [st.asr.itemText(i) for i in range(st.asr.count())])
        print("voice:", [st.voice.itemText(i) for i in range(st.voice.count())], "params:", list(st.param_widgets))
    job = st.build_job()
    print(job.tts_model_id, job.asr_model_id, job.language)
    for row in range(5):
        win.sidebar.nav.setCurrentRow(row)
        app.processEvents()
    win.settings_page.check_system()
    print(win.settings_page.report.toPlainText())
    win.close()
    print("GUI SMOKE OK")


if __name__ == "__main__":
    run()
