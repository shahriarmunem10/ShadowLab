import os
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app import icons
from app.threads import TranscribeThread
from app.widgets.common import icon_button, label
from app.widgets.subtitle_editor import SubtitleEditor
from model_manager.status import READY, compute_status
from pipeline.transcribe import AUDIO_VIDEO_EXT, LANGUAGES, TranscribeOptions

AUDIO_EXTS = {x.lstrip("*") for x in AUDIO_VIDEO_EXT.split()}


class DropZone(QFrame):
    def __init__(self, on_files):
        super().__init__()
        self.setObjectName("dropZone")
        self.on_files = on_files
        self.setAcceptDrops(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(6)
        ic = QLabel()
        icons.bind_label(ic, "upload", "accent", 28)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(ic)
        t = label("Drop audio or video files here", "h2")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        s = label("WAV, MP3, M4A, FLAC, MP4, MKV, MOV and more", "dim")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(s)
        b = QPushButton("Browse files...")
        b.setObjectName("ghost")
        b.clicked.connect(self.browse)
        lay.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)

    def browse(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select audio or video", "", f"Media ({AUDIO_VIDEO_EXT});;All files (*)")
        if files:
            self.on_files(files)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.setProperty("active", "true")
            self.style().unpolish(self)
            self.style().polish(self)

    def dragLeaveEvent(self, e):
        self.setProperty("active", "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, e):
        self.dragLeaveEvent(e)
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if files:
            self.on_files(files)


class QuickTranscribe(QDialog):
    def __init__(self, settings, catalog, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.catalog = catalog
        self.thread = None
        self.results = []
        self.setWindowTitle("Quick Transcribe")
        self.resize(520, 760)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        head = QHBoxLayout()
        ic = QLabel()
        icons.bind_label(ic, "transcribe", "accent", 26)
        head.addWidget(ic)
        head.addWidget(label("Quick Transcribe", "title"))
        head.addStretch(1)
        lay.addLayout(head)
        lay.addWidget(label("Turn any audio or video into text and subtitles, fully offline.", "subtitle"))
        self.drop = DropZone(self.add_files)
        lay.addWidget(self.drop)
        self.files = QListWidget()
        self.files.setMaximumHeight(96)
        lay.addWidget(self.files)
        form = QFormLayout()
        form.setSpacing(10)
        self.model = QComboBox()
        for m in catalog.values():
            if m.kind == "asr":
                ok = compute_status(settings, m) == READY
                self.model.addItem(m.name if ok else f"{m.name}  (not ready)", m.id)
        for i in range(self.model.count()):
            if self.model.itemData(i) == "whisper_tiny_en" and "not ready" not in self.model.itemText(i):
                self.model.setCurrentIndex(i)
        self.task = QComboBox()
        self.task.addItem("Transcribe", "transcribe")
        self.task.addItem("Translate to English", "translate")
        self.language = QComboBox()
        for name, code in LANGUAGES:
            self.language.addItem(name, code)
        form.addRow("Model", self.model)
        form.addRow("Task", self.task)
        form.addRow("Language", self.language)
        lay.addLayout(form)
        self.adv_btn = QPushButton("Advanced")
        self.adv_btn.setObjectName("ghost")
        self.adv_btn.setCheckable(True)
        lay.addWidget(self.adv_btn)
        self.adv = QWidget()
        al = QFormLayout(self.adv)
        al.setContentsMargins(0, 0, 0, 0)
        self.word_ts = QCheckBox("Word-level timings")
        self.vad = QCheckBox("Extract speech (skip silence and music)")
        self.beam = QSpinBox()
        self.beam.setRange(1, 10)
        self.beam.setValue(5)
        self.line_len = QSpinBox()
        self.line_len.setRange(20, 90)
        self.line_len.setValue(42)
        al.addRow(self.word_ts)
        al.addRow(self.vad)
        al.addRow("Accuracy (beam size)", self.beam)
        al.addRow("Characters per line", self.line_len)
        self.adv.setVisible(False)
        lay.addWidget(self.adv)
        self.adv_btn.toggled.connect(self.adv.setVisible)
        exp = QHBoxLayout()
        exp.addWidget(label("Export", "muted"))
        self.want_txt = QCheckBox("TXT")
        self.want_srt = QCheckBox("SRT")
        self.want_vtt = QCheckBox("VTT")
        self.want_srt.setChecked(True)
        for c in (self.want_txt, self.want_srt, self.want_vtt):
            exp.addWidget(c)
        exp.addStretch(1)
        lay.addLayout(exp)
        self.out_label = label("", "dim", True)
        lay.addWidget(self.out_label)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        lay.addWidget(self.bar)
        self.status = label("Ready", "muted", True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        self.btn_folder = icon_button("folder", "Open folder", object_name="ghost")
        self.btn_edit = icon_button("text", "Edit subtitles", object_name="ghost")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("danger")
        self.btn_cancel.setEnabled(False)
        self.btn_run = QPushButton("Run")
        self.btn_run.setObjectName("primary")
        row.addWidget(self.btn_folder)
        row.addWidget(self.btn_edit)
        row.addStretch(1)
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_run)
        lay.addLayout(row)
        self.btn_edit.setEnabled(False)
        self.btn_run.clicked.connect(self.run)
        self.btn_cancel.clicked.connect(self.cancel)
        self.btn_folder.clicked.connect(self.open_folder)
        self.btn_edit.clicked.connect(self.edit)
        self.model.currentIndexChanged.connect(self.on_model)
        self.on_model()

    def current_model(self):
        return self.catalog.get(self.model.currentData())

    def on_model(self):
        m = self.current_model()
        multi = bool(m and m.multilingual)
        self.task.setEnabled(multi)
        if not multi:
            self.task.setCurrentIndex(0)
        only_en = bool(m and m.languages == ["en"] and not m.multilingual)
        only_bn = bool(m and m.languages == ["bn"])
        self.language.setEnabled(not only_en and not only_bn)
        if only_en:
            self.language.setCurrentIndex(self.language.findData("en"))
        if only_bn:
            self.language.setCurrentIndex(self.language.findData("bn"))
        self.out_label.setText(f"Files are saved in {self.settings.outputs_dir / 'Transcriptions'}")

    def add_files(self, files):
        for f in files:
            if Path(f).suffix.lower() in AUDIO_EXTS and not self.files.findItems(f, Qt.MatchFlag.MatchExactly):
                self.files.addItem(f)

    def options(self):
        return TranscribeOptions(
            model_id=self.model.currentData(),
            task=self.task.currentData(),
            language=self.language.currentData(),
            word_timestamps=self.word_ts.isChecked(),
            vad_filter=self.vad.isChecked(),
            beam_size=self.beam.value(),
            want_txt=self.want_txt.isChecked(),
            want_srt=self.want_srt.isChecked(),
            want_vtt=self.want_vtt.isChecked(),
            max_chars=self.line_len.value(),
            device=self.settings.get("device"),
            precision=self.settings.get("precision"),
            cpu_fallback=bool(self.settings.get("cpu_fallback")),
            files=[self.files.item(i).text() for i in range(self.files.count())],
        )

    def run(self):
        if self.thread and self.thread.isRunning():
            return
        self.results = []
        self.btn_run.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.btn_edit.setEnabled(False)
        self.bar.setValue(0)
        self.thread = TranscribeThread(self.settings, self.catalog, self.options(), self)
        self.thread.progress.connect(lambda p, m: (self.bar.setValue(p), self.status.setText(m)))
        self.thread.succeeded.connect(self.on_done)
        self.thread.failed.connect(self.on_failed)
        self.thread.cancelled.connect(lambda: self.finish("Cancelled"))
        self.thread.start()

    def finish(self, text):
        self.btn_run.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.status.setText(text)

    def on_done(self, results):
        self.results = results
        names = ", ".join(Path(r["file"]).stem for r in results)
        self.finish(f"Done: {names}")
        self.bar.setValue(100)
        self.btn_edit.setEnabled(any(r.get("srt") for r in results))

    def on_failed(self, msg):
        self.finish("Failed")
        QMessageBox.warning(self, "Quick Transcribe", msg)

    def cancel(self):
        if self.thread and self.thread.isRunning():
            self.status.setText("Cancelling...")
            self.thread.cancel()

    def open_folder(self):
        d = self.settings.outputs_dir / "Transcriptions"
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def edit(self):
        for r in self.results:
            if r.get("srt"):
                SubtitleEditor(r["srt"], None, self).exec()
                break

    def closeEvent(self, event):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
            self.thread.wait(4000)
        super().closeEvent(event)
