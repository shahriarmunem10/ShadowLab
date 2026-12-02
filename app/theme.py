import re
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"

THEMES = {
    "shadow_violet": {
        "label": "Shadow Violet", "dark": True, "flat": False, "logo": "dark",
        "BG": "#120d27", "SURFACE": "#1a1338", "SURFACE2": "#221a45", "SURFACE3": "#2b2257",
        "BORDER": "#342a63", "BORDER_HI": "#4a3d86", "TEXT": "#f1eefc", "MUTED": "#aaa2cc", "DIM": "#7d75a3",
        "ACCENT": "#a99bff", "ACCENT2": "#ff6b4a", "GA": "#ff7a59", "GB": "#b58cff", "GAH": "#ff9174", "GBH": "#c8a6ff",
        "ONACCENT": "#1a1033", "GOOD": "#3ddc97", "WARN": "#ffc857", "BAD": "#ff6b6b",
    },
    "aurora": {
        "label": "Aurora", "dark": True, "flat": False, "logo": "dark",
        "BG": "#0a0c11", "SURFACE": "#11141b", "SURFACE2": "#161a23", "SURFACE3": "#1c212c",
        "BORDER": "#222836", "BORDER_HI": "#303853", "TEXT": "#e9edf5", "MUTED": "#8b94a8", "DIM": "#5d6577",
        "ACCENT": "#22d3ee", "ACCENT2": "#7c5cff", "GA": "#22d3ee", "GB": "#7c5cff", "GAH": "#5be3f5", "GBH": "#9a82ff",
        "ONACCENT": "#06080c", "GOOD": "#34d399", "WARN": "#fbbf24", "BAD": "#f87171",
    },
    "graphite": {
        "label": "Graphite (minimal)", "dark": True, "flat": True, "logo": "dark",
        "BG": "#0f1012", "SURFACE": "#16171a", "SURFACE2": "#1b1c20", "SURFACE3": "#232529",
        "BORDER": "#26282d", "BORDER_HI": "#363940", "TEXT": "#ececee", "MUTED": "#9a9ca5", "DIM": "#666972",
        "ACCENT": "#d9dbe2", "ACCENT2": "#ff6b4a", "GA": "#ff6b4a", "GB": "#ff6b4a", "GAH": "#ff8466", "GBH": "#ff8466",
        "ONACCENT": "#1a0b07", "GOOD": "#4cd7a0", "WARN": "#f2c14e", "BAD": "#f26b6b",
    },
    "pearl": {
        "label": "Pearl (light)", "dark": False, "flat": False, "logo": "light",
        "BG": "#f5f3fb", "SURFACE": "#ffffff", "SURFACE2": "#f1eef9", "SURFACE3": "#e8e3f4",
        "BORDER": "#e0daef", "BORDER_HI": "#c9c0e3", "TEXT": "#1c1633", "MUTED": "#5f5880", "DIM": "#8e87aa",
        "ACCENT": "#6c4ee0", "ACCENT2": "#e8553d", "GA": "#ff7a59", "GB": "#8f6bff", "GAH": "#ff8f72", "GBH": "#a285ff",
        "ONACCENT": "#ffffff", "GOOD": "#12a672", "WARN": "#b97c00", "BAD": "#d93a3a",
    },
}
DEFAULT_THEME = "shadow_violet"
_current = {"name": DEFAULT_THEME}


def theme_name():
    return _current["name"]


def theme():
    return THEMES[_current["name"]]


def c(token):
    return theme()[token]


def is_flat():
    return bool(theme()["flat"])


def is_dark():
    return bool(theme()["dark"])


def rgba(hex_color, alpha):
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{int(alpha * 255)})"


def gradient(a, b):
    if is_flat():
        return a
    return f"qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {a}, stop:1 {b})"


