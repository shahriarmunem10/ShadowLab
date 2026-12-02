import json
import time
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from app import branding, icons
from app.widgets.common import Card, glow, icon_bubble, icon_button, label
from model_manager.status import READY, compute_status
from system.sysinfo import fmt_bytes, gpu_info, ram_info
from voice_library.store import VoiceStore


class Tile(QFrame):
    clicked = Signal()

    def __init__(self, icon_name, title, text):
        super().__init__()
        self.setObjectName("tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(118)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(6)
        lay.addWidget(icon_bubble(icon_name, 24, 42))
        lay.addWidget(label(title, "h2"))
        lay.addWidget(label(text, "dim", True))
        lay.addStretch(1)

    def mousePressEvent(self, e):
        self.clicked.emit()


class Stat(QFrame):
    def __init__(self, icon_name, caption):
        super().__init__()
        self.setObjectName("cardRaised")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)
        ic = QLabel()
        icons.bind_label(ic, icon_name, "accent2", 22)
        lay.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.value = label("-", "h2")
        col.addWidget(self.value)
        col.addWidget(label(caption, "dim"))
        lay.addLayout(col, 1)

    def set_value(self, text):
        self.value.setText(text)


class HomePage(QWidget):
    navigate = Signal(int)
    quick_requested = Signal()
    open_project = Signal(str)

    def __init__(self, settings, catalog, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.catalog = catalog
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, 8, 0)
        lay.setSpacing(18)

        hero = QFrame()
        hero.setObjectName("hero")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(34, 30, 34, 30)
        hl.setSpacing(26)
        col = QVBoxLayout()
        col.setSpacing(8)
        col.addWidget(label("Welcome to ShadowLab", "dim"))
        col.addWidget(label("Studio-quality voiceovers,\nentirely on your computer.", "heroTitle"))
        col.addWidget(label("Paste a script, pick a voice, get audio and perfectly timed subtitles. No cloud, no subscription, your files never leave this machine.", "subtitle", True))
        col.addSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.btn_new = QPushButton("  New voiceover")
        self.btn_new.setObjectName("primary")
        icons.bind_button(self.btn_new, "sparkle", "onaccent", 20)
        glow(self.btn_new)
        self.btn_quick = icon_button("transcribe", "Quick Transcribe", object_name="ghost")
        row.addWidget(self.btn_new)
        row.addWidget(self.btn_quick)
        row.addStretch(1)
        col.addLayout(row)
        col.addStretch(1)
        hl.addLayout(col, 1)
        emblem = QLabel()
        pm = QPixmap(str(branding.EMBLEM))
        emblem.setPixmap(pm.scaled(210, 210, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        hl.addWidget(emblem, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(hero)

        stats = QHBoxLayout()
        stats.setSpacing(14)
        self.s_compute = Stat("cpu", "Compute")
        self.s_ram = Stat("bolt", "Memory free")
        self.s_models = Stat("models", "Models ready")
        self.s_voices = Stat("mic", "Saved voices")
        for s in (self.s_compute, self.s_ram, self.s_models, self.s_voices):
            stats.addWidget(s)
        lay.addLayout(stats)

        tiles = QHBoxLayout()
        tiles.setSpacing(14)
        data = [
            ("studio", "Studio", "Write, voice and subtitle a full script.", 1),
            ("models", "Model Library", "Download and manage voice and speech models.", 2),
            ("mic", "Voice Library", "Keep reference voices for cloning.", 3),
            ("settings", "Settings", "Storage, CPU or GPU, output defaults.", 4),
        ]
        for ic, t, d, idx in data:
            tile = Tile(ic, t, d)
            tile.clicked.connect(lambda i=idx: self.navigate.emit(i))
            tiles.addWidget(tile)
        lay.addLayout(tiles)

        self.recent = Card("Recent projects", "Your latest voiceovers", "folder")
        self.recent_list = QVBoxLayout()
        self.recent_list.setSpacing(8)
        self.recent.body.addLayout(self.recent_list)
        lay.addWidget(self.recent)
        lay.addStretch(1)
        scroll.setWidget(host)
        outer.addWidget(scroll)
        self.btn_new.clicked.connect(lambda: self.navigate.emit(1))
        self.btn_quick.clicked.connect(self.quick_requested.emit)
        self.refresh()

    def refresh(self):
        gpu = gpu_info() if self.settings.get("device") != "cpu" else None
        if self.settings.get("device") == "cpu":
            self.s_compute.set_value("CPU only")
        elif gpu:
            self.s_compute.set_value(gpu["name"].replace("NVIDIA GeForce ", ""))
        else:
            self.s_compute.set_value("CPU (no GPU found)")
        self.s_ram.set_value(fmt_bytes(ram_info()["available"]))
        ready = sum(1 for m in self.catalog.values() if compute_status(self.settings, m) == READY)
        self.s_models.set_value(f"{ready} of {len(self.catalog)}")
        try:
            self.s_voices.set_value(str(len(VoiceStore(self.settings).list())))
        except Exception:
            self.s_voices.set_value("0")
        while self.recent_list.count():
            item = self.recent_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        projects = []
        out = self.settings.outputs_dir
        if out.exists():
            for d in out.iterdir():
                if d.is_dir() and (d / "voiceover.wav").exists():
                    projects.append((d.stat().st_mtime, d))
        projects.sort(reverse=True)
        if not projects:
            self.recent_list.addWidget(label("No projects yet. Your first voiceover will appear here.", "dim"))
        for mtime, d in projects[:6]:
            row = QFrame()
            row.setObjectName("cardRaised")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 10, 14, 10)
            rl.addWidget(label(d.name, "h2"))
            rl.addWidget(label(time.strftime("%d %b %Y, %H:%M", time.localtime(mtime)), "dim"))
            rl.addStretch(1)
            b_load = icon_button("text", "Load script", object_name="ghost")
            b_open = icon_button("folder", "Open folder", object_name="ghost")
            b_load.clicked.connect(lambda _=False, p=str(d): self.open_project.emit(p))
            b_open.clicked.connect(lambda _=False, p=str(d): QDesktopServices.openUrl(QUrl.fromLocalFile(p)))
            rl.addWidget(b_load)
            rl.addWidget(b_open)
            self.recent_list.addWidget(row)
