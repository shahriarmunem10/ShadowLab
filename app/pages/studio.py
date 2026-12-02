import tempfile
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import icons
from app.theme import set_state
from app.threads import GenerateThread, SampleThread
from app.widgets.anim import ButtonAnimator
from app.widgets.common import Card, LabeledSlider, Segmented, chip, glow, icon_button, label, pill, toast
from app.widgets.compare_dialog import CompareDialog
from app.widgets.export_dialog import ExportDialog
from app.widgets.ring import RingProgress
from app.widgets.lexicon_dialog import LexiconDialog
from app.widgets.player import AudioPlayer
from app.widgets.subtitle_editor import SubtitleEditor
from app.widgets.voice_dialog import VoiceDialog
from app.widgets.waveform import Waveform
from subtitles.srt import format_time, parse_srt
from system.logs import get_logger
from audio.chunker import count_words, estimate_seconds, format_duration, split_paragraphs
from model_manager.catalog import models_for
from model_manager.status import READY, compute_status
from pipeline.generator import JobConfig, safe_name
from textnorm.normalizer import load_lexicon, normalize
from voice_library.builtin import list_voices
from voice_library.store import VoiceStore

AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".opus", ".aac"}
SAMPLE_TEXT = {"en": "This is a short sample so you can hear how this voice sounds.", "bn": "এটি একটি ছোট নমুনা, যাতে আপনি কণ্ঠস্বরটি শুনতে পারেন।"}

PRESETS = {
    "CPU Fast": {"device": "cpu", "en": ("kokoro_82m", "whisper_tiny_en", "aligned"), "bn": ("emtiazz_bangla_vits", None, "script")},
    "Balanced": {"device": "auto", "en": ("chatterbox_turbo", "whisper_base_en", "aligned"), "bn": ("banglabox_chatterbox", "whisper_large_v3_turbo_bn", "aligned")},
    "Best quality (GPU)": {"device": "auto", "en": ("chatterbox_mtl_v3", "whisper_large_v3_turbo", "aligned"), "bn": ("banglabox_chatterbox", "whisper_large_v3_turbo_bn", "aligned")},
}


class VoiceDrop(QFrame):
    file_dropped = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        ic = QLabel()
        icons.bind_label(ic, "upload", "accent", 22)
        lay.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Clone your own voice", "h2"))
        col.addWidget(label("Drop a clean 5 to 15 second recording here, or press Add voice", "dim", True))
        lay.addLayout(col, 1)

    def _active(self, on):
        self.setProperty("active", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._active(True)

    def dragLeaveEvent(self, e):
        self._active(False)

    def dropEvent(self, e):
        self._active(False)
        for u in e.mimeData().urls():
            if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in AUDIO_EXTS:
                self.file_dropped.emit(u.toLocalFile())
                break


class DetailsDialog(QDialog):
    play_requested = Signal(dict)
    regenerate_requested = Signal(int)

    def __init__(self, paragraphs, log_text, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Details")
        self.resize(900, 620)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(label("Paragraphs and log", "h2"))
        lay.addWidget(label("Replay or regenerate a single paragraph. The log is also saved in the Logs folder.", "dim", True))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["#", "Text", "Length", "", ""])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        for rec in paragraphs:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(str(rec["index"] + 1)))
            self.table.setItem(r, 1, QTableWidgetItem(rec["text"]))
            self.table.setItem(r, 2, QTableWidgetItem(f"{rec['duration']:.1f}s"))
            bp = icon_button("play", "Play", object_name="ghost")
            br = icon_button("sparkle", "Regenerate", object_name="ghost")
            bp.clicked.connect(lambda _=False, rec=rec: self.play_requested.emit(rec))
            br.clicked.connect(lambda _=False, i=rec["index"]: self.regenerate_requested.emit(i))
            self.table.setCellWidget(r, 3, bp)
            self.table.setCellWidget(r, 4, br)
            self.table.setRowHeight(r, 48)
        self.table.setColumnWidth(3, 110)
        self.table.setColumnWidth(4, 150)
        lay.addWidget(self.table, 3)
        self.log = QPlainTextEdit(log_text)
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 2)


