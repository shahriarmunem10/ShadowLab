from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from app import branding


class Notifier(QObject):
    clicked = Signal()

    def __init__(self, settings, window):
        super().__init__(window)
        self.settings = settings
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(QIcon(str(branding.ICON)), window)
            self.tray.setToolTip(branding.APP_NAME)
            menu = QMenu()
            menu.addAction("Show ShadowLab", self.clicked.emit)
            menu.addAction("Quit", QApplication.quit)
            self.tray.setContextMenu(menu)
            self.tray.messageClicked.connect(self.clicked.emit)
            self.tray.activated.connect(lambda reason: self.clicked.emit() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
            self.tray.show()
            self._menu = menu

    def notify(self, title, message):
        if not self.settings.get("notify"):
            return
        if self.tray is not None:
            self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 8000)
        if self.settings.get("notify_sound"):
            QApplication.beep()
