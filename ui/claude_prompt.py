"""Fenêtre de question au pet (Bonnie par défaut), ouverte au double-clic sur le pet (guide §3.5).

- Entrée : envoyer · Maj+Entrée : nouvelle ligne · Échap : fermer
- La réponse est rendue en Markdown, "Copier" copie le texte brut
- La fenêtre se place au-dessus du pet et reste dans les limites de l'écran
"""
from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

WIDTH = 380
ANSWER_MAX_HEIGHT = 340
GAP_ABOVE_PET = 6

STYLE = """
#card { background: #ffffff; border: 1px solid #d9d9e3; border-radius: 12px; }
QLabel { color: #2b2b33; }
QLabel#title { font-weight: 600; }
QLabel#status { color: #6b6b78; }
QLabel#status[error="true"] { color: #c0392b; }
QPlainTextEdit, QTextBrowser {
    background: #f7f7fa; color: #2b2b33;
    border: 1px solid #e3e3ea; border-radius: 8px; padding: 4px;
}
QPushButton {
    background: #ececf2; color: #2b2b33;
    border: none; border-radius: 6px; padding: 6px 12px;
}
QPushButton:hover { background: #e0e0e9; }
QPushButton#primary { background: #d97757; color: white; }
QPushButton#primary:hover { background: #c96a4b; }
QPushButton#primary:disabled { background: #ebbfae; }
QPushButton#close { background: transparent; padding: 2px 6px; }
QPushButton#close:hover { background: #ececf2; }
"""


class ClaudePrompt(QWidget):
    submitted = pyqtSignal(str)

    def __init__(self, name: str = "Bonnie", parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setFixedWidth(WIDTH)

        self.name = name
        self._anchor: QWidget | None = None
        self._raw_answer = ""
        self._dots = 0
        self._dots_timer = QTimer(self)
        self._dots_timer.timeout.connect(self._tick_dots)

        # --- Carte ---------------------------------------------------------
        card = QFrame(self)
        card.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(8)

        # En-tête
        header = QHBoxLayout()
        title = QLabel(f"Demander à {self.name}")
        title.setObjectName("title")
        close_btn = QPushButton("✕")
        close_btn.setObjectName("close")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.hide)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        # Saisie
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("Pose ta question…  (Entrée pour envoyer, Maj+Entrée pour aller à la ligne)")
        self.input.setFixedHeight(72)
        self.input.installEventFilter(self)
        layout.addWidget(self.input)

        # Statut (réflexion / erreur)
        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        self.status.hide()
        layout.addWidget(self.status)

        # Réponse
        self.answer = QTextBrowser()
        self.answer.setOpenExternalLinks(True)
        self.answer.hide()
        layout.addWidget(self.answer)

        # Boutons
        buttons = QHBoxLayout()
        self.copy_btn = QPushButton("Copier")
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy)
        self.copy_btn.hide()
        self.send_btn = QPushButton("Envoyer")
        self.send_btn.setObjectName("primary")
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._submit)
        buttons.addWidget(self.copy_btn)
        buttons.addStretch()
        buttons.addWidget(self.send_btn)
        layout.addLayout(buttons)

    # --- Ouverture / placement ------------------------------------------
    def open_near(self, anchor: QWidget) -> None:
        self._anchor = anchor
        self.reposition()
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def reposition(self) -> None:
        self.adjustSize()
        if self._anchor is None:
            return
        a = self._anchor
        area = a.screen().availableGeometry()
        x = a.x() + a.width() // 2 - self.width() // 2
        y = a.y() - self.height() - GAP_ABOVE_PET
        x = max(area.left(), min(x, area.right() - self.width()))
        y = max(area.top(), y)
        self.move(x, y)

    # --- États ------------------------------------------------------------
    def set_busy(self, busy: bool) -> None:
        self.send_btn.setEnabled(not busy)
        self.input.setReadOnly(busy)
        if busy:
            self._dots = 0
            self._set_status(f"{self.name} réfléchit", error=False)
            self._dots_timer.start(400)
        else:
            self._dots_timer.stop()
            self.status.hide()
        self.reposition()

    def show_answer(self, text: str) -> None:
        self.set_busy(False)
        self._raw_answer = text
        self.answer.setMarkdown(text)
        self.answer.show()
        self.copy_btn.show()

        # Hauteur adaptée au contenu, plafonnée (au-delà : barre de défilement)
        self.answer.document().setTextWidth(WIDTH - 50)
        content_h = int(self.answer.document().size().height()) + 14
        self.answer.setFixedHeight(max(60, min(content_h, ANSWER_MAX_HEIGHT)))

        self.input.selectAll()  # taper directement remplace l'ancienne question
        self.reposition()

    def show_error(self, message: str) -> None:
        self.set_busy(False)
        self._set_status(message, error=True)
        self.reposition()

    def _set_status(self, text: str, error: bool) -> None:
        self.status.setText(text)
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.show()

    def _tick_dots(self) -> None:
        self._dots = (self._dots + 1) % 4
        self.status.setText(f"{self.name} réfléchit" + "." * self._dots)

    # --- Actions ----------------------------------------------------------
    def _submit(self) -> None:
        text = self.input.toPlainText().strip()
        if text and self.send_btn.isEnabled():
            self.submitted.emit(text)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._raw_answer)
        self.copy_btn.setText("Copié ✓")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copier"))

    # --- Clavier ----------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:
        if obj is self.input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            ):
                self._submit()
                return True
            if key == Qt.Key.Key_Escape:
                self.hide()
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)