class StudioPage(QWidget):
    generation_succeeded = Signal(dict)
    generation_failed = Signal(str)
    open_models_requested = Signal()
    quick_transcribe_requested = Signal()

    def __init__(self, settings, catalog, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.catalog = catalog
        self.store = VoiceStore(settings)
        self.player = AudioPlayer(self)
        self.thread = None
        self.sample_thread = None
        self._test_path = None
        self._test_text = ""
        self.result = None
        self.last_job = None
        self.param_widgets = {}
        self.setAcceptDrops(True)
        self.count_timer = QTimer(self)
        self.count_timer.setSingleShot(True)
        self.count_timer.setInterval(300)
        self.count_timer.timeout.connect(self.update_counts)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        root.addLayout(self._build_header())
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(14)
        split.addWidget(self._build_script_card())
        split.addWidget(self._build_settings_panel())
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 3)
        split.setSizes([700, 470])
        root.addWidget(split, 6)
        root.addWidget(self._build_action_bar())
        root.addWidget(self._build_results(), 2)
        for combo in self.findChildren(QComboBox):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(16)
        self.on_language_changed()
        self.update_counts()

    def _build_header(self):
        row = QHBoxLayout()
        row.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Studio", "title"))
        col.addWidget(label("Paste a script, pick a voice, press Generate.", "subtitle"))
        row.addLayout(col)
        row.addStretch(1)
        self.project = QLineEdit("My Voiceover")
        self.project.setPlaceholderText("Project name")
        self.language = Segmented([("English", "en"), ("বাংলা", "bn")])
        idx = self.settings.get("last_language")
        self.language.set_value(idx if idx in ("en", "bn") else "en")
        self.language.changed.connect(self.on_language_changed)
        row.addWidget(self.language)
        self.btn_preset = icon_button("bolt", "Presets", object_name="ghost")
        menu = QMenu(self)
        for name in PRESETS:
            menu.addAction(name, lambda n=name: self.apply_preset(n))
        self.btn_preset.setMenu(menu)
        self.btn_compare = icon_button("compare", "Compare voices", object_name="ghost")
        self.btn_quick = icon_button("transcribe", "Quick Transcribe", object_name="ghost")
        row.addWidget(self.btn_preset)
        row.addWidget(self.btn_compare)
        row.addWidget(self.btn_quick)
        self.btn_compare.clicked.connect(self.open_compare)
        self.btn_quick.clicked.connect(self.quick_transcribe_requested.emit)
        return row

    def _build_script_card(self):
        card = Card("Script", "Blank lines separate paragraphs", "text")
        prow = QHBoxLayout()
        prow.setSpacing(10)
        prow.addWidget(label("Project", "muted"))
        prow.addWidget(self.project, 1)
        card.body.addLayout(prow)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Paste your documentary script here...")
        self.editor.textChanged.connect(self.count_timer.start)
        card.body.addWidget(self.editor, 1)
        self.counts = label("", "dim")
        card.body.addWidget(self.counts)
        row = QHBoxLayout()
        row.setSpacing(8)
        b_import = icon_button("upload", "Import TXT", object_name="ghost")
        b_paste = icon_button("download", "Paste", object_name="ghost")
        b_clear = icon_button("trash", "Clear", object_name="ghost")
        b_spoken = icon_button("sparkle", "Spoken text", "See how numbers and abbreviations will be read", "ghost")
        b_lex = icon_button("mic", "Pronunciation", "Teach the voice how to say specific words", "ghost")
        for b in (b_import, b_paste, b_clear):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(b_spoken)
        row.addWidget(b_lex)
        card.body.addLayout(row)
        b_import.clicked.connect(self.import_txt)
        b_paste.clicked.connect(self.editor.paste)
        b_clear.clicked.connect(self.editor.clear)
        b_spoken.clicked.connect(self.show_spoken)
        b_lex.clicked.connect(self.open_lexicon)
        return card

    def _build_settings_panel(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(420)
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(14)

        voice = Card("Voice", "Model and speaker", "mic")
        top = QHBoxLayout()
        self.tts = QComboBox()
        self.model_pill = pill("")
        top.addWidget(self.tts, 1)
        top.addWidget(self.model_pill)
        voice.body.addLayout(top)
        self.model_hint = label("", "dim", True)
        voice.body.addWidget(self.model_hint)
        self.btn_get_models = QPushButton("Open Model Library")
        self.btn_get_models.setObjectName("ghost")
        self.btn_get_models.clicked.connect(self.open_models_requested.emit)
        voice.body.addWidget(self.btn_get_models)
        self.design_label = label("Describe the voice", "muted")
        self.design_edit = QPlainTextEdit()
        self.design_edit.setPlaceholderText("Example: A warm, deep male narrator in his 40s with a calm, slow documentary tone and clear pronunciation.")
        self.design_edit.setMaximumHeight(92)
        self.btn_save_designed = icon_button("plus", "Save this voice to my library", "Keep this voice and reuse it for long scripts with a cloning model", "ghost")
        self.btn_save_designed.setEnabled(False)
        voice.body.addWidget(self.design_label)
        voice.body.addWidget(self.design_edit)
        voice.body.addWidget(self.btn_save_designed)
        vrow = QHBoxLayout()
        self.voice = QComboBox()
        self.btn_add_voice = icon_button("plus", "Add voice", "Import a recording to clone", "ghost")
        self.btn_test = QPushButton("Test")
        self.btn_test.setObjectName("ghost")
        self.btn_test.setToolTip("Hear this voice speak a short sample")
        self.btn_test.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_anim = ButtonAnimator(self.btn_test, "play", "text")
        vrow.addWidget(self.voice, 1)
        vrow.addWidget(self.btn_add_voice)
        vrow.addWidget(self.btn_test)
        voice.body.addLayout(vrow)
        self.instruct_label = label("Style instruction (optional)", "muted")
        self.instruct_edit = QLineEdit()
        self.instruct_edit.setPlaceholderText("Example: Calm and slow, like a documentary narrator")
        voice.body.addWidget(self.instruct_label)
        voice.body.addWidget(self.instruct_edit)
        self.voice_drop = VoiceDrop()
        self.voice_drop.file_dropped.connect(self.add_voice)
        voice.body.addWidget(self.voice_drop)
        self.voice_status = label("", "dim", True)
        voice.body.addWidget(self.voice_status)
        voice.body.addWidget(label("Speed", "muted"))
        self.speed = LabeledSlider(0.6, 1.5, 0.05, 1.0, "{:.2f}x")
        voice.body.addWidget(self.speed)
        self.params_host = QWidget()
        self.params_form = QFormLayout(self.params_host)
        self.params_form.setContentsMargins(0, 0, 0, 0)
        voice.body.addWidget(self.params_host)
        lay.addWidget(voice)
        self.btn_add_voice.clicked.connect(lambda: self.add_voice(None))
        self.btn_test.clicked.connect(self.test_voice)
        self.btn_save_designed.clicked.connect(self.save_designed_voice)

        sub = Card("Subtitles", "Timed to your voiceover", "transcribe")
        self.sub_on = QCheckBox("Create subtitles")
        self.sub_on.setChecked(True)
        sub.body.addWidget(self.sub_on)
        self.asr = QComboBox()
        self.timing = QComboBox()
        self.timing.addItem("Script-aligned (recommended)", "aligned")
        self.timing.addItem("Recognized text", "asr")
        self.timing.addItem("Script timing, no recognition", "script")
        sub.body.addWidget(label("Recognition model", "muted"))
        sub.body.addWidget(self.asr)
        sub.body.addWidget(label("Timing", "muted"))
        sub.body.addWidget(self.timing)
        fmt = QHBoxLayout()
        self.want_srt = QCheckBox("SRT")
        self.want_vtt = QCheckBox("VTT")
        self.want_txt = QCheckBox("TXT")
        self.want_srt.setChecked(True)
        self.want_txt.setChecked(True)
        for c in (self.want_srt, self.want_vtt, self.want_txt):
            fmt.addWidget(c)
        fmt.addStretch(1)
        sub.body.addLayout(fmt)
        self.fine_btn = QPushButton("Fine tuning")
        self.fine_btn.setObjectName("ghost")
        self.fine_btn.setCheckable(True)
        sub.body.addWidget(self.fine_btn)
        self.fine = QWidget()
        ff = QFormLayout(self.fine)
        ff.setContentsMargins(0, 0, 0, 0)
        self.max_chars = QSpinBox()
        self.max_chars.setRange(20, 90)
        self.max_chars.setValue(42)
        self.max_lines = QSpinBox()
        self.max_lines.setRange(1, 3)
        self.max_lines.setValue(2)
        self.max_dur = QSpinBox()
        self.max_dur.setRange(2, 15)
        self.max_dur.setValue(6)
        self.max_dur.setSuffix(" s")
        ff.addRow("Characters per line", self.max_chars)
        ff.addRow("Lines per subtitle", self.max_lines)
        ff.addRow("Longest subtitle", self.max_dur)
        self.fine.setVisible(False)
        sub.body.addWidget(self.fine)
        self.fine_btn.toggled.connect(self.fine.setVisible)
        lay.addWidget(sub)

        out = Card("Output", "Format and text handling", "sparkle")
        self.out_format = QComboBox()
        self.out_format.addItem("WAV", "wav")
        self.out_format.addItem("WAV + MP3", "both")
        self.sample_rate = QComboBox()
        self.sample_rate.addItem("Sample rate: model default", 0)
        for sr in (22050, 24000, 44100, 48000):
            self.sample_rate.addItem(f"Sample rate: {sr} Hz", sr)
        out.body.addWidget(self.out_format)
        out.body.addWidget(self.sample_rate)
        self.normalize = QCheckBox("Read numbers, dates and abbreviations naturally")
        self.normalize.setChecked(True)
        self.reuse = QCheckBox("Reuse paragraph audio that has not changed")
        self.reuse.setChecked(True)
        out.body.addWidget(self.normalize)
        out.body.addWidget(self.reuse)
        crow = QHBoxLayout()
        crow.addWidget(label("Text chunk size", "muted"))
        self.chunk = QSpinBox()
        self.chunk.setRange(60, 1000)
        self.chunk.setValue(int(self.settings.get("max_chunk_chars")))
        self.chunk.setSuffix(" chars")
        crow.addStretch(1)
        crow.addWidget(self.chunk)
        out.body.addLayout(crow)
        lay.addWidget(out)
        lay.addStretch(1)
        scroll.setWidget(host)
        self.tts.currentIndexChanged.connect(self.on_tts_changed)
        self.sub_on.toggled.connect(self.on_sub_toggled)
        self.timing.currentIndexChanged.connect(self.on_sub_toggled)
        return scroll

    def _build_action_bar(self):
        bar = QFrame()
        bar.setObjectName("bar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(18)
        self.ring = RingProgress(76)
        lay.addWidget(self.ring)
        mid = QVBoxLayout()
        mid.setSpacing(6)
        self.status = label("Ready when you are", "h2")
        mid.addWidget(self.status)
        stages = QHBoxLayout()
        stages.setSpacing(6)
        self.stage_labels = []
        for t in ("1  Voice", "2  Subtitles", "3  Export"):
            lb = label(t, "stage")
            set_state(lb, "")
            stages.addWidget(lb)
            self.stage_labels.append(lb)
        stages.addStretch(1)
        mid.addLayout(stages)
        self.sub_status = label("Paste a script, pick a voice and press Generate.", "dim")
        mid.addWidget(self.sub_status)
        lay.addLayout(mid, 1)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("danger")
        self.btn_cancel.setEnabled(False)
        self.btn_generate = QPushButton("  Generate")
        self.btn_generate.setObjectName("primary")
        icons.bind_button(self.btn_generate, "sparkle", "onaccent", 20)
        self.btn_generate.setCursor(Qt.CursorShape.PointingHandCursor)
        glow(self.btn_generate)
        lay.addWidget(self.btn_cancel)
        lay.addWidget(self.btn_generate)
        self.btn_generate.clicked.connect(self.start_generate)
        self.btn_cancel.clicked.connect(self.cancel_generate)
        return bar

    def _build_results(self):
        wrap = QWidget()
        wrap.setMaximumHeight(236)
        outer = QVBoxLayout(wrap)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(14)
        voice = Card("Voiceover", "Your generated audio", "studio")
        self.wave = Waveform()
        voice.body.addWidget(self.wave)
        transport = QHBoxLayout()
        transport.setSpacing(8)
        self.btn_play = QPushButton("Play")
        self.btn_play.setObjectName("ghost")
        self.play_anim = ButtonAnimator(self.btn_play, "play", "text")
        self.time_label = label("0:00 / 0:00", "muted")
        self.btn_export = icon_button("upload", "Export", object_name="accent", color="onaccent")
        self.btn_folder = icon_button("folder", "", "Open the project folder", "ghost")
        transport.addWidget(self.btn_play)
        transport.addWidget(self.time_label)
        transport.addStretch(1)
        transport.addWidget(self.btn_folder)
        transport.addWidget(self.btn_export)
        voice.body.addLayout(transport)
        self.out_info = label("No voiceover yet.", "dim", True)
        self.out_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        voice.body.addWidget(self.out_info)
        subs = Card("Subtitles", "Click a line to jump to it", "transcribe")
        self.cue_list = QListWidget()
        self.cue_list.setMinimumHeight(56)
        subs.body.addWidget(self.cue_list, 1)
        srow = QHBoxLayout()
        self.btn_subs = icon_button("text", "Edit subtitles", object_name="ghost")
        srow.addWidget(self.btn_subs)
        srow.addStretch(1)
        subs.body.addLayout(srow)
        row.addWidget(voice, 5)
        row.addWidget(subs, 4)
        outer.addLayout(row)
        drow = QHBoxLayout()
        drow.addStretch(1)
        self.btn_details = QPushButton("Details: paragraphs and log")
        self.btn_details.setObjectName("linkBtn")
        self.btn_details.setCursor(Qt.CursorShape.PointingHandCursor)
        drow.addWidget(self.btn_details)
        outer.addLayout(drow)
        self.log_view = QPlainTextEdit()
        self.log_view.setMaximumBlockCount(5000)
        self.log_view.hide()
        self.cue_list.itemClicked.connect(self.on_cue_clicked)
        self.btn_play.clicked.connect(self.play_voiceover)
        self.btn_folder.clicked.connect(self.open_folder)
        self.btn_subs.clicked.connect(self.edit_subtitles)
        self.btn_export.clicked.connect(self.export_dialog)
        self.btn_details.clicked.connect(self.open_details)
        self.wave.seek_requested.connect(self.seek_voiceover)
        self.player.position_changed.connect(self.on_position)
        self.player.state_changed.connect(self.on_player_state)
        self._set_output_buttons(False)
        return wrap

    def _set_output_buttons(self, enabled):
        for b in (self.btn_play, self.btn_folder, self.btn_subs, self.btn_export):
            b.setEnabled(enabled)

    def lang(self):
        return self.language.value()

    def import_txt(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import script", "", "Text (*.txt)")
        if not path:
            return
        for enc in ("utf-8-sig", "utf-16", "cp1252"):
            try:
                self.editor.setPlainText(Path(path).read_text(encoding=enc))
                break
            except Exception:
                continue

    def update_counts(self):
        text = self.editor.toPlainText()
        words = count_words(text)
        est = estimate_seconds(text, self.lang())
        paras = len(split_paragraphs(text))
        self.counts.setText(f"{len(text):,} characters   |   {words:,} words   |   {paras} paragraphs   |   about {format_duration(est)} of audio")

    def lexicon_path(self):
        return self.settings.root / "lexicon.json"

    def open_lexicon(self):
        LexiconDialog(str(self.lexicon_path()), self).exec()

    def show_spoken(self):
        lex = load_lexicon(self.lexicon_path())
        paras = split_paragraphs(self.editor.toPlainText())
        spoken = "\n\n".join(normalize(p, self.lang(), lex, self.normalize.isChecked()).spoken_text for p in paras)
        dlg = QDialog(self)
        dlg.setWindowTitle("Spoken text preview")
        dlg.resize(720, 520)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.addWidget(label("How the voice will read your script", "h2"))
        lay.addWidget(label("Numbers, years, currencies and abbreviations are written out. Your subtitles keep the original text.", "dim", True))
        view = QPlainTextEdit(spoken or "Nothing to preview yet.")
        view.setReadOnly(True)
        lay.addWidget(view, 1)
        dlg.exec()

    def refresh_models(self):
        self.on_language_changed()

    def _label(self, m):
        return m.name if compute_status(self.settings, m) == READY else f"{m.name}  (not ready)"

    def on_language_changed(self, *args):
        lang = self.lang()
        self.settings.set("last_language", lang)
        prev_tts = self.tts.currentData()
        prev_asr = self.asr.currentData()
        self.tts.blockSignals(True)
        self.tts.clear()
        for m in models_for(self.catalog, "tts", lang):
            self.tts.addItem(self._label(m), m.id)
        i = self.tts.findData(prev_tts)
        self.tts.setCurrentIndex(i if i >= 0 else self._first_ready(self.tts))
        self.tts.blockSignals(False)
        self.asr.clear()
        for m in models_for(self.catalog, "asr", lang):
            self.asr.addItem(self._label(m), m.id)
        i = self.asr.findData(prev_asr)
        self.asr.setCurrentIndex(i if i >= 0 else self._first_ready(self.asr))
        self.on_tts_changed()
        self.on_sub_toggled()
        self.update_counts()

    def _first_ready(self, combo):
        for i in range(combo.count()):
            if "not ready" not in combo.itemText(i):
                return i
        return 0

    def refresh_voices(self):
        self.on_tts_changed()

    def current_tts(self):
        mid = self.tts.currentData()
        return self.catalog.get(mid) if mid else None

    def on_tts_changed(self):
        m = self.current_tts()
        prev = self.voice.currentData()
        prev_id = prev.get("id") if isinstance(prev, dict) else None
        self.voice.clear()
        while self.params_form.rowCount():
            self.params_form.removeRow(0)
        self.param_widgets = {}
        if m is None:
            self.voice.setEnabled(False)
            self.model_pill.setText("No model")
            set_state(self.model_pill, "error")
            return
        ready = compute_status(self.settings, m) == READY
        self.model_pill.setText("Ready" if ready else "Not ready")
        set_state(self.model_pill, "ready" if ready else "paused")
        self.btn_get_models.setVisible(not ready)
        self.model_hint.setText(m.description)
        entries = list_voices(self.settings, self.store, m)
        for name, v in entries:
            self.voice.addItem(name, v)
        if prev_id:
            for i in range(self.voice.count()):
                d = self.voice.itemData(i)
                if isinstance(d, dict) and d.get("id") == prev_id:
                    self.voice.setCurrentIndex(i)
        mode = m.voice_mode
        cloning = m.supports_cloning and not m.builtin_voices and mode != "design"
        design = mode == "design"
        speakers = mode == "speakers"
        if not entries:
            if m.builtin_voices:
                self.voice.addItem("Download the model to see its voices", None)
            elif m.supports_cloning:
                self.voice.addItem("Add a voice to get started", None)
            else:
                self.voice.addItem("Fixed voice (this model has one voice)", None)
        self.voice.setEnabled(bool(entries) and not design)
        self.voice.setVisible(not design)
        self.voice_drop.setVisible(cloning)
        self.btn_add_voice.setVisible(cloning)
        self.design_label.setVisible(design)
        self.design_edit.setVisible(design)
        self.btn_save_designed.setVisible(design)
        self.instruct_label.setVisible(speakers and m.supports_instruct)
        self.instruct_edit.setVisible(speakers and m.supports_instruct)
        self.btn_test.setEnabled(ready)
        self.voice_status.setText("")
        for p in m.params:
            sl = LabeledSlider(p["min"], p["max"], p["step"], p["default"], "{:.2f}")
            self.param_widgets[p["name"]] = sl
            self.params_form.addRow(p["label"], sl)
        self.params_host.setVisible(bool(m.params))

    def current_voice(self):
        m = self.current_tts()
        if m is None:
            return None
        if m.voice_mode == "design":
            return {"id": "design", "name": "Designed voice", "design": True, "instruct": self.design_edit.toPlainText().strip(), "ref_text": ""}
        voice = self.voice.currentData() if self.voice.isEnabled() else None
        if m.voice_mode == "speakers" and isinstance(voice, dict):
            voice = dict(voice)
            voice["instruct"] = self.instruct_edit.text().strip() if m.supports_instruct else ""
        return voice

    def save_designed_voice(self):
        if not self._test_path or not Path(self._test_path).exists() or not self._test_text:
            toast(self.window(), "Press Test first, then save the voice you like", "warn")
            return
        clone_models = [x.id for x in self.catalog.values() if x.kind == "tts" and x.supports_cloning and not x.builtin_voices and x.voice_mode != "design"]
        dlg = VoiceDialog(self.catalog, name="Designed voice", models=clone_models, ref_text=self._test_text, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name, models, ref_text = dlg.values()
        if not name:
            return
        try:
            snapshot = Path(tempfile.gettempdir()) / "shadowlab_designed_voice.wav"
            import shutil

            shutil.copy2(self._test_path, snapshot)
            self.store.import_audio(str(snapshot), name, models, ref_text)
        except Exception as e:
            QMessageBox.critical(self, "Could not save the voice", str(e))
            return
        toast(self.window(), f"Voice '{name}' saved. Pick a cloning model to use it.", "good")
        if hasattr(self.window(), "voices"):
            self.window().voices.reload()

    def on_sub_toggled(self, *args):
        on = self.sub_on.isChecked()
        script_only = self.timing.currentData() == "script"
        for w in (self.timing, self.want_srt, self.want_vtt, self.want_txt, self.fine_btn):
            w.setEnabled(on)
        self.asr.setEnabled(on and not script_only)

    def add_voice(self, path=None):
        m = self.current_tts()
        if m is None or not m.supports_cloning or m.builtin_voices or m.voice_mode == "design":
            toast(self.window(), "The selected model does not use reference voices", "warn")
            return
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Choose a recording of the voice", "", "Audio (*.wav *.mp3 *.m4a *.flac *.ogg)")
        if not path:
            return
        dlg = VoiceDialog(self.catalog, name=Path(path).stem, models=[m.id], parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name, models, ref_text = dlg.values()
        if not name:
            return
        try:
            v = self.store.import_audio(path, name, models, ref_text)
        except Exception as e:
            QMessageBox.critical(self, "Could not add the voice", str(e))
            return
        self.on_tts_changed()
        for i in range(self.voice.count()):
            d = self.voice.itemData(i)
            if isinstance(d, dict) and d.get("id") == v["id"]:
                self.voice.setCurrentIndex(i)
        toast(self.window(), f"Voice '{name}' added", "good")
        self.window().voices.reload() if hasattr(self.window(), "voices") else None

    def test_voice(self):
        m = self.current_tts()
        if m is None:
            return
        if self.player.is_playing() and self.player.source == self._test_path:
            self.player.stop()
            return
        if self.sample_thread and self.sample_thread.isRunning():
            return
        voice = self.current_voice()
        if m.needs_reference and not voice:
            toast(self.window(), "Add a reference voice first", "warn")
            return
        if m.voice_mode == "design" and not (voice or {}).get("instruct"):
            toast(self.window(), "Describe the voice you want first", "warn")
            return
        text = SAMPLE_TEXT.get(self.lang(), SAMPLE_TEXT["en"])
        paras = split_paragraphs(self.editor.toPlainText())
        if paras:
            text = normalize(paras[0], self.lang(), load_lexicon(self.lexicon_path()), self.normalize.isChecked()).spoken_text[:180]
        out = Path(tempfile.gettempdir()) / "shadowlab_voice_test.wav"
        self._test_path = str(out)
        self._test_text = text
        params = {k: w.value() for k, w in self.param_widgets.items()}
        self.btn_test.setEnabled(False)
        self.btn_test.setText("Generating")
        self.test_anim.set_mode("spin")
        self.voice_status.setText("Generating a short sample...")
        self.sample_thread = SampleThread(self.settings, m, voice, text, self.lang(), params, out, self)
        self.sample_thread.done.connect(self._test_done)
        self.sample_thread.failed.connect(self._test_failed)
        self.sample_thread.start()

    def _test_done(self, path):
        self.btn_test.setEnabled(True)
        m = self.current_tts()
        self.btn_save_designed.setEnabled(bool(m and m.voice_mode == "design"))
        if self.player.play(path):
            self.voice_status.setText("Playing the sample")
            self.btn_test.setText("Playing")
            self.test_anim.set_mode("eq")
        else:
            self._test_reset()

    def _test_failed(self, msg):
        self._test_reset()
        self.voice_status.setText("Test failed: " + msg[:240])

    def _test_reset(self):
        self.btn_test.setEnabled(True)
        self.btn_test.setText("Test")
        self.test_anim.set_mode("idle")

    def on_player_state(self, playing):
        wav = str(self.result["wav"]) if self.result else None
        if wav and self.player.source == wav:
            self.btn_play.setText("Pause" if playing else "Play")
            self.play_anim.set_mode("eq" if playing else "idle")
        else:
            self.btn_play.setText("Play")
            self.play_anim.set_mode("idle")
        if self._test_path and self.player.source == self._test_path:
            if playing:
                self.btn_test.setText("Playing")
                self.test_anim.set_mode("eq")
            else:
                self._test_reset()
                self.voice_status.setText("")
        elif not self.sample_thread or not self.sample_thread.isRunning():
            self._test_reset()

    def open_compare(self):
        dlg = CompareDialog(self.settings, self.catalog, self.store, self.lang(), self.editor.toPlainText() or SAMPLE_TEXT[self.lang()], self)
        for side in (dlg.a, dlg.b):
            side.use_requested.connect(self.apply_choice)
        dlg.show()
        self.compare_dialog = dlg

    def apply_choice(self, model_id, voice):
        i = self.tts.findData(model_id)
        if i >= 0:
            self.tts.setCurrentIndex(i)
        if isinstance(voice, dict):
            for k in range(self.voice.count()):
                d = self.voice.itemData(k)
                if isinstance(d, dict) and d.get("id") == voice.get("id"):
                    self.voice.setCurrentIndex(k)
        toast(self.window(), "Voice selection applied", "good")

    def apply_preset(self, name):
        p = PRESETS[name]
        self.settings.set("device", p["device"])
        self.settings.save()
        model_id, asr_id, timing = p[self.lang()]
        i = self.tts.findData(model_id)
        if i >= 0:
            self.tts.setCurrentIndex(i)
        if asr_id:
            k = self.asr.findData(asr_id)
            if k >= 0:
                self.asr.setCurrentIndex(k)
        k = self.timing.findData(timing)
        if k >= 0:
            self.timing.setCurrentIndex(k)
        missing = []
        for mid in (model_id, asr_id):
            if mid and compute_status(self.settings, self.catalog[mid]) != READY:
                missing.append(self.catalog[mid].name)
        if missing:
            toast(self.window(), f"{name} applied. Download first: {', '.join(missing)}", "warn")
        else:
            toast(self.window(), f"{name} preset applied", "good")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            for u in e.mimeData().urls():
                if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in AUDIO_EXTS:
                    e.acceptProposedAction()
                    return

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in AUDIO_EXTS:
                self.add_voice(u.toLocalFile())
                break

    def build_job(self):
        m = self.current_tts()
        if m is None:
            raise ValueError("No voice model is available for this language.")
        voice = self.current_voice()
        asr_id = self.asr.currentData() if self.sub_on.isChecked() else ""
        return JobConfig(
            project_name=self.project.text().strip() or "My Voiceover",
            script=self.editor.toPlainText(),
            language=self.lang(),
            tts_model_id=m.id,
            voice=voice,
            speed=float(self.speed.value()),
            tts_params={k: float(w.value()) for k, w in self.param_widgets.items()},
            output_format=self.out_format.currentData(),
            sample_rate=int(self.sample_rate.currentData()),
            mp3_bitrate=self.settings.get("mp3_bitrate"),
            subtitles=self.sub_on.isChecked(),
            asr_model_id=asr_id or "",
            write_srt=self.want_srt.isChecked(),
            write_vtt=self.want_vtt.isChecked(),
            write_txt=self.want_txt.isChecked(),
            timing=self.timing.currentData(),
            normalize_text=self.normalize.isChecked(),
            lexicon=load_lexicon(self.lexicon_path()),
            max_chars=self.max_chars.value(),
            max_lines=self.max_lines.value(),
            max_duration=float(self.max_dur.value()),
            chunk_chars=self.chunk.value(),
            paragraph_pause_ms=int(self.settings.get("paragraph_pause_ms")),
            chunk_gap_ms=int(self.settings.get("chunk_gap_ms")),
            reuse_existing=self.reuse.isChecked(),
            device=self.settings.get("device"),
            precision=self.settings.get("precision"),
            cpu_fallback=bool(self.settings.get("cpu_fallback")),
        )

    def set_running(self, running):
        self.btn_generate.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        for w in (self.editor, self.language, self.tts, self.voice, self.project, self.design_edit, self.instruct_edit):
            w.setEnabled(not running)
        self.ring.set_active(running)
        if not running:
            m = self.current_tts()
            self.voice.setEnabled(bool(m and (m.supports_cloning or m.builtin_voices or m.voice_mode == "speakers")))

    def set_stage(self, index):
        for i, lb in enumerate(self.stage_labels):
            set_state(lb, "done" if i < index else ("active" if i == index else ""))

    def append_log(self, text):
        self.log_view.appendPlainText(text)
        get_logger().info("[generate] %s", text)

    def start_generate(self):
        if self.thread and self.thread.isRunning():
            return
        try:
            job = self.build_job()
        except ValueError as e:
            QMessageBox.warning(self, "Cannot start", str(e))
            return
        self._launch(job)

    def _launch(self, job):
        self.last_job = job
        self.ring.reset()
        self.status.setText("Starting...")
        self.sub_status.setText("Preparing your voice model")
        self.log_view.clear()
        self.set_stage(0)
        self.thread = GenerateThread(self.settings, self.catalog, job, self)
        self.thread.progress.connect(self.on_progress)
        self.thread.log.connect(self.append_log)
        self.thread.succeeded.connect(self.on_success)
        self.thread.failed.connect(self.on_failed)
        self.thread.cancelled.connect(self.on_cancelled)
        self.set_running(True)
        self.thread.start()

    def cancel_generate(self):
        if self.thread and self.thread.isRunning():
            self.status.setText("Cancelling...")
            self.thread.cancel()

    def on_progress(self, pct, msg):
        self.ring.set_value(pct)
        low = msg.lower()
        if low.startswith(("paragraph", "reusing")):
            self.set_stage(0)
            self.status.setText("Creating your voice")
        elif "subtitles saved" in low or low == "done":
            self.set_stage(2)
            self.status.setText("Finishing up")
        elif any(k in low for k in ("transcrib", "preparing audio", "loading")):
            self.set_stage(1)
            self.status.setText("Timing your subtitles")
        self.sub_status.setText(msg)

    def on_success(self, result):
        self.set_running(False)
        self.result = result
        self.ring.finish()
        self.status.setText("Your voiceover is ready")
        self.sub_status.setText(f"Total length {format_duration(result['duration'])}")
        self.set_stage(3)
        files = [Path(result[k]).name for k in ("wav", "mp3", "srt", "vtt", "txt") if result.get(k)]
        self.out_info.setText(f"{', '.join(files)}\nSaved in {result['project_dir']}")
        self._set_output_buttons(True)
        self.btn_subs.setEnabled(bool(result.get("srt")))
        self.wave.load(result["wav"])
        self.on_position(0)
        self.fill_cues(result)
        toast(self.window(), "Your voiceover is ready", "good")
        self.generation_succeeded.emit(result)

    def fill_cues(self, result):
        self.cue_list.clear()
        path = result.get("srt") or result.get("vtt")
        if not result.get("srt"):
            item = QListWidgetItem("Subtitles were not created for this run.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.cue_list.addItem(item)
            return
        for cue in parse_srt(Path(result["srt"]).read_text(encoding="utf-8")):
            item = QListWidgetItem(f"{format_time(cue.start)[3:8]}   {cue.text.replace(chr(10), ' ')}")
            item.setData(Qt.ItemDataRole.UserRole, cue.start)
            self.cue_list.addItem(item)

    def on_cue_clicked(self, item):
        start = item.data(Qt.ItemDataRole.UserRole)
        if start is not None:
            self.seek_voiceover(float(start) * 1000.0)

    def on_failed(self, msg):
        self.set_running(False)
        self.status.setText("Something went wrong")
        self.sub_status.setText(msg[:160])
        self.append_log("ERROR: " + msg)
        QMessageBox.critical(self, "Generation failed", msg)
        self.generation_failed.emit(msg)

    def on_cancelled(self):
        self.set_running(False)
        self.status.setText("Cancelled")
        self.sub_status.setText("Finished paragraphs were kept and will be reused next time.")
        self.append_log("Cancelled by user. Finished paragraphs were kept and will be reused next time.")

    def project_dir(self):
        return Path(self.result["project_dir"]) if self.result else None

    def play_paragraph(self, rec):
        self.player.play(self.project_dir() / "paragraph_audio" / rec["file"])

    def regenerate(self, index):
        if self.thread and self.thread.isRunning() or not self.last_job:
            return
        job = replace(self.last_job, only_paragraphs=[index], subtitles=False, reuse_existing=True)
        self._launch(job)

    def open_details(self):
        dlg = DetailsDialog(self.result["paragraphs"] if self.result else [], self.log_view.toPlainText(), self)
        dlg.play_requested.connect(self.play_paragraph)
        dlg.regenerate_requested.connect(lambda i: (dlg.close(), self.regenerate(i)))
        dlg.exec()

    def play_voiceover(self):
        if not self.result:
            return
        if self.player.source == str(self.result["wav"]):
            self.player.toggle()
        else:
            self.player.play(self.result["wav"])

    def seek_voiceover(self, ms):
        if not self.result:
            return
        if self.player.source != str(self.result["wav"]):
            self.player.play(self.result["wav"], int(ms))
        else:
            self.player.seek(ms)
            if not self.player.is_playing():
                self.player.toggle()

    def on_position(self, ms):
        self.wave.set_position_ms(ms)
        total = self.result["duration"] if self.result else 0
        self.time_label.setText(f"{format_duration(ms / 1000.0)} / {format_duration(total)}")

    def open_folder(self):
        if self.result:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.result["project_dir"]))

    def edit_subtitles(self):
        if self.result and self.result.get("srt"):
            SubtitleEditor(self.result["srt"], self.result["wav"], self).exec()
            self.fill_cues(self.result)

    def export_dialog(self):
        if not self.result:
            return
        name = self.last_job.project_name if self.last_job else "project"
        dlg = ExportDialog(self.settings, self.result, name, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.dest:
            toast(self.window(), f"Exported {len(dlg.exported)} files to {dlg.dest}", "good")
            if dlg.open_after.isChecked():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(dlg.dest)))

    def load_project(self, folder):
        folder = Path(folder)
        script = folder / "script.txt"
        if script.exists():
            self.editor.setPlainText(script.read_text(encoding="utf-8"))
        self.project.setText(folder.name)

    def busy(self):
        return bool((self.thread and self.thread.isRunning()) or (self.sample_thread and self.sample_thread.isRunning()))

    def shutdown(self):
        for t in (self.thread, self.sample_thread):
            if t and t.isRunning():
                t.cancel()
                t.wait(8000)
