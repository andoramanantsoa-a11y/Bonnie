"""Bulle de question au pet (Bonnie par défaut), ouverte au double-clic (guide §3.5).

- Vraie bulle de BD : coins arrondis, pointe vers Bonnie, ombre douce
- Apparition en fondu avec petit rebond, disparition en fondu
- Trois points animés pendant la réflexion
- Réponse en Markdown révélée en « machine à écrire » (clic = tout afficher)
- Entrée : envoyer · Maj+Entrée : nouvelle ligne · Échap : fermer
"""
import math
import time

from PyQt6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QTextBrowser, QVBoxLayout, QWidget,
)

from ui.typewriter import Typewriter

WIDTH = 380                 # largeur de la bulle (hors ombre)
ANSWER_MAX_HEIGHT = 340
SHADOW = 10                 # marge réservée à l'ombre autour de la bulle
TAIL_H = 12                 # hauteur de la pointe
TAIL_W = 22                 # largeur de la base de la pointe
RADIUS = 16
TIP_INTO_PET = 8            # la pointe descend un peu dans la fenêtre du pet (zone transparente au-dessus de la tête)

BG = QColor("#ffffff")
BORDER = QColor("#dcdce6")
ACCENT = QColor("#d97757")

STYLE = """
QLabel { color: #2b2b33; background: transparent; }
QLabel#title { font-weight: 600; }
QLabel#status { color: #6b6b78; }
QLabel#status[error="true"] { color: #c0392b; }
QPlainTextEdit, QTextBrowser {
    background: #f6f6f9; color: #2b2b33;
    border: 1px solid #e6e6ee; border-radius: 10px; padding: 4px;
}
QPushButton {
    background: #ececf2; color: #2b2b33;
    border: none; border-radius: 8px; padding: 6px 12px;
}
QPushButton:hover { background: #e0e0e9; }
QPushButton#primary { background: #d97757; color: white; }
QPushButton#primary:hover { background: #c96a4b; }
QPushButton#primary:disabled { background: #ebbfae; }
QPushButton#close { background: transparent; padding: 2px 6px; }
QPushButton#close:hover { background: #ececf2; }
"""


