from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from app import icons
from app import theme
from app.theme import set_state


def icon_bubble(icon_name, size=22, box=38, role="accent"):
    ic = QLabel()
    icons.bind_label(ic, icon_name, role, size)
    ic.setFixedSize(box, box)
    ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ic.setObjectName("iconBubble")
    return ic


def label(text, name=None, wrap=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    if wrap:
        lb.setWordWrap(True)
    return lb


def chip(text, accent=False):
    return label(text, "chipAccent" if accent else "chip")


def pill(text, state=""):
    lb = label(text, "pill")
    set_state(lb, state)
    return lb


_glows = []


def _apply_glow(widget):
    if theme.is_flat():
        widget.setGraphicsEffect(None)
        return
    eff = QGraphicsDropShadowEffect(widget)
    c = QColor(theme.c("GA"))
    c.setAlpha(110)
    eff.setColor(c)
    eff.setBlurRadius(30)
    eff.setOffset(0, 4)
    widget.setGraphicsEffect(eff)


def glow(widget):
    import weakref

    _glows.append(weakref.ref(widget))
    _apply_glow(widget)


def refresh_glows():
    alive = []
    for ref in _glows:
        w = ref()
        if w is not None:
            try:
                _apply_glow(w)
                alive.append(ref)
            except RuntimeError:
                pass
    _glows[:] = alive


def icon_button(name, text="", tooltip="", object_name="", color="text"):
    b = QPushButton(text)
    icons.bind_button(b, name, color, 18)
    if tooltip:
        b.setToolTip(tooltip)
    if object_name:
        b.setObjectName(object_name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def fade_in(widget, ms=240):
    eff = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(ms)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def done():
        widget.setGraphicsEffect(None)

    anim.finished.connect(done)
    widget._fade_anim = anim
    anim.start()


class Card(QFrame):
    def __init__(self, title=None, subtitle=None, icon_name=None, raised=False, parent=None):
        super().__init__(parent)
        self.setObjectName("cardRaised" if raised else "card")
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)
        self.header = None
        if title:
            self.header = QHBoxLayout()
            self.header.setSpacing(12)
            if icon_name:
                self.header.addWidget(icon_bubble(icon_name, 22, 38))
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(label(title, "h2"))
            if subtitle:
                col.addWidget(label(subtitle, "dim"))
            self.header.addLayout(col, 1)
            root.addLayout(self.header)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        root.addLayout(self.body, 1)

    def add_header_widget(self, w):
        if self.header is not None:
            self.header.addWidget(w)


class Segmented(QFrame):
    changed = Signal(object)

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.setObjectName("segHost")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(4)
        self.buttons = []
        for text, value in items:
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, v=value: self.set_value(v, True))
            lay.addWidget(b)
            self.buttons.append((b, value))
        if self.buttons:
            self.buttons[0][0].setChecked(True)
        self._value = items[0][1] if items else None

    def set_value(self, value, emit=False):
        for b, v in self.buttons:
            b.setChecked(v == value)
        if value != self._value:
            self._value = value
            if emit:
                self.changed.emit(value)
        elif emit:
            self.changed.emit(value)

    def value(self):
        return self._value


class LabeledSlider(QWidget):
    valueChanged = Signal(float)

    def __init__(self, minimum, maximum, step, default, fmt="{:.2f}", parent=None):
        super().__init__(parent)
        self.step = step
        self.fmt = fmt
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(int(round(minimum / step)), int(round(maximum / step)))
        self.slider.setValue(int(round(default / step)))
        self.value_label = QLabel(fmt.format(default))
        self.value_label.setMinimumWidth(48)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.value_label)
        self.slider.valueChanged.connect(self._changed)

    def _changed(self, v):
        val = v * self.step
        self.value_label.setText(self.fmt.format(val))
        self.valueChanged.emit(val)

    def value(self):
        return self.slider.value() * self.step

    def set_value(self, value):
        self.slider.setValue(int(round(value / self.step)))


class Toast(QFrame):
    def __init__(self, parent, text, kind="info"):
        super().__init__(parent)
        self.setObjectName("toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 18, 12)
        lay.setSpacing(10)
        ic = QLabel()
        name = {"good": "check", "warn": "bolt", "error": "x"}.get(kind, "sparkle")
        color = {"good": "good", "warn": "warn", "error": "bad"}.get(kind, "accent")
        ic.setPixmap(icons.pixmap(name, color, 18))
        lay.addWidget(ic)
        msg = QLabel(text)
        msg.setWordWrap(True)
        msg.setMaximumWidth(420)
        lay.addWidget(msg)
        self.adjustSize()
        self.move((parent.width() - self.width()) // 2, parent.height() - self.height() - 56)
        self.show()
        self.raise_()
        self.eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.eff)
        self.anim = QPropertyAnimation(self.eff, b"opacity", self)
        self.anim.setDuration(350)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.start()
        QTimer.singleShot(3600, self._fade_out)

    def _fade_out(self):
        self.anim = QPropertyAnimation(self.eff, b"opacity", self)
        self.anim.setDuration(500)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.finished.connect(self.deleteLater)
        self.anim.start()


def toast(window, text, kind="info"):
    host = window.centralWidget() if hasattr(window, "centralWidget") and window.centralWidget() else window
    Toast(host, text, kind)