STYLE_TEMPLATE = """
* { font-family: "Inter", "Segoe UI Variable Text", "Segoe UI", "Nirmala UI", sans-serif; font-size: 10pt; color: @TEXT@; }
QMainWindow, QDialog, QWidget#root { background: @BG@; }
QToolTip { background: @SURFACE3@; color: @TEXT@; border: 1px solid @BORDER_HI@; padding: 6px 8px; border-radius: 6px; }

QWidget#sidebar { background: @SURFACE@; border-right: 1px solid @BORDER@; }
QListWidget#nav { background: transparent; border: none; outline: none; padding: 0; }
QListWidget#nav::item { padding: 11px 14px; margin: 2px 12px; border-radius: 10px; color: @MUTED@; }
QListWidget#nav::item:hover { background: @SURFACE2@; color: @TEXT@; }
QListWidget#nav::item:selected { background: @ACC_SOFT@; color: @TEXT@; border: 1px solid @ACC_LINE@; }
QLabel#credit { color: @DIM@; font-size: 7pt; letter-spacing: 0.6px; }
QLabel#version { color: @DIM@; font-size: 8pt; }
QFrame#sideLine { background: @BORDER@; max-height: 1px; min-height: 1px; }
QPushButton#collapse { background: transparent; border: 1px solid @BORDER@; border-radius: 9px; padding: 0; }
QPushButton#collapse:hover { background: @SURFACE2@; border: 1px solid @BORDER_HI@; }

QFrame#card { background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 16px; }
QFrame#cardRaised { background: @SURFACE2@; border: 1px solid @BORDER@; border-radius: 14px; }
QFrame#hero { border: 1px solid @ACC_LINE@; border-radius: 20px; background: @HERO_GRAD@; }
QFrame#tile { background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 16px; }
QFrame#tile:hover { border: 1px solid @ACCENT@; background: @SURFACE2@; }
QFrame#dropZone { background: @SURFACE2@; border: 1.5px dashed @BORDER_HI@; border-radius: 12px; }
QFrame#dropZone[active="true"] { border: 1.5px dashed @ACCENT@; background: @ACC_SOFT@; }
QFrame#divider { background: @BORDER@; max-height: 1px; min-height: 1px; }
QFrame#bar { background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 18px; }
QLabel#iconBubble { background: @ACC_SOFT@; border-radius: 12px; }
QFrame#swatch { background: @SURFACE2@; border: 1.5px solid @BORDER@; border-radius: 14px; }
QFrame#swatch[selected="true"] { border: 2px solid @ACCENT@; }

QLabel { background: transparent; }
QLabel#title { font-size: 20pt; font-weight: 700; }
QLabel#heroTitle { font-size: 24pt; font-weight: 700; }
QLabel#h2 { font-size: 11.5pt; font-weight: 600; }
QLabel#subtitle { color: @MUTED@; font-size: 10pt; }
QLabel#muted { color: @MUTED@; }
QLabel#dim { color: @DIM@; font-size: 9pt; }
QLabel#ringText { font-size: 15pt; font-weight: 700; }
QLabel#chip { background: @SURFACE3@; border: 1px solid @BORDER@; border-radius: 9px; padding: 2px 9px; color: @MUTED@; font-size: 8.5pt; }
QLabel#chipAccent { background: @ACC_SOFT@; border: 1px solid @ACC_LINE@; border-radius: 9px; padding: 2px 9px; color: @ACCENT@; font-size: 8.5pt; }
QLabel#pill { border-radius: 11px; padding: 4px 12px; font-size: 8.5pt; font-weight: 600; background: @SURFACE3@; color: @MUTED@; }
QLabel#pill[state="ready"] { background: @GOOD_SOFT@; color: @GOOD@; }
QLabel#pill[state="busy"] { background: @ACC_SOFT@; color: @ACCENT@; }
QLabel#pill[state="paused"] { background: @WARN_SOFT@; color: @WARN@; }
QLabel#pill[state="error"] { background: @BAD_SOFT@; color: @BAD@; }
QLabel#pill[state="verify"] { background: @ACC2_SOFT@; color: @ACCENT2@; }
QLabel#banner { background: @WARN_SOFT@; border: 1px solid @WARN_LINE@; border-radius: 12px; padding: 10px 14px; color: @WARN@; }
QLabel#stage { color: @DIM@; font-weight: 600; padding: 2px 10px; border-radius: 10px; }
QLabel#stage[state="active"] { color: @ACCENT@; background: @ACC_SOFT@; }
QLabel#stage[state="done"] { color: @GOOD@; }

QPlainTextEdit, QTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: @SURFACE2@; border: 1px solid @BORDER@; border-radius: 10px; padding: 7px 10px; selection-background-color: @ACCENT2@; selection-color: #ffffff; }
QPlainTextEdit, QTextEdit { padding: 12px; font-size: 10.5pt; }
QPlainTextEdit:focus, QTextEdit:focus, QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus { border: 1px solid @ACCENT@; }
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled { color: @DIM@; background: @SURFACE@; }
QComboBox { padding-right: 28px; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: url(@CHEVRON@); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: @SURFACE2@; border: 1px solid @BORDER_HI@; border-radius: 10px; padding: 4px; selection-background-color: @SEL@; outline: none; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 20px; border: none; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 20px; border: none; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(@UP@); width: 9px; height: 9px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(@DOWN@); width: 9px; height: 9px; }

QPushButton { background: @SURFACE3@; border: 1px solid @BORDER@; border-radius: 10px; padding: 8px 16px; font-weight: 500; }
QPushButton:hover { background: @BTN_HOVER@; border: 1px solid @BORDER_HI@; }
QPushButton:pressed { background: @SURFACE2@; }
QPushButton:disabled { color: @DIM@; background: @SURFACE@; border: 1px solid @BORDER@; }
QPushButton#primary { background: @GRADIENT@; border: none; color: @ONACCENT@; font-weight: 700; padding: 12px 26px; font-size: 11pt; border-radius: 14px; }
QPushButton#primary:hover { background: @GRADIENT_HOVER@; }
QPushButton#primary:disabled { background: @SURFACE3@; color: @DIM@; }
QPushButton#accent { background: @GRADIENT@; border: none; color: @ONACCENT@; font-weight: 700; padding: 8px 18px; }
QPushButton#accent:hover { background: @GRADIENT_HOVER@; }
QPushButton#accent:disabled { background: @SURFACE3@; color: @DIM@; }
QPushButton#ghost { background: transparent; border: 1px solid @BORDER@; color: @TEXT@; }
QPushButton#ghost:hover { background: @SURFACE2@; border: 1px solid @ACCENT@; }
QPushButton#danger { background: @BAD_SOFT@; border: 1px solid @BAD_LINE@; color: @BAD@; }
QPushButton#danger:hover { background: @BAD_LINE@; }
QPushButton#danger:disabled { background: @SURFACE@; border: 1px solid @BORDER@; color: @DIM@; }
QPushButton#seg { background: transparent; border: none; border-radius: 9px; padding: 7px 18px; color: @MUTED@; font-weight: 600; }
QPushButton#seg:checked { background: @GRADIENT@; color: @ONACCENT@; }
QPushButton#seg:hover:!checked { color: @TEXT@; }
QFrame#segHost { background: @SURFACE2@; border: 1px solid @BORDER@; border-radius: 12px; }
QPushButton#closeBtn { background: transparent; border: none; padding: 0; border-radius: 13px; }
QPushButton#closeBtn:hover { background: @SURFACE3@; }
QPushButton#linkBtn { background: transparent; border: none; color: @DIM@; padding: 2px 0; text-align: left; font-size: 8.5pt; }
QPushButton#linkBtn:hover { color: @MUTED@; text-decoration: underline; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0; padding: 8px 14px; color: @MUTED@; font-weight: 600; }
QPushButton#tab:checked { color: @TEXT@; border-bottom: 2px solid @ACCENT@; }
QPushButton#iconOnly { padding: 8px; }

QCheckBox, QRadioButton { spacing: 9px; background: transparent; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 6px; border: 1px solid @BORDER_HI@; background: @SURFACE2@; }
QCheckBox::indicator:hover { border: 1px solid @ACCENT@; }
QCheckBox::indicator:checked { background: @GRADIENT@; border: none; image: url(@CHECK@); }
QCheckBox::indicator:disabled { background: @SURFACE@; border: 1px solid @BORDER@; }

QSlider::groove:horizontal { height: 6px; background: @SURFACE3@; border-radius: 3px; }
QSlider::sub-page:horizontal { background: @GRADIENT@; border-radius: 3px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; background: #ffffff; border: 2px solid @ACCENT@; }
QSlider::handle:horizontal:hover { border: 2px solid @ACCENT2@; }

QProgressBar { background: @SURFACE3@; border: none; border-radius: 7px; text-align: center; min-height: 14px; max-height: 14px; color: transparent; }
QProgressBar::chunk { background: @GRADIENT@; border-radius: 7px; }

QListWidget { background: @SURFACE2@; border: 1px solid @BORDER@; border-radius: 10px; padding: 4px; outline: none; }
QListWidget::item { padding: 6px 8px; border-radius: 6px; }
QListWidget::item:selected { background: @SEL@; }
QListWidget::item:hover { background: @SURFACE3@; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: @BORDER_HI@; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: @DIM@; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: @BORDER_HI@; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QTableWidget { background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 12px; gridline-color: @BORDER@; alternate-background-color: @SURFACE2@; }
QTableWidget::item { padding: 6px; border: none; }
QTableWidget::item:selected { background: @SEL@; }
QHeaderView::section { background: @SURFACE2@; border: none; border-bottom: 1px solid @BORDER@; padding: 9px; color: @MUTED@; font-weight: 600; }
QTableCornerButton::section { background: @SURFACE2@; border: none; }

QGroupBox { border: 1px solid @BORDER@; border-radius: 14px; margin-top: 16px; padding: 14px 12px 12px 12px; background: @SURFACE@; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 8px; color: @ACCENT@; font-weight: 600; }
QMenu { background: @SURFACE2@; border: 1px solid @BORDER_HI@; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 22px; border-radius: 8px; }
QMenu::item:selected { background: @SEL@; }
QMessageBox { background: @SURFACE@; }
QStatusBar { background: @SURFACE@; color: @MUTED@; border-top: 1px solid @BORDER@; }
QStatusBar QLabel { color: @MUTED@; }

QFrame#starPrompt { background: @SURFACE2@; border: 1px solid @ACCENT@; border-radius: 16px; }
QFrame#toast { background: @SURFACE3@; border: 1px solid @BORDER_HI@; border-radius: 14px; }
"""


