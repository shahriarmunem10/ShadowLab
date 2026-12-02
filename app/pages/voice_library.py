from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.widgets.common import Card, chip, icon_button, label
from app.widgets.player import AudioPlayer
from app.widgets.voice_dialog import VoiceDialog
from voice_library.store import VoiceStore

AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}


class VoiceLibraryPage(QWidget):
    changed = Signal()

    def __init__(self, settings, catalog, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.catalog = catalog
        self.store = VoiceStore(settings)
        self.player = AudioPlayer(self)
        self.setAcceptDrops(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(label("Voice Library", "title"))
        lay.addWidget(label("Reference voices stay on this computer. Drop WAV or MP3 recordings anywhere on this page to add them.", "subtitle", True))
        support = QHBoxLayout()
        support.setSpacing(8)
        for m in catalog.values():
            if m.kind == "tts":
                if m.builtin_voices:
                    support.addWidget(chip(f"{m.name}: built-in voices"))
                else:
                    support.addWidget(chip(f"{m.name}: {'cloning' if m.supports_cloning else 'fixed voice'}", m.supports_cloning))
        support.addStretch(1)
        lay.addLayout(support)
        card = Card()
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Name", "Length", "Works with", "Transcript"])
        hh = self.table.horizontalHeader()
        for i in (0, 2, 3):
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)
        card.body.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_import = icon_button("plus", "Import voice", object_name="accent", color="onaccent")
        self.btn_play = icon_button("play", "Preview", object_name="ghost")
        self.btn_stop = icon_button("stop", "Stop", object_name="ghost")
        self.btn_edit = icon_button("text", "Rename / edit", object_name="ghost")
        self.btn_delete = icon_button("trash", "Delete", object_name="danger", color="bad")
        for b in (self.btn_import, self.btn_play, self.btn_stop, self.btn_edit, self.btn_delete):
            row.addWidget(b)
        row.addStretch(1)
        card.body.addLayout(row)
        lay.addWidget(card, 1)
        self.btn_import.clicked.connect(lambda: self.import_voice(None))
        self.btn_play.clicked.connect(self.preview)
        self.btn_stop.clicked.connect(self.player.stop)
        self.btn_edit.clicked.connect(self.edit_voice)
        self.btn_delete.clicked.connect(self.delete_voice)
        self.voices = []
        self.reload()

    def reload(self):
        self.voices = self.store.list()
        self.table.setRowCount(0)
        for v in self.voices:
            r = self.table.rowCount()
            self.table.insertRow(r)
            names = ", ".join(self.catalog[m].name for m in v.get("models", []) if m in self.catalog) or "none"
            self.table.setItem(r, 0, QTableWidgetItem(v["name"]))
            self.table.setItem(r, 1, QTableWidgetItem(f"{v.get('duration', 0):.1f}s"))
            self.table.setItem(r, 2, QTableWidgetItem(names))
            self.table.setItem(r, 3, QTableWidgetItem((v.get("ref_text") or "")[:80]))

    def current(self):
        r = self.table.currentRow()
        if 0 <= r < len(self.voices):
            return self.voices[r]
        return None

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in AUDIO_EXTS:
                self.import_voice(u.toLocalFile())

    def import_voice(self, path):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Select reference audio", "", "Audio (*.wav *.mp3 *.m4a *.flac *.ogg)")
        if not path:
            return
        dlg = VoiceDialog(self.catalog, name=Path(path).stem, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name, models, ref_text = dlg.values()
        if not name:
            QMessageBox.warning(self, "Voice", "Please enter a name.")
            return
        try:
            self.store.import_audio(path, name, models, ref_text)
        except Exception as e:
            QMessageBox.critical(self, "Import failed", str(e))
            return
        self.reload()
        self.changed.emit()

    def preview(self):
        v = self.current()
        if v:
            self.player.play(v["path"])

    def edit_voice(self):
        v = self.current()
        if not v:
            return
        dlg = VoiceDialog(self.catalog, name=v["name"], models=v.get("models", []), ref_text=v.get("ref_text", ""), parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name, models, ref_text = dlg.values()
        if not name:
            return
        self.store.update(v["id"], name=name, models=models, ref_text=ref_text)
        self.reload()
        self.changed.emit()

    def delete_voice(self):
        v = self.current()
        if not v:
            return
        if QMessageBox.question(self, "Delete voice", f"Delete the voice profile '{v['name']}'?") == QMessageBox.StandardButton.Yes:
            self.player.stop()
            self.store.delete(v["id"])
            self.reload()
            self.changed.emit()
