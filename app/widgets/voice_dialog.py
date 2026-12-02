from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout


class VoiceDialog(QDialog):
    def __init__(self, catalog, name="", models=None, ref_text="", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Voice profile")
        self.resize(540, 480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 18)
        lay.setSpacing(12)
        head = QLabel("Name this voice")
        head.setObjectName("h2")
        lay.addWidget(head)
        form = QFormLayout()
        self.name = QLineEdit(name)
        form.addRow("Name", self.name)
        lay.addLayout(form)
        lay.addWidget(QLabel("Use this voice with (cloning models):"))
        self.checks = {}
        for m in catalog.values():
            if m.kind == "tts" and m.supports_cloning:
                cb = QCheckBox(f"{m.name}  -  {m.language_label}")
                cb.setChecked(models is None or m.id in models)
                self.checks[m.id] = cb
                lay.addWidget(cb)
        hint = QLabel("A voice made for one model is not assumed to work on another. Use a clean recording of 5 to 15 seconds with no background noise. Chatterbox-Turbo needs more than 5 seconds.")
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        lay.addWidget(QLabel("What is said in the recording (optional, improves Qwen3-TTS similarity):"))
        self.ref_text = QPlainTextEdit(ref_text)
        self.ref_text.setMaximumHeight(110)
        lay.addWidget(self.ref_text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def values(self):
        return self.name.text().strip(), [k for k, cb in self.checks.items() if cb.isChecked()], self.ref_text.toPlainText().strip()
