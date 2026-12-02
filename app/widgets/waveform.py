import numpy as np
import soundfile as sf
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from app import theme


class Waveform(QWidget):
    seek_requested = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(64)
        self.peaks = None
        self.duration = 0.0
        self.position = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def load(self, path, bins=900):
        try:
            data, sr = sf.read(str(path), dtype="float32", always_2d=False)
        except Exception:
            self.clear()
            return
        if data.ndim > 1:
            data = data.mean(axis=1)
        self.duration = len(data) / float(sr)
        n = len(data)
        if n == 0:
            self.clear()
            return
        bins = min(bins, n)
        edges = np.linspace(0, n, bins + 1, dtype=np.int64)
        peaks = np.zeros(bins, dtype="float32")
        for i in range(bins):
            seg = data[edges[i]:edges[i + 1]]
            if seg.size:
                peaks[i] = float(np.max(np.abs(seg)))
        top = float(peaks.max()) or 1.0
        self.peaks = peaks / top
        self.position = 0.0
        self.update()

    def clear(self):
        self.peaks = None
        self.duration = 0.0
        self.position = 0.0
        self.update()

    def set_position_ms(self, ms):
        if self.duration > 0:
            self.position = min(max(ms / 1000.0 / self.duration, 0.0), 1.0)
            self.update()

    def mousePressEvent(self, event):
        if self.duration > 0 and self.width() > 0:
            frac = min(max(event.position().x() / self.width(), 0.0), 1.0)
            self.position = frac
            self.update()
            self.seek_requested.emit(frac * self.duration * 1000.0)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.c("SURFACE2")))
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)
        if self.peaks is None:
            p.setPen(QColor(theme.c("DIM")))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "The waveform appears here after generation")
            return
        n = len(self.peaks)
        inner_w = w - 24
        bar_w = max(inner_w / n, 1.0)
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(theme.c("GA")))
        grad.setColorAt(1.0, QColor(theme.c("GB")))
        idle = QColor(theme.c("BORDER_HI"))
        mid = h / 2.0
        played = int(self.position * n)
        for i, v in enumerate(self.peaks):
            x = 12 + i * bar_w
            bh = max(v * (h - 28), 2.0)
            p.setBrush(idle if i >= played else grad)
            p.drawRoundedRect(QRectF(x, mid - bh / 2, max(bar_w - 1.0, 1.0), bh), 1.2, 1.2)
        x = 12 + self.position * inner_w
        p.setPen(QPen(QColor(theme.c("TEXT")), 2))
        p.drawLine(int(x), 8, int(x), h - 8)
