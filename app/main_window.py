from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget

from app import branding, icons, theme
from app.notify import Notifier
from app.pages.home import HomePage
from app.pages.model_library import ModelLibraryPage
from app.pages.settings_page import SettingsPage
from app.pages.studio import StudioPage
from app.pages.voice_library import VoiceLibraryPage
from app.widgets.common import fade_in, refresh_glows
from app.widgets.quick_transcribe import QuickTranscribe
from app.widgets.sidebar import Sidebar
from app.widgets.star_prompt import StarPrompt
from audio.chunker import format_duration
from system.sysinfo import fmt_bytes, gpu_info, ram_info


class MainWindow(QMainWindow):
    def __init__(self, settings, catalog):
        super().__init__()
        self.settings = settings
        self.catalog = catalog
        self.quick = None
        self.setWindowTitle(f"{branding.APP_NAME}  -  {branding.TAGLINE}")
        if branding.ICON.exists():
            self.setWindowIcon(QIcon(str(branding.ICON)))
        self.setMinimumSize(1100, 680)
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen:
            self.resize(min(1360, screen.width() - 40), min(900, screen.height() - 50))
        else:
            self.resize(1360, 900)
        root = QWidget()
        root.setObjectName("root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.sidebar = Sidebar(bool(settings.get("sidebar_collapsed")))
        self.stack = QStackedWidget()
        self.home = HomePage(settings, catalog)
        self.studio = StudioPage(settings, catalog)
        self.models = ModelLibraryPage(settings, catalog)
        self.voices = VoiceLibraryPage(settings, catalog)
        self.settings_page = SettingsPage(settings)
        for page in (self.home, self.studio, self.models, self.voices, self.settings_page):
            wrapper = QWidget()
            wl = QVBoxLayout(wrapper)
            wl.setContentsMargins(28, 24, 28, 22)
            wl.addWidget(page)
            self.stack.addWidget(wrapper)
        lay.addWidget(self.sidebar)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.sys_label = QLabel("")
        self.statusBar().addPermanentWidget(self.sys_label)

        self.sidebar.page_changed.connect(self.go)
        self.sidebar.nav.setCurrentRow(0)
        self.sidebar.quick_requested.connect(self.open_quick)
        self.sidebar.theme_toggle_requested.connect(self.toggle_theme)
        self.sidebar.collapsed_changed.connect(self.on_collapsed)
        self.home.navigate.connect(self.sidebar.nav.setCurrentRow)
        self.home.quick_requested.connect(self.open_quick)
        self.home.open_project.connect(self.load_project)
        self.studio.open_models_requested.connect(lambda: self.sidebar.nav.setCurrentRow(2))
        self.studio.quick_transcribe_requested.connect(self.open_quick)
        self.settings_page.theme_requested.connect(self.change_theme)

        self.star = StarPrompt(root)
        self.star.star_clicked.connect(lambda: branding.mark_done(self.settings))
        self.star.never_clicked.connect(lambda: branding.mark_done(self.settings))
        self.settings_page.star_requested.connect(lambda: branding.mark_done(self.settings))
        self.studio.generation_succeeded.connect(self.on_generation_succeeded)
        self.studio.generation_failed.connect(lambda msg: self.notifier.notify("Generation failed", msg[:120]))
        self.models.status_changed.connect(self.studio.refresh_models)
        self.models.model_ready.connect(lambda name: self.notifier.notify("Model ready", f"{name} is ready to use"))
        self.voices.changed.connect(self.studio.refresh_voices)

        self.notifier = Notifier(settings, self)
        self.notifier.clicked.connect(self.bring_to_front)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_sysinfo)
        self.timer.start(3000)
        self.update_sysinfo()
        self._first_shown = False

    def showEvent(self, event):
        super().showEvent(event)
        if not self._first_shown:
            self._first_shown = True
            if branding.should_show_first_launch(self.settings):
                QTimer.singleShot(1800, self.first_launch_star)

    def first_launch_star(self):
        self.settings.set("first_run_done", True)
        self.settings.save()
        if self.studio.busy() or self.models.any_busy():
            return
        branding.record_shown(self.settings)
        self.star.present()

    def bring_to_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def go(self, row):
        self.stack.setCurrentIndex(row)
        fade_in(self.stack.currentWidget())
        if row == 0:
            self.home.refresh()
        elif row == 1:
            self.studio.refresh_models()
        elif row == 2:
            self.models.refresh_all()
        elif row == 4:
            self.settings_page.refresh_swatches()
        self.update_sysinfo()

    def on_collapsed(self, collapsed):
        self.settings.set("sidebar_collapsed", collapsed)
        self.settings.save()

    def change_theme(self, name):
        app = QApplication.instance()
        theme.apply_theme(app, name)
        self.settings.set("theme", name)
        if theme.is_dark():
            self.settings.set("last_dark_theme", name)
        self.settings.save()
        icons.refresh_all()
        refresh_glows()
        self.sidebar.refresh_theme()
        self.settings_page.refresh_swatches()
        self.studio.wave.update()
        self.studio.ring.update()
        for anim in (self.studio.play_anim, self.studio.test_anim):
            anim.refresh()
        self.update_sysinfo()

    def toggle_theme(self):
        if theme.is_dark():
            self.change_theme("pearl")
        else:
            last = self.settings.get("last_dark_theme")
            self.change_theme(last if last in theme.THEMES and theme.THEMES[last]["dark"] else "shadow_violet")

    def open_quick(self):
        if self.quick is None or not self.quick.isVisible():
            self.quick = QuickTranscribe(self.settings, self.catalog, self)
        self.quick.show()
        self.quick.raise_()
        self.quick.activateWindow()

    def load_project(self, folder):
        self.studio.load_project(folder)
        self.sidebar.nav.setCurrentRow(1)

    def on_generation_succeeded(self, result):
        self.notifier.notify("Your voiceover is ready", f"{self.studio.project.text() or 'Project'}  -  {format_duration(result['duration'])}")
        branding.record_success(self.settings)
        if branding.should_show_star_prompt(self.settings):
            QTimer.singleShot(4000, self.maybe_show_star)

    def maybe_show_star(self):
        if self.studio.busy() or self.models.any_busy():
            return
        if not branding.should_show_star_prompt(self.settings):
            return
        branding.record_shown(self.settings)
        self.star.present()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "star"):
            self.star.reposition()

    def update_sysinfo(self):
        if not hasattr(self, "sys_label"):
            return
        ram = ram_info()
        text = f"RAM {fmt_bytes(ram['available'])} free"
        if self.settings.get("device") == "cpu":
            self.sidebar.set_compute("CPU mode", "paused")
        else:
            gpu = gpu_info()
            if gpu:
                text += f"    GPU {gpu['name']}  VRAM {fmt_bytes(gpu['free'])} free of {fmt_bytes(gpu['total'])}"
                self.sidebar.set_compute("GPU ready", "ready")
            else:
                self.sidebar.set_compute("CPU (no GPU found)", "paused")
        self.sys_label.setText(text)

    def closeEvent(self, event):
        busy = self.studio.busy() or self.models.any_busy()
        if busy:
            r = QMessageBox.question(self, "Quit", "Work is still running. Stop it and quit?")
            if r != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.timer.stop()
        self.studio.shutdown()
        self.models.shutdown()
        if self.quick is not None:
            self.quick.close()
        if self.notifier.tray is not None:
            self.notifier.tray.hide()
        event.accept()
