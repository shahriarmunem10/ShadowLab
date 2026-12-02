import subprocess

from PySide6.QtCore import QRectF, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QLinearGradient, QPainter
from PySide6.QtWidgets import QFrame, QMessageBox
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app import branding, theme
from app.widgets.common import Card, icon_button, label, toast
from app.widgets.lexicon_dialog import LexiconDialog
from model_manager.env_manager import uv_base, uv_env
from system.migrate import migrate_legacy
from system.settings import legacy_root
from system.sysinfo import disk_free, ffmpeg_path, fmt_bytes, gpu_info, python_info, ram_info


class PathRow(QWidget):
    def __init__(self, value):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.edit = QLineEdit(value)
        btn = QPushButton("Browse")
        btn.setObjectName("ghost")
        btn.clicked.connect(self.browse)
        lay.addWidget(self.edit, 1)
        lay.addWidget(btn)

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, "Select folder", self.edit.text())
        if d:
            self.edit.setText(d)

    def text(self):
        return self.edit.text().strip()


class Preview(QWidget):
    def __init__(self, tokens):
        super().__init__()
        self.t = tokens
        self.setFixedSize(150, 76)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self.t
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(t["BG"]))
        p.drawRoundedRect(QRectF(0, 0, 150, 76), 9, 9)
        p.setBrush(QColor(t["SURFACE"]))
        p.drawRoundedRect(QRectF(8, 8, 52, 60), 7, 7)
        p.setBrush(QColor(t["SURFACE2"]))
        p.drawRoundedRect(QRectF(66, 8, 76, 34), 7, 7)
        grad = QLinearGradient(66, 0, 142, 0)
        grad.setColorAt(0.0, QColor(t["GA"]))
        grad.setColorAt(1.0, QColor(t["GB"]))
        p.setBrush(grad)
        p.drawRoundedRect(QRectF(66, 50, 50, 14), 7, 7)
        p.setBrush(QColor(t["ACCENT"]))
        p.drawRoundedRect(QRectF(14, 16, 28, 6), 3, 3)
        p.setBrush(QColor(t["MUTED"]))
        p.drawRoundedRect(QRectF(14, 28, 36, 5), 2.5, 2.5)
        p.drawRoundedRect(QRectF(14, 38, 30, 5), 2.5, 2.5)


class ThemeSwatch(QFrame):
    clicked = Signal(str)

    def __init__(self, name, tokens):
        super().__init__()
        self.name = name
        self.setObjectName("swatch")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 8)
        lay.setSpacing(6)
        lay.addWidget(Preview(tokens))
        lb = label(tokens["label"], "muted")
        lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lb)

    def set_selected(self, on):
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e):
        self.clicked.emit(self.name)


