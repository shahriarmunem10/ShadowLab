import os

from PySide6.QtCore import QObject, QUrl, Signal

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    AVAILABLE = os.environ.get("LVS_NO_AUDIO") != "1"
except Exception:
    AVAILABLE = False


class AudioPlayer(QObject):
    position_changed = Signal(int)
    duration_changed = Signal(int)
    state_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.player = None
        self.output = None
        self.source = None
        self._pending_pos = 0
        if AVAILABLE:
            try:
                self.player = QMediaPlayer(self)
                self.output = QAudioOutput(self)
                self.player.setAudioOutput(self.output)
                self.player.mediaStatusChanged.connect(self._on_status)
                self.player.positionChanged.connect(self.position_changed.emit)
                self.player.durationChanged.connect(self.duration_changed.emit)
                self.player.playbackStateChanged.connect(lambda s: self.state_changed.emit(s == QMediaPlayer.PlaybackState.PlayingState))
            except Exception:
                self.player = None

    def _on_status(self, status):
        if self.player is None:
            return
        try:
            if status == QMediaPlayer.MediaStatus.LoadedMedia and self._pending_pos:
                self.player.setPosition(self._pending_pos)
                self._pending_pos = 0
        except Exception:
            pass

    def play(self, path, start_ms=0):
        if self.player is None:
            return False
        path = str(path)
        if self.source != path:
            self.player.stop()
            self._pending_pos = int(start_ms)
            self.source = path
            self.player.setSource(QUrl.fromLocalFile(path))
        elif start_ms:
            self.player.setPosition(int(start_ms))
        self.player.play()
        return True

    def toggle(self):
        if self.player is None:
            return
        if self.is_playing():
            self.player.pause()
        else:
            self.player.play()

    def seek(self, ms):
        if self.player is not None:
            self.player.setPosition(int(ms))

    def stop(self):
        if self.player is not None:
            self.player.stop()

    def is_playing(self):
        return self.player is not None and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
