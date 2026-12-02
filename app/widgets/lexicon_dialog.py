from PySide6.QtWidgets import QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout

from textnorm.normalizer import load_lexicon, save_lexicon


class LexiconDialog(QDialog):
    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path
        self.setWindowTitle("Pronunciation dictionary")
        self.resize(560, 520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 18)
        lay.setSpacing(12)
        head = QLabel("Pronunciation dictionary")
        head.setObjectName("h2")
        lay.addWidget(head)
        hint = QLabel("Tell the voice how to say a word. Write the word on the left and how it should sound on the right, for example NASA = Nah-suh. Single words only, capital letters are ignored. This applies to the spoken audio, the subtitles keep your original spelling.")
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Word", "Say it as"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        add = QPushButton("Add word")
        rem = QPushButton("Remove selected")
        save = QPushButton("Save")
        save.setObjectName("primary")
        row.addWidget(add)
        row.addWidget(rem)
        row.addStretch(1)
        row.addWidget(save)
        lay.addLayout(row)
        add.clicked.connect(lambda: self._add("", ""))
        rem.clicked.connect(self._remove)
        save.clicked.connect(self._save)
        for k, v in load_lexicon(path).items():
            self._add(k, v)

    def _add(self, a, b):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(a))
        self.table.setItem(r, 1, QTableWidgetItem(b))

    def _remove(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)

    def _save(self):
        data = {}
        for r in range(self.table.rowCount()):
            a = (self.table.item(r, 0).text() if self.table.item(r, 0) else "").strip()
            b = (self.table.item(r, 1).text() if self.table.item(r, 1) else "").strip()
            if a and b and " " not in a:
                data[a.lower()] = b
        save_lexicon(self.path, data)
        self.accept()