class SettingsPage(QWidget):
    star_requested = Signal()
    theme_requested = Signal(str)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        outer.addWidget(label("Settings", "title"))
        outer.addWidget(label("Storage, performance and defaults.", "subtitle"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(14)

        ca = Card("Appearance", "Pick a theme, it applies instantly", "palette")
        swrow = QHBoxLayout()
        swrow.setSpacing(12)
        self.swatches = {}
        for name, tokens in theme.THEMES.items():
            sw = ThemeSwatch(name, tokens)
            sw.clicked.connect(self.theme_requested.emit)
            self.swatches[name] = sw
            swrow.addWidget(sw)
        swrow.addStretch(1)
        ca.body.addLayout(swrow)
        self.refresh_swatches()
        lay.addWidget(ca)

        c1 = Card("Storage", "Where ShadowLab keeps its files", "folder")
        self.root = PathRow(str(settings.root))
        self.models = PathRow(str(settings.models_dir))
        self.outputs = PathRow(str(settings.outputs_dir))
        self.exports = PathRow(str(settings.exports_dir))
        f1 = QFormLayout()
        f1.setSpacing(10)
        f1.addRow("Data folder", self.root)
        f1.addRow("Model folder", self.models)
        f1.addRow("Output folder", self.outputs)
        f1.addRow("Default export folder", self.exports)
        c1.body.addLayout(f1)
        c1.body.addWidget(label("Changing the model folder does not move existing downloads. Move them yourself first, then change the path.", "dim", True))
        lay.addWidget(c1)
        if legacy_root() is not None:
            cl = Card("Data folder name", "Your data is still in the old LocalVoiceStudio folder", "folder")
            cl.body.addWidget(label("ShadowLab now uses a folder called ShadowLab. You can rename your existing folder in one step, your downloaded models are kept. If a model environment does not start afterwards, nothing is changed.", "dim", True))
            self.btn_migrate = icon_button("folder", "Rename to ShadowLab", object_name="ghost")
            self.btn_migrate.clicked.connect(self.migrate)
            cl.body.addWidget(self.btn_migrate, 0, Qt.AlignmentFlag.AlignLeft)
            lay.addWidget(cl)

        cn = Card("Notifications", "When a voiceover is ready", "bell")
        self.notify = QCheckBox("Show a desktop notification when a voiceover or model is ready")
        self.notify.setChecked(bool(settings.get("notify")))
        self.notify_sound = QCheckBox("Play a short sound with the notification")
        self.notify_sound.setChecked(bool(settings.get("notify_sound")))
        cn.body.addWidget(self.notify)
        cn.body.addWidget(self.notify_sound)
        lay.addWidget(cn)

        c2 = Card("Performance", "CPU, GPU and precision", "cpu")
        self.device = QComboBox()
        self.device.addItem("Auto (use the GPU when it is available)", "auto")
        self.device.addItem("CPU only (GPU is switched off)", "cpu")
        self.device.setCurrentIndex(max(self.device.findData(settings.get("device")), 0))
        self.precision = QComboBox()
        self.precision.addItems(["bf16", "fp16", "fp32"])
        self.precision.setCurrentText(settings.get("precision"))
        self.fallback = QCheckBox("Switch to CPU automatically when GPU memory runs out")
        self.fallback.setChecked(bool(settings.get("cpu_fallback")))
        self.indexes = QLineEdit(", ".join(settings.get("torch_indexes")))
        f2 = QFormLayout()
        f2.setSpacing(10)
        f2.addRow("Device", self.device)
        f2.addRow("Precision", self.precision)
        f2.addRow("CUDA builds to try", self.indexes)
        c2.body.addLayout(f2)
        c2.body.addWidget(self.fallback)
        lay.addWidget(c2)

        c3 = Card("Output defaults", "Audio and text", "sparkle")
        self.bitrate = QComboBox()
        self.bitrate.addItems(["128k", "192k", "256k", "320k"])
        self.bitrate.setCurrentText(settings.get("mp3_bitrate"))
        self.pause = QSpinBox()
        self.pause.setRange(0, 5000)
        self.pause.setSuffix(" ms")
        self.pause.setValue(int(settings.get("paragraph_pause_ms")))
        self.chunk_gap = QSpinBox()
        self.chunk_gap.setRange(0, 2000)
        self.chunk_gap.setSuffix(" ms")
        self.chunk_gap.setValue(int(settings.get("chunk_gap_ms")))
        self.chunk = QSpinBox()
        self.chunk.setRange(60, 1000)
        self.chunk.setSuffix(" characters")
        self.chunk.setValue(int(settings.get("max_chunk_chars")))
        f3 = QFormLayout()
        f3.setSpacing(10)
        f3.addRow("MP3 bitrate", self.bitrate)
        f3.addRow("Pause between paragraphs", self.pause)
        f3.addRow("Pause between sentences", self.chunk_gap)
        f3.addRow("Maximum text chunk", self.chunk)
        c3.body.addLayout(f3)
        self.btn_lex = icon_button("mic", "Pronunciation dictionary", object_name="ghost")
        self.btn_lex.clicked.connect(lambda: LexiconDialog(str(self.settings.root / "lexicon.json"), self).exec())
        c3.body.addWidget(self.btn_lex, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(c3)

        c4 = Card("Hugging Face", "Optional access token", "download")
        self.token = QLineEdit(settings.get("hf_token"))
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setPlaceholderText("Only needed if a download says access is denied")
        c4.body.addWidget(self.token)
        lay.addWidget(c4)

        c5 = Card("About", f"{branding.APP_NAME} v{branding.VERSION}", "sparkle")
        c5.body.addWidget(label(f"{branding.TAGLINE}\nDeveloped by Shahriar Munem\n{branding.REPO_URL}", "muted"))
        arow = QHBoxLayout()
        self.btn_star = icon_button("star", "Star on GitHub", object_name="accent", color="onaccent")
        self.btn_repo = icon_button("github", "Open GitHub page", object_name="ghost")
        arow.addWidget(self.btn_star)
        arow.addWidget(self.btn_repo)
        arow.addStretch(1)
        c5.body.addLayout(arow)
        self.star_enabled = QCheckBox("Show an occasional, dismissible reminder to star the project")
        self.star_enabled.setChecked(bool(settings.get("star_prompt_enabled")) and not bool(settings.get("star_done")))
        c5.body.addWidget(self.star_enabled)
        lay.addWidget(c5)

        row = QHBoxLayout()
        self.btn_save = QPushButton("Save settings")
        self.btn_save.setObjectName("primary")
        self.btn_check = icon_button("cpu", "Check system", object_name="ghost")
        row.addWidget(self.btn_save)
        row.addWidget(self.btn_check)
        row.addStretch(1)
        lay.addLayout(row)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setMinimumHeight(170)
        lay.addWidget(self.report)
        lay.addStretch(1)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        self.btn_star.clicked.connect(self.open_star)
        self.btn_repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(branding.REPO_URL)))
        self.btn_save.clicked.connect(self.save)
        self.btn_check.clicked.connect(self.check_system)
        for combo in self.findChildren(QComboBox):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(18)

    def refresh_swatches(self):
        for name, sw in self.swatches.items():
            sw.set_selected(name == theme.theme_name())

    def migrate(self):
        ok = QMessageBox.question(self, "Rename data folder", "Rename the old LocalVoiceStudio folder to ShadowLab now? Close any running work first.") == QMessageBox.StandardButton.Yes
        if not ok:
            return
        done, msg = migrate_legacy(self.settings)
        if done:
            toast(self.window(), msg + ". Please restart ShadowLab.", "good")
            self.btn_migrate.setEnabled(False)
        else:
            QMessageBox.warning(self, "Rename data folder", msg)

    def open_star(self):
        QDesktopServices.openUrl(QUrl(branding.REPO_URL))
        self.star_requested.emit()

    def save(self):
        s = self.settings
        s.set("star_prompt_enabled", self.star_enabled.isChecked())
        s.set("data_root", self.root.text())
        s.set("models_dir", self.models.text())
        s.set("outputs_dir", self.outputs.text())
        s.set("exports_dir", self.exports.text())
        s.set("notify", self.notify.isChecked())
        s.set("notify_sound", self.notify_sound.isChecked())
        s.set("device", self.device.currentData())
        s.set("precision", self.precision.currentText())
        s.set("cpu_fallback", self.fallback.isChecked())
        s.set("torch_indexes", [x.strip() for x in self.indexes.text().split(",") if x.strip()])
        s.set("mp3_bitrate", self.bitrate.currentText())
        s.set("paragraph_pause_ms", self.pause.value())
        s.set("chunk_gap_ms", self.chunk_gap.value())
        s.set("max_chunk_chars", self.chunk.value())
        s.set("hf_token", self.token.text().strip())
        s.save()
        s.ensure_dirs()
        toast(self.window(), "Settings saved. Restart if you changed folder locations.", "good")

    def check_system(self):
        lines = [f"App Python: {python_info()}"]
        try:
            r = subprocess.run(uv_base() + ["--version"], capture_output=True, text=True, env=uv_env(self.settings))
            lines.append("uv: " + (r.stdout.strip() or r.stderr.strip()))
        except Exception as e:
            lines.append(f"uv: not available ({e})")
        lines.append(f"FFmpeg: {ffmpeg_path() or 'NOT FOUND'}")
        ram = ram_info()
        lines.append(f"RAM: {fmt_bytes(ram['available'])} free of {fmt_bytes(ram['total'])}")
        gpu = gpu_info()
        if gpu:
            lines.append(f"GPU: {gpu['name']}, VRAM {fmt_bytes(gpu['free'])} free of {fmt_bytes(gpu['total'])}")
        else:
            lines.append("GPU: no NVIDIA GPU information available (it may be switched off). Models will run on the CPU.")
        for lb, path in (("Model folder", self.settings.models_dir), ("Output folder", self.settings.outputs_dir), ("Data folder", self.settings.root)):
            try:
                lines.append(f"{lb}: {path}  ({fmt_bytes(disk_free(path))} free)")
            except Exception as e:
                lines.append(f"{lb}: {path}  (unavailable: {e})")
        self.report.setPlainText("\n".join(lines))