class TypingDots(QWidget):
    """Trois points qui sautillent, comme dans une messagerie."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(30, 14)
        self._timer = QTimer(self, interval=30)
        self._timer.timeout.connect(self.update)

    def showEvent(self, event):
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        t = time.monotonic()
        for i in range(3):
            phase = (t * 2.2 - i * 0.18) % 1.0
            lift = max(0.0, math.sin(phase * math.pi * 2)) * 4  # saute puis reste posé
            color = QColor(ACCENT)
            color.setAlphaF(0.45 + 0.55 * (lift / 4))
            p.setBrush(color)
            p.drawEllipse(QPointF(5 + i * 10, 9 - lift), 3, 3)


class ClaudePrompt(QWidget):
    submitted = pyqtSignal(str)

    def __init__(self, name: str = "Bonnie", parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setFixedWidth(WIDTH + 2 * SHADOW)

        self.name = name
        self._anchor: QWidget | None = None
        self._raw_answer = ""
        self._lift = 0.0      # décalage vertical pendant l'animation d'apparition
        self._tail_x = self.width() / 2

        # --- Contenu -------------------------------------------------------------
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SHADOW + 14, SHADOW + 10, SHADOW + 14, SHADOW + TAIL_H + 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel(f"Demander à {self.name}")
        title.setObjectName("title")
        close_btn = QPushButton("✕")
        close_btn.setObjectName("close")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.dismiss)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("Pose ta question…  (Entrée pour envoyer, Maj+Entrée pour aller à la ligne)")
        self.input.setFixedHeight(72)
        self.input.installEventFilter(self)
        layout.addWidget(self.input)

        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        self.dots = TypingDots()
        status_row.addWidget(self.status, 1)
        status_row.addWidget(self.dots)
        self.status_box = QWidget()
        self.status_box.setLayout(status_row)
        status_row.setContentsMargins(2, 0, 2, 0)
        self.status_box.hide()
        layout.addWidget(self.status_box)

        self.answer = QTextBrowser()
        self.answer.setOpenExternalLinks(True)
        self.answer.viewport().installEventFilter(self)  # clic = afficher tout de suite
        self.answer.hide()
        layout.addWidget(self.answer)
        self.typewriter = Typewriter(self.answer, self)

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

        # --- Animations ------------------------------------------------------------
        self._appear = QVariantAnimation(self, duration=260)
        self._appear.setStartValue(0.0)
        self._appear.setEndValue(1.0)
        self._appear.setEasingCurve(QEasingCurve.Type.OutBack)  # petit rebond à l'arrivée
        self._appear.valueChanged.connect(self._on_appear_step)

        self._vanish = QVariantAnimation(self, duration=150)
        self._vanish.setStartValue(1.0)
        self._vanish.setEndValue(0.0)
        self._vanish.setEasingCurve(QEasingCurve.Type.InCubic)
        self._vanish.valueChanged.connect(self._on_appear_step)
        self._vanish.finished.connect(self._finish_dismiss)

        self._grow = QVariantAnimation(self, duration=220)
        self._grow.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._grow.valueChanged.connect(self._on_grow_step)
        self._grow.finished.connect(lambda: self.answer.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded))

    # --- Dessin de la bulle -------------------------------------------------------
    def _bubble_path(self) -> QPainterPath:
        body = QRectF(self.rect()).adjusted(SHADOW, SHADOW, -SHADOW, -(SHADOW + TAIL_H))
        tx = max(body.left() + RADIUS + TAIL_W / 2, min(self._tail_x, body.right() - RADIUS - TAIL_W / 2))
        path = QPainterPath()
        path.addRoundedRect(body, RADIUS, RADIUS)
        tail = QPainterPath()
        tail.moveTo(tx - TAIL_W / 2, body.bottom() - 1)
        tail.quadTo(tx - 2, body.bottom() + TAIL_H * 0.4, tx + 1, body.bottom() + TAIL_H)  # pointe légèrement courbée
        tail.quadTo(tx + 3, body.bottom() + TAIL_H * 0.4, tx + TAIL_W / 2, body.bottom() - 1)
        tail.closeSubpath()
        return path.united(tail)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = self._bubble_path()

        # ombre douce : contours de plus en plus larges et transparents
        shadow = path.translated(0, 3)
        for i in range(SHADOW, 0, -2):
            p.setPen(QPen(QColor(20, 20, 40, 7), i * 1.6, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(shadow)

        p.setPen(QPen(BORDER, 1.2))
        p.setBrush(BG)
        p.drawPath(path)

    # --- Ouverture / fermeture / placement ----------------------------------------
    def open_near(self, anchor: QWidget) -> None:
        self._anchor = anchor
        already_open = self.isVisible() and not self._vanish.state() == QVariantAnimation.State.Running
        self._vanish.stop()
        if not already_open:
            self._on_appear_step(0.0)
            self.show()
            self._appear.start()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def dismiss(self) -> None:
        """Fermeture en fondu."""
        if not self.isVisible() or self._vanish.state() == QVariantAnimation.State.Running:
            return
        self.typewriter.skip()
        self._appear.stop()
        self._vanish.start()

    def _finish_dismiss(self) -> None:
        self.hide()
        self.setWindowOpacity(1.0)
        self._lift = 0.0

    def _on_appear_step(self, value) -> None:
        v = float(value)
        self.setWindowOpacity(max(0.0, min(1.0, v)))
        self._lift = (1.0 - v) * 14  # monte de 14 px en apparaissant (léger dépassement avec OutBack)
        self.reposition()

    def reposition(self) -> None:
        self.adjustSize()
        if self._anchor is None:
            return
        a = self._anchor
        area = a.screen().availableGeometry()
        pet_center = a.x() + a.width() / 2
        x = round(pet_center - self.width() / 2)
        x = max(area.left() - SHADOW, min(x, area.right() - self.width() + SHADOW))
        # la pointe (bas de la bulle, hors ombre) vise le haut de la tête
        y = round(a.y() + TIP_INTO_PET - (self.height() - SHADOW) + self._lift)
        y = max(area.top() - SHADOW, y)
        self.move(x, y)
        tail_x = pet_center - x
        if tail_x != self._tail_x:
            self._tail_x = tail_x
            self.update()

    # --- États ------------------------------------------------------------
    def set_busy(self, busy: bool) -> None:
        self.send_btn.setEnabled(not busy)
        self.input.setReadOnly(busy)
        if busy:
            self.typewriter.skip()
            self._set_status(f"{self.name} réfléchit", error=False)
            self.dots.show()
        else:
            self.status_box.hide()
        self.reposition()

    def show_answer(self, text: str) -> None:
        self.set_busy(False)
        self._raw_answer = text
        # met en page tout de suite (texte invisible) ; l'écriture démarre une
        # fois la zone de réponse à sa taille finale
        self.typewriter.start(text, delay_ms=self._grow.duration())

        # hauteur finale connue dès maintenant : la zone s'agrandit en douceur
        self.answer.document().setTextWidth(WIDTH - 50)
        content_h = int(self.answer.document().size().height()) + 14
        target = max(60, min(content_h, ANSWER_MAX_HEIGHT))
        start = self.answer.height() if self.answer.isVisible() else 0
        self.answer.setFixedHeight(start)
        self.answer.show()
        self.copy_btn.show()
        self._grow.stop()
        # pas de barre de défilement pendant que la zone s'agrandit
        self.answer.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._grow.setStartValue(start)
        self._grow.setEndValue(target)
        self._grow.start()

        self.input.selectAll()  # taper directement remplace l'ancienne question

    def show_error(self, message: str) -> None:
        self.set_busy(False)
        self._set_status(message, error=True)
        self.dots.hide()
        self.reposition()

    def _on_grow_step(self, value) -> None:
        self.answer.setFixedHeight(int(value))
        self.reposition()

    def _set_status(self, text: str, error: bool) -> None:
        self.status.setText(text)
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status_box.show()

    # --- Actions ----------------------------------------------------------
    def _submit(self) -> None:
        text = self.input.toPlainText().strip()
        if text and self.send_btn.isEnabled():
            self.submitted.emit(text)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._raw_answer)
        self.copy_btn.setText("Copié ✓")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copier"))

    # --- Clavier / souris ------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:
        if obj is self.input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            ):
                self._submit()
                return True
            if key == Qt.Key.Key_Escape:
                self.dismiss()
                return True
        answer = getattr(self, "answer", None)  # des événements arrivent pendant la construction
        if answer is not None and obj is answer.viewport() and event.type() == QEvent.Type.MouseButtonPress:
            if self.typewriter.running:
                self.typewriter.skip()
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(event)