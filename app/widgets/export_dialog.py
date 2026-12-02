from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app import icons
from app.widgets.common import icon_button, label
from pipeline.export import available_files, export_files
from pipeline.generator import safe_name


class ChoiceCard(QFrame):
    def __init__(self, icon_name, title, subtitle, primary=False):
        super().__init__()
        self.setObjectName("cardRaised")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)
        ic = QLabel()
        icons.bind_label(ic, icon_name, "accent", 22)
        lay.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(title, "h2"))
        self.sub = label(subtitle, "dim", True)
        col.addWidget(self.sub)
        lay.addLayout(col, 1)
        self.btn = QPushButton("Export here")
        self.btn.setObjectName("accent" if primary else "ghost")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.btn)


class ExportDialog(QDialog):
    def __init__(self, settings, result, project_name, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.result = result
        self.project_name = project_name
        self.dest = None
        self.exported = []
        self.setWindowTitle("Export")
        self.resize(560, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(12)
        lay.addWidget(label("Export your project", "title"))
        lay.addWidget(label("Choose what to export, then where to put it.", "subtitle"))
        self.checks = {}
        for key, name, path in available_files(result):
            cb = QCheckBox(f"{name}   -   {Path(path).name}")
            cb.setChecked(True)
            self.checks[key] = cb
            lay.addWidget(cb)
        self.zip = QCheckBox("Also create a ZIP of the whole project")
        lay.addWidget(self.zip)
        self.open_after = QCheckBox("Open the folder when finished")
        self.open_after.setChecked(True)
        lay.addWidget(self.open_after)
        lay.addSpacing(6)
        default_dir = settings.exports_dir / safe_name(project_name)
        self.default_card = ChoiceCard("folder", "Default folder", str(default_dir), True)
        self.default_card.btn.setText("Use default")
        self.default_card.btn.clicked.connect(lambda: self.do_export(default_dir))
        lay.addWidget(self.default_card)
        self.other_card = ChoiceCard("upload", "Choose another folder", "Pick any folder on this computer", False)
        self.other_card.btn.setText("Browse...")
        self.other_card.btn.clicked.connect(self.choose_other)
        lay.addWidget(self.other_card)
        last = settings.get("last_export_dir")
        if last and Path(last).exists():
            self.last_card = ChoiceCard("folder", "Last used folder", last, False)
            self.last_card.btn.setText("Use last")
            self.last_card.btn.clicked.connect(lambda: self.do_export(Path(last)))
            lay.addWidget(self.last_card)
        lay.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        lay.addLayout(row)

    def choose_other(self):
        start = self.settings.get("last_export_dir") or str(self.settings.exports_dir)
        d = QFileDialog.getExistingDirectory(self, "Export to folder", start)
        if d:
            self.settings.set("last_export_dir", d)
            self.settings.save()
            self.do_export(Path(d))

    def do_export(self, dest):
        keys = [k for k, cb in self.checks.items() if cb.isChecked()]
        if not keys and not self.zip.isChecked():
            return
        self.dest, self.exported = export_files(self.result, dest, keys, self.zip.isChecked(), self.project_name)
        self.accept()
