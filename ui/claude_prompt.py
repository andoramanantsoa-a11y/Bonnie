"""Champ de saisie Claude au double-clic (guide §3.5)."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QPushButton, QTextEdit, QVBoxLayout, QWidget


class ClaudePrompt(QWidget):
    submitted = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.input = QTextEdit()
        self.input.setPlaceholderText("Demande quelque chose à Claude…")
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.hide()

        send = QPushButton("Envoyer")
        send.clicked.connect(self._submit)
        copy = QPushButton("Copier")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.output.toPlainText()))

        layout = QVBoxLayout(self)
        for w in (self.input, send, self.output, copy):
            layout.addWidget(w)
        self.resize(320, 240)

    def _submit(self) -> None:
        text = self.input.toPlainText().strip()
        if text:
            self.submitted.emit(text)

    def show_answer(self, text: str) -> None:
        self.output.setPlainText(text)
        self.output.show()