def _derived():
    t = theme()
    accent = t["ACCENT"]
    d = dict(t)
    d["ACC_SOFT"] = rgba(accent, 0.14)
    d["ACC_LINE"] = rgba(accent, 0.45)
    d["ACC2_SOFT"] = rgba(t["ACCENT2"], 0.16)
    d["SEL"] = rgba(accent, 0.28)
    d["GOOD_SOFT"] = rgba(t["GOOD"], 0.16)
    d["WARN_SOFT"] = rgba(t["WARN"], 0.14)
    d["WARN_LINE"] = rgba(t["WARN"], 0.45)
    d["BAD_SOFT"] = rgba(t["BAD"], 0.12)
    d["BAD_LINE"] = rgba(t["BAD"], 0.4)
    d["BTN_HOVER"] = t["BORDER"] if t["dark"] else t["SURFACE2"]
    d["GRADIENT"] = gradient(t["GA"], t["GB"])
    d["GRADIENT_HOVER"] = gradient(t["GAH"], t["GBH"])
    if t["flat"]:
        d["HERO_GRAD"] = t["SURFACE"]
    else:
        d["HERO_GRAD"] = (
            f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {rgba(t['GA'], 0.18)}, stop:0.55 {rgba(t['GB'], 0.16)}, stop:1 {t['BG']})"
        )
    return d


