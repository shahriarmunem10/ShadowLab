from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.widgets.player import AudioPlayer
from subtitles.srt import Cue, format_time, parse_srt, parse_time, to_srt


class SubtitleEditor(QDialog):
    def __init__(self, srt_path, audio_path=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Subtitle Editor")
        self.resize(900, 600)
        self.srt_path = Path(srt_path)
        self.audio_path = audio_path
        self.player = AudioPlayer(self)
        layout = QVBoxLayout(self)
        hint = QLabel("Double-click a cell to edit. Times use HH:MM:SS,mmm. Select a row and press Play to hear it.")
        hint.setObjectName("muted")
        layout.addWidget(hint)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Start", "End", "Text"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setDefaultSectionSize(48)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.btn_play = QPushButton("Play from selected")
        self.btn_stop = QPushButton("Stop")
        self.btn_add = QPushButton("Add row")
        self.btn_del = QPushButton("Delete row")
        self.btn_merge = QPushButton("Merge with next")
        self.btn_save = QPushButton("Save")
        self.btn_save.setObjectName("primary")
        for b in (self.btn_play, self.btn_stop, self.btn_add, self.btn_del, self.btn_merge):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.btn_save)
        layout.addLayout(row)
        self.btn_play.clicked.connect(self.play_selected)
        self.btn_stop.clicked.connect(self.player.stop)
        self.btn_add.clicked.connect(self.add_row)
        self.btn_del.clicked.connect(self.delete_row)
        self.btn_merge.clicked.connect(self.merge_next)
        self.btn_save.clicked.connect(self.save)
        self.btn_play.setEnabled(bool(audio_path))
        self.load()

    def load(self):
        cues = []
        if self.srt_path.exists():
            cues = parse_srt(self.srt_path.read_text(encoding="utf-8"))
        self.table.setRowCount(0)
        for c in cues:
            self._append(format_time(c.start), format_time(c.end), c.text)

    def _append(self, start, end, text):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(start))
        self.table.setItem(r, 1, QTableWidgetItem(end))
        self.table.setItem(r, 2, QTableWidgetItem(text))

    def add_row(self):
        r = self.table.currentRow()
        start = "00:00:00,000"
        if r >= 0:
            start = self.table.item(r, 1).text()
        self._append(start, start, "")

    def delete_row(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)

    def merge_next(self):
        r = self.table.currentRow()
        if r < 0 or r + 1 >= self.table.rowCount():
            return
        self.table.item(r, 1).setText(self.table.item(r + 1, 1).text())
        merged = (self.table.item(r, 2).text() + " " + self.table.item(r + 1, 2).text()).strip()
        self.table.item(r, 2).setText(merged)
        self.table.removeRow(r + 1)

    def play_selected(self):
        r = self.table.currentRow()
        if r < 0 or not self.audio_path:
            return
        try:
            t = parse_time(self.table.item(r, 0).text())
        except ValueError:
            return
        self.player.play(self.audio_path, int(t * 1000))

    def collect(self):
        cues = []
        for r in range(self.table.rowCount()):
            try:
                s = parse_time(self.table.item(r, 0).text())
                e = parse_time(self.table.item(r, 1).text())
            except ValueError as ex:
                raise ValueError(f"Row {r + 1}: {ex}")
            if e < s:
                raise ValueError(f"Row {r + 1}: end time is before start time")
            cues.append(Cue(s, e, self.table.item(r, 2).text().strip()))
        return cues

    def save(self):
        try:
            cues = self.collect()
        except ValueError as ex:
            QMessageBox.warning(self, "Cannot save", str(ex))
            return
        self.srt_path.write_text(to_srt(cues), encoding="utf-8")
        QMessageBox.information(self, "Saved", f"Saved {len(cues)} subtitles to {self.srt_path.name}")
