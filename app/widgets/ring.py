from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QConicalGradient, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from app import theme


class RingProgress(QWidget):
    def __init__(self, size=96, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._display = 0.0
        self._target = 0.0
        self._spin = 0.0
        self._active = False
        self._done_pulse = 0.0
        self.anim = QPropertyAnimation(self, b"display", self)
        self.anim.setDuration(520)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)

    def get_display(self):
        return self._display

    def set_display(self, v):
        self._display = v
        self.update()

    display = Property(float, get_display, set_display)

    def set_value(self, pct):
        pct = max(0.0, min(100.0, float(pct)))
        self._target = pct
        self.anim.stop()
        self.anim.setStartValue(self._display)
        self.anim.setEndValue(pct)
        self.anim.start()

    def reset(self):
        self.anim.stop()
        self._display = 0.0
        self._target = 0.0
        self._done_pulse = 0.0
        self.update()

    def set_active(self, active):
        self._active = active
        if active:
            self.timer.start()
        else:
            self.timer.stop()
            self.update()

    def finish(self):
        self.set_value(100)
        self._done_pulse = 1.0
        self.timer.start()

    def _tick(self):
        self._spin = (self._spin + 4.0) % 360.0
        if self._done_pulse > 0:
            self._done_pulse = max(0.0, self._done_pulse - 0.02)
            if self._done_pulse == 0 and not self._active:
                self.timer.stop()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = min(self.width(), self.height())
        width = s * 0.11
        rect = QRectF(width, width, s - 2 * width, s - 2 * width)
        track = QPen(QColor(theme.c("SURFACE3")), width)
        track.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(track)
        p.drawArc(rect, 0, 360 * 16)
        span = int(-self._display / 100.0 * 360 * 16)
        if self._display > 0.3:
            grad = QConicalGradient(rect.center(), 90)
            grad.setColorAt(0.0, QColor(theme.c("GA")))
            grad.setColorAt(1.0, QColor(theme.c("GB")))
            pen = QPen(grad, width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, 90 * 16, span)
        if self._active and self._display < 99.5:
            head = QColor(theme.c("TEXT"))
            head.setAlpha(110)
            pen = QPen(head, width * 0.45)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rect.adjusted(width * 0.28, width * 0.28, -width * 0.28, -width * 0.28), int((90 - self._spin) * 16), -40 * 16)
        if self._done_pulse > 0:
            glow = QColor(theme.c("GOOD"))
            glow.setAlpha(int(120 * self._done_pulse))
            p.setPen(QPen(glow, width * (1.0 + 0.6 * self._done_pulse)))
            p.drawArc(rect, 0, 360 * 16)
        p.setPen(QColor(theme.c("TEXT")))
        f = QFont(self.font())
        f.setPointSizeF(max(s * 0.165, 8.5))
        f.setBold(True)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, f"{int(round(self._display))}%")