def _write_assets():
    t = theme()
    folder = Path(tempfile.gettempdir()) / "shadowlab_ui" / _current["name"]
    folder.mkdir(parents=True, exist_ok=True)
    muted = t["MUTED"]
    svgs = {
        "chevron.svg": f'<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="{muted}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',
        "check.svg": f'<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="{t["ONACCENT"]}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
        "up.svg": f'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="{muted}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 15 12 9 18 15"/></svg>',
        "down.svg": f'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="{muted}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',
    }
    paths = {}
    for name, body in svgs.items():
        p = folder / name
        p.write_text(body, encoding="utf-8")
        paths[name] = p.as_posix()
    return paths


def build_style():
    d = _derived()
    paths = _write_assets()
    d["CHEVRON"] = paths["chevron.svg"]
    d["CHECK"] = paths["check.svg"]
    d["UP"] = paths["up.svg"]
    d["DOWN"] = paths["down.svg"]
    return re.sub(r"@([A-Z0-9_]+)@", lambda m: str(d[m.group(1)]), STYLE_TEMPLATE)


def set_state(widget, state):
    widget.setProperty("state", state)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def logo_path():
    return ASSETS / ("logo_light.png" if theme()["logo"] == "light" else "logo_dark.png")


def apply_theme(app, name=None):
    from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette

    if name and name in THEMES:
        _current["name"] = name
    if not getattr(app, "_fonts_loaded", False):
        for fname in ("Regular", "Medium", "SemiBold"):
            QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / f"Inter-{fname}.otf"))
        app._fonts_loaded = True
        app.setFont(QFont("Inter", 10))
    app.setStyle("Fusion")
    t = theme()
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(t["BG"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(t["TEXT"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(t["SURFACE2"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["SURFACE"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(t["TEXT"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(t["SURFACE3"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["TEXT"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(t["ACCENT2"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(t["SURFACE3"]))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(t["TEXT"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["DIM"]))
    app.setPalette(pal)
    app.setStyleSheet(build_style())
