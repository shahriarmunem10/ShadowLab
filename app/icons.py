import weakref

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from app import theme

PATHS = {
    "home": '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "studio": '<line x1="4" y1="9" x2="4" y2="15"/><line x1="8" y1="5" x2="8" y2="19"/><line x1="12" y1="3" x2="12" y2="21"/><line x1="16" y1="7" x2="16" y2="17"/><line x1="20" y1="10" x2="20" y2="14"/>',
    "models": '<polygon points="12 2 3 7 12 12 21 7 12 2"/><polyline points="3 12 12 17 21 12"/><polyline points="3 17 12 22 21 17"/>',
    "mic": '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><line x1="12" y1="18" x2="12" y2="22"/><line x1="8" y1="22" x2="16" y2="22"/>',
    "settings": '<line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/><circle cx="9" cy="6" r="2.6"/><circle cx="15" cy="12" r="2.6"/><circle cx="7" cy="18" r="2.6"/>',
    "transcribe": '<rect x="3" y="5" width="18" height="14" rx="3"/><line x1="7" y1="11" x2="11" y2="11"/><line x1="13" y1="11" x2="17" y2="11"/><line x1="7" y1="15" x2="14" y2="15"/>',
    "compare": '<rect x="3" y="4" width="7" height="16" rx="2"/><rect x="14" y="4" width="7" height="16" rx="2"/>',
    "play": '<polygon points="7 4 20 12 7 20"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
    "star": '<polygon points="12 2 15.1 8.6 22 9.3 16.9 14 18.2 21 12 17.6 5.8 21 7.1 14 2 9.3 8.9 8.6 12 2"/>',
    "plus": '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
    "trash": '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/>',
    "folder": '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "x": '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
    "cpu": '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4"/>',
    "bolt": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "text": '<polyline points="4 7 4 4 20 4 20 7"/><line x1="9" y1="20" x2="15" y2="20"/><line x1="12" y1="4" x2="12" y2="20"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    "github": '<path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.9a3.4 3.4 0 0 0-.9-2.6c3.1-.3 6.4-1.5 6.4-7a5.4 5.4 0 0 0-1.5-3.8 5 5 0 0 0-.1-3.7s-1.2-.4-3.9 1.4a13.4 13.4 0 0 0-7 0C6.3 1.9 5.1 2.3 5.1 2.3a5 5 0 0 0-.1 3.7A5.4 5.4 0 0 0 3.5 9.8c0 5.4 3.3 6.6 6.4 7a3.4 3.4 0 0 0-.9 2.6V22"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "sun": '<circle cx="12" cy="12" r="4.5"/><line x1="12" y1="1.5" x2="12" y2="4"/><line x1="12" y1="20" x2="12" y2="22.5"/><line x1="4.2" y1="4.2" x2="6" y2="6"/><line x1="18" y1="18" x2="19.8" y2="19.8"/><line x1="1.5" y1="12" x2="4" y2="12"/><line x1="20" y1="12" x2="22.5" y2="12"/><line x1="4.2" y1="19.8" x2="6" y2="18"/><line x1="18" y1="6" x2="19.8" y2="4.2"/>',
    "chevron_left": '<polyline points="15 18 9 12 15 6"/>',
    "chevron_right": '<polyline points="9 18 15 12 9 6"/>',
    "palette": '<circle cx="12" cy="12" r="9"/><circle cx="8.5" cy="10" r="1.2"/><circle cx="12" cy="7.5" r="1.2"/><circle cx="15.5" cy="10" r="1.2"/>',
    "bell": '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
    "list": '<line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>',
}

ROLES = {"text": "TEXT", "muted": "MUTED", "dim": "DIM", "accent": "ACCENT", "accent2": "ACCENT2", "onaccent": "ONACCENT", "good": "GOOD", "warn": "WARN", "bad": "BAD"}

_cache = {}
_registry = []
_strong = []


def resolve(color):
    token = ROLES.get(color)
    return theme.c(token) if token else color


def _svg(name, color, stroke=2.0, fill="none"):
    body = PATHS[name]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{fill}" stroke="{color}" '
        f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )


def pixmap(name, color="text", size=22, stroke=2.0, fill="none"):
    col = resolve(color)
    fil = resolve(fill) if fill != "none" else "none"
    key = (name, col, size, stroke, fil)
    if key in _cache:
        return _cache[key]
    renderer = QSvgRenderer(QByteArray(_svg(name, col, stroke, fil).encode("utf-8")))
    scale = 2
    img = QImage(size * scale, size * scale, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    renderer.render(p)
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(scale)
    _cache[key] = pm
    return pm


def icon(name, color="text", size=22, stroke=2.0, fill="none"):
    ic = QIcon()
    ic.addPixmap(pixmap(name, color, size, stroke, fill), QIcon.Mode.Normal)
    ic.addPixmap(pixmap(name, "dim", size, stroke, fill), QIcon.Mode.Disabled)
    return ic


def nav_icon(name):
    ic = QIcon()
    ic.addPixmap(pixmap(name, "muted", 22), QIcon.Mode.Normal, QIcon.State.Off)
    ic.addPixmap(pixmap(name, "accent", 22), QIcon.Mode.Selected, QIcon.State.Off)
    ic.addPixmap(pixmap(name, "accent", 22), QIcon.Mode.Normal, QIcon.State.On)
    return ic


def _track(widget, fn):
    _registry.append((weakref.ref(widget), fn))
    fn(widget)


def bind_label(label, name, color="accent", size=22, stroke=2.0, fill="none"):
    _track(label, lambda w: w.setPixmap(pixmap(name, color, size, stroke, fill)))


def bind_button(button, name, color="text", size=18):
    _track(button, lambda w: w.setIcon(icon(name, color, size)))


def bind_nav_item(item, name):
    item.setIcon(nav_icon(name))
    _strong.append((item, name))


def refresh_all():
    alive = []
    for ref, fn in _registry:
        w = ref()
        if w is not None:
            try:
                fn(w)
                alive.append((ref, fn))
            except RuntimeError:
                pass
    _registry[:] = alive
    for item, name in _strong:
        item.setIcon(nav_icon(name))
