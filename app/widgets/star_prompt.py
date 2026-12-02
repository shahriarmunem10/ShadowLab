from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app import icons
from app.branding import APP_NAME, REPO_URL
from app.widgets.common import glow, label


class StarPrompt(QFrame):
    star_clicked = Signal()
    later_clicked = Signal()
    never_clicked = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("starPrompt")
        self.setFixedWidth(370)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 16)
        lay.setSpacing(8)
        top = QHBoxLayout()
        ic = QLabel()
        icons.bind_label(ic, "star", "warn", 20, 2.0, "warn")
        top.addWidget(ic)
        top.addWidget(label(f"Enjoying {APP_NAME}?", "h2"))
        top.addStretch(1)
        close = QPushButton()
        close.setObjectName("closeBtn")
        icons.bind_button(close, "x", "muted", 14)
        close.setFixedSize(28, 28)
        close.setToolTip("Close")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        top.addWidget(close)
        lay.addLayout(top)
        lay.addWidget(label("If it saves you time, a star on GitHub helps other people find it. This is completely optional.", "muted", True))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.star = QPushButton("  Star on GitHub")
        self.star.setObjectName("accent")
        icons.bind_button(self.star, "star", "onaccent", 16)
        self.later = QPushButton("Maybe later")
        self.later.setObjectName("ghost")
        row.addWidget(self.star)
        row.addWidget(self.later)
        lay.addLayout(row)
        never = QPushButton("Don't show this again")
        never.setObjectName("linkBtn")
        never.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(never, 0, Qt.AlignmentFlag.AlignLeft)
        close.clicked.connect(self._later)
        self.later.clicked.connect(self._later)
        never.clicked.connect(self._never)
        self.star.clicked.connect(self._star)
        self.hide()
        self.auto = QTimer(self)
        self.auto.setSingleShot(True)
        self.auto.timeout.connect(self._later)

    def _place(self):
        p = self.parentWidget()
        self.adjustSize()
        self.move(p.width() - self.width() - 28, p.height() - self.height() - 28)

    def present(self):
        self._place()
        self.show()
        self.raise_()
        self.auto.start(30000)

    def reposition(self):
        if self.isVisible():
            self._place()

    def _later(self):
        self.auto.stop()
        self.hide()
        self.later_clicked.emit()

    def _never(self):
        self.auto.stop()
        self.hide()
        self.never_clicked.emit()

    def _star(self):
        self.auto.stop()
        QDesktopServices.openUrl(QUrl(REPO_URL))
        self.hide()
        self.star_clicked.emit()
