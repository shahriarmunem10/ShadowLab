from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget

from app import branding, icons, theme
from app.widgets.common import label, pill

EXPANDED = 232
COLLAPSED = 78
NAV = (("Home", "home"), ("Studio", "studio"), ("Models", "models"), ("Voices", "mic"), ("Settings", "settings"))


class Sidebar(QWidget):
    page_changed = Signal(int)
    quick_requested = Signal()
    theme_toggle_requested = Signal()
    collapsed_changed = Signal(bool)

    def __init__(self, collapsed=False, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.collapsed = collapsed
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 20, 0, 14)
        lay.setSpacing(0)
        self.logo = QLabel()
        self.logo.setContentsMargins(20, 0, 0, 0)
        lay.addWidget(self.logo)
        self.credit = label("DEVELOPED BY SHAHRIAR MUNEM", "credit")
        self.credit.setContentsMargins(22, 0, 0, 0)
        lay.addSpacing(6)
        lay.addWidget(self.credit)
        lay.addSpacing(14)
        line = QFrame()
        line.setObjectName("sideLine")
        lay.addWidget(line)
        lay.addSpacing(12)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setFixedHeight(len(NAV) * 52 + 12)
        for name, ic in NAV:
            item = QListWidgetItem()
            icons.bind_nav_item(item, ic)
            self.nav.addItem(item)
        lay.addWidget(self.nav)
        lay.addStretch(1)
        self.btn_quick = QPushButton()
        self.btn_quick.setObjectName("ghost")
        icons.bind_button(self.btn_quick, "transcribe", "text", 18)
        self.btn_collapse = QPushButton()
        self.btn_collapse.setObjectName("ghost")
        for b in (self.btn_quick, self.btn_collapse):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bottom = QVBoxLayout()
        self.bottom.setContentsMargins(14, 0, 14, 0)
        self.bottom.setSpacing(8)
        self.bottom.addWidget(self.btn_quick)
        self.bottom.addWidget(self.btn_collapse)
        lay.addLayout(self.bottom)
        lay.addSpacing(10)
        trow = QHBoxLayout()
        trow.setContentsMargins(14, 0, 14, 0)
        self.btn_theme = QPushButton()
        self.btn_theme.setObjectName("ghost")
        self.btn_theme.setFixedSize(38, 34)
        self.btn_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pill = pill("")
        trow.addWidget(self.btn_theme)
        trow.addStretch(1)
        trow.addWidget(self.pill)
        self.trow = trow
        lay.addLayout(trow)
        lay.addSpacing(8)
        self.version = label(f"v{branding.VERSION}", "version")
        self.version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.version)
        self.nav.currentRowChanged.connect(self.page_changed.emit)
        self.btn_quick.clicked.connect(self.quick_requested.emit)
        self.btn_collapse.clicked.connect(lambda: self.set_collapsed(not self.collapsed, True))
        self.btn_theme.clicked.connect(self.theme_toggle_requested.emit)
        self.group = None
        self.set_collapsed(collapsed, False)
        self.refresh_theme()

    def refresh_theme(self):
        if self.collapsed:
            pm = QPixmap(str(branding.EMBLEM)).scaledToWidth(44, Qt.TransformationMode.SmoothTransformation)
            self.logo.setContentsMargins(0, 0, 0, 0)
            self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        else:
            pm = QPixmap(str(theme.logo_path())).scaledToWidth(150, Qt.TransformationMode.SmoothTransformation)
            self.logo.setContentsMargins(20, 0, 0, 0)
            self.logo.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.logo.setPixmap(pm)
        self.btn_theme.setIcon(icons.icon("sun" if theme.is_dark() else "moon", "text", 18))
        self.btn_theme.setToolTip("Switch to light theme" if theme.is_dark() else "Switch to dark theme")
        self.btn_collapse.setIcon(icons.icon("chevron_right" if self.collapsed else "chevron_left", "text", 18))
        icons.refresh_all()

    def _apply_labels(self):
        c = self.collapsed
        for i, (name, _) in enumerate(NAV):
            item = self.nav.item(i)
            item.setText("" if c else "   " + name)
            item.setToolTip(name if c else "")
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter if c else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.credit.setVisible(not c)
        self.version.setVisible(not c)
        self.pill.setVisible(not c)
        self.btn_quick.setText("" if c else "  Quick Transcribe")
        self.btn_quick.setToolTip("Quick Transcribe")
        self.btn_collapse.setText("" if c else "  Collapse")
        self.btn_collapse.setToolTip("Expand the sidebar" if c else "")
        self.nav.setStyleSheet("QListWidget#nav::item { margin: 2px 10px; padding: 11px 0; }" if c else "")
        self.trow.setDirection(QHBoxLayout.Direction.LeftToRight)
        self.refresh_theme()

    def set_collapsed(self, collapsed, animate=False):
        self.collapsed = collapsed
        target = COLLAPSED if collapsed else EXPANDED
        self._apply_labels()
        if animate:
            start = self.width()
            group = QParallelAnimationGroup(self)
            for prop in (b"minimumWidth", b"maximumWidth"):
                a = QPropertyAnimation(self, prop, self)
                a.setDuration(220)
                a.setStartValue(start)
                a.setEndValue(target)
                a.setEasingCurve(QEasingCurve.Type.InOutCubic)
                group.addAnimation(a)
            self.group = group
            group.start()
        else:
            self.setMinimumWidth(target)
            self.setMaximumWidth(target)
        self.collapsed_changed.emit(collapsed)

    def set_compute(self, text, state):
        self.pill.setText(text)
        theme.set_state(self.pill, state)
