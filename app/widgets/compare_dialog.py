import tempfile
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from app import icons
from app.threads import SampleThread
from app.widgets.common import Card, icon_button, label
from app.widgets.player import AudioPlayer
from model_manager.catalog import models_for
from model_manager.status import READY, compute_status
from voice_library.builtin import list_voices


class Side(Card):
    use_requested = Signal(str, object)

    def __init__(self, tag, dialog):
        super().__init__(f"Voice {tag}", None, "mic")
        self.dialog = dialog
        self.tag = tag
        self.thread = None
        self.path = None
        self.model_box = QComboBox()
        self.voice_box = QComboBox()
        self.status = label("", "dim", True)
        self.play = icon_button("play", "Play", object_name="ghost")
        self.use = icon_button("check", "Use in Studio", object_name="ghost")
        self.play.setEnabled(False)
        self.use.setEnabled(False)
        self.body.addWidget(self.model_box)
        self.body.addWidget(self.voice_box)
        self.body.addWidget(self.status)
        row = QHBoxLayout()
        row.addWidget(self.play)
        row.addWidget(self.use)
        self.body.addLayout(row)
        self.model_box.currentIndexChanged.connect(self.fill_voices)
        self.play.clicked.connect(lambda: dialog.player.play(self.path) if self.path else None)
        self.use.clicked.connect(lambda: self.use_requested.emit(self.model_box.currentData(), self.voice_box.currentData()))

    def fill_models(self, models, settings):
        self.model_box.blockSignals(True)
        self.model_box.clear()
        for m in models:
            ok = compute_status(settings, m) == READY
            self.model_box.addItem(m.name if ok else f"{m.name}  (not ready)", m.id)
        self.model_box.blockSignals(False)
        self.fill_voices()

    def fill_voices(self):
        self.voice_box.clear()
        mid = self.model_box.currentData()
        model = self.dialog.catalog.get(mid) if mid else None
        entries = list_voices(self.dialog.settings, self.dialog.store, model)
        for name, v in entries:
            self.voice_box.addItem(name, v)
        self.voice_box.setEnabled(bool(entries))
        if model is not None and not entries:
            self.voice_box.addItem("Fixed voice" if not model.supports_cloning else "Add a voice first", None)

    def generate(self, text, language, out_path):
        mid = self.model_box.currentData()
        if not mid:
            return False
        model = self.dialog.catalog[mid]
        voice = self.voice_box.currentData()
        params = {p["name"]: p["default"] for p in model.params}
        self.path = None
        self.play.setEnabled(False)
        self.use.setEnabled(False)
        self.status.setText("Generating...")
        self.thread = SampleThread(self.dialog.settings, model, voice, text, language, params, out_path, self)
        self.thread.done.connect(self._done)
        self.thread.failed.connect(self._failed)
        self.thread.finished.connect(self.dialog.side_finished)
        self.thread.start()
        return True

    def _done(self, path):
        self.path = path
        self.status.setText("Ready to play")
        self.play.setEnabled(True)
        self.use.setEnabled(True)

    def _failed(self, msg):
        self.status.setText("Failed: " + msg[:300])

    def busy(self):
        return self.thread is not None and self.thread.isRunning()


class CompareDialog(QDialog):
    def __init__(self, settings, catalog, store, language, text, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.catalog = catalog
        self.store = store
        self.language = language
        self.player = AudioPlayer(self)
        self.setWindowTitle("Compare voices")
        self.resize(860, 640)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(14)
        lay.addWidget(label("Compare voices", "title"))
        lay.addWidget(label("Generate the same short passage with two different voices and listen side by side. Models run one after the other to protect your memory.", "subtitle", True))
        self.text = QPlainTextEdit(text[:300])
        self.text.setMaximumHeight(110)
        lay.addWidget(self.text)
        row = QHBoxLayout()
        row.setSpacing(14)
        self.a = Side("A", self)
        self.b = Side("B", self)
        row.addWidget(self.a)
        row.addWidget(self.b)
        lay.addLayout(row, 1)
        models = models_for(catalog, "tts", language)
        self.a.fill_models(models, settings)
        self.b.fill_models(models, settings)
        if self.b.model_box.count() > 1:
            self.b.model_box.setCurrentIndex(1)
        bottom = QHBoxLayout()
        self.go = QPushButton("Generate both")
        self.go.setObjectName("primary")
        close = QPushButton("Close")
        bottom.addStretch(1)
        bottom.addWidget(close)
        bottom.addWidget(self.go)
        lay.addLayout(bottom)
        self.go.clicked.connect(self.run_both)
        close.clicked.connect(self.close)
        self.tmp = Path(tempfile.mkdtemp(prefix="shadowlab_compare_"))
        self.queue = []

    def run_both(self):
        text = self.text.toPlainText().strip()
        if not text:
            return
        self.go.setEnabled(False)
        self.queue = [(self.b, "b")]
        self.a.generate(text, self.language, self.tmp / "a.wav") or self.side_finished()

    def side_finished(self):
        if self.a.busy() or self.b.busy():
            return
        if self.queue:
            side, name = self.queue.pop()
            text = self.text.toPlainText().strip()
            if not side.generate(text, self.language, self.tmp / f"{name}.wav"):
                self.go.setEnabled(True)
            return
        self.go.setEnabled(True)

    def closeEvent(self, event):
        self.player.stop()
        for s in (self.a, self.b):
            if s.busy():
                s.thread.cancel()
                s.thread.wait(3000)
        super().closeEvent(event)
