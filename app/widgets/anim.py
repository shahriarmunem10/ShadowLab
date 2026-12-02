import math

from PySide6.QtCore import QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from app import icons


def _canvas(size):
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(scale)
    return pm


def eq_pixmap(frame, color, size=18):
    pm = _canvas(size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(icons.resolve(color)))
    bars = 4
    gap = size * 0.12
    bw = (size - gap * (bars + 1)) / bars
    for i in range(bars):
        h = size * (0.3 + 0.55 * abs(math.sin(frame * 0.35 + i * 1.3)))
        x = gap + i * (bw + gap)
        p.drawRoundedRect(QRectF(x, (size - h) / 2, bw, h), bw / 2, bw / 2)
    p.end()
    return pm


def spinner_pixmap(frame, color, size=18):
    pm = _canvas(size)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(icons.resolve(color)), size * 0.13)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    m = size * 0.16
    p.drawArc(QRectF(m, m, size - 2 * m, size - 2 * m), int((-frame * 22) % 360 * 16), 250 * 16)
    p.end()
    return pm


class ButtonAnimator(QObject):
    def __init__(self, button, idle_icon="play", role="text", parent=None):
        super().__init__(parent or button)
        self.button = button
        self.idle_icon = idle_icon
        self.role = role
        self.mode = "idle"
        self.frame = 0
        self.timer = QTimer(self)
        self.timer.setInterval(85)
        self.timer.timeout.connect(self._tick)
        self.set_mode("idle")

    def set_idle_icon(self, name):
        self.idle_icon = name
        if self.mode == "idle":
            self.set_mode("idle")

    def set_mode(self, mode):
        self.mode = mode
        self.frame = 0
        if mode == "idle":
            self.timer.stop()
            self.button.setIcon(icons.icon(self.idle_icon, self.role, 18))
        else:
            self.timer.start()
            self._tick()

    def _tick(self):
        self.frame += 1
        pm = eq_pixmap(self.frame, self.role) if self.mode == "eq" else spinner_pixmap(self.frame, self.role)
        ic = QIcon()
        ic.addPixmap(pm)
        self.button.setIcon(ic)

    def refresh(self):
        if self.mode == "idle":
            self.button.setIcon(icons.icon(self.idle_icon, self.role, 18))
