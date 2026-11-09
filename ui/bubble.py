"""Bulle de dialogue générique (alertes Asana, réponses Claude, facteur Gmail)."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget


class Bubble(QWidget):
    def __init__(self, text: str = "", parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setStyleSheet(
            "background: white; color: #222; border-radius: 10px; padding: 8px;"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)

    def show_above(self, pet: QWidget, text: str) -> None:
        self.label.setText(text)
        self.adjustSize()
        self.move(pet.x() + pet.width() // 2 - self.width() // 2, pet.y() - self.height() - 6)
        self.show()
