"""Mini-lecteur Spotify au survol du pet (guide §3.4).

- Apparaît au-dessus du pet quand la souris le survole
- Reste ouvert tant que la souris est sur le pet OU sur le lecteur
  (petit délai pour franchir l'espace entre les deux)
- Ne vole pas le focus clavier à la fenêtre active
- La barre de progression avance toute seule entre deux mises à jour Spotify
"""
import time

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFontMetrics, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QVBoxLayout, QWidget,
)

WIDTH = 300
COVER = 56
GAP_ABOVE_PET = 6
HIDE_DELAY_MS = 400
ERROR_VISIBLE_MS = 5000

STYLE = """
#card { background: #ffffff; border: 1px solid #d9d9e3; border-radius: 12px; }
QLabel { color: #2b2b33; }
QLabel#title { font-weight: 600; }
QLabel#artist { color: #6b6b78; }
QLabel#cover { background: #ececf2; border-radius: 6px; color: #9a9aa8; font-size: 22px; }
QLabel#error { color: #c0392b; }
QProgressBar { background: #ececf2; border: none; border-radius: 2px; max-height: 4px; }
QProgressBar::chunk { background: #1db954; border-radius: 2px; }
QPushButton {
    background: transparent; color: #2b2b33; border: none;
    border-radius: 14px; font-size: 15px; min-width: 28px; min-height: 28px;
}
QPushButton:hover { background: #ececf2; }
QPushButton#play { background: #1db954; color: white; }
QPushButton#play:hover { background: #1aa34a; }
"""


class SpotifyOverlay(QWidget):
    previous_clicked = pyqtSignal()
    toggle_clicked = pyqtSignal()
    next_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet(STYLE)
        self.setFixedWidth(WIDTH)

        self._anchor: QWidget | None = None
        self._info: dict = {}
        self._info_time = 0.0
        self._cover_url = ""

        self._hide_timer = QTimer(self, singleShot=True, interval=HIDE_DELAY_MS)
        self._hide_timer.timeout.connect(self.hide)
        self._progress_timer = QTimer(self, interval=500)
        self._progress_timer.timeout.connect(self._update_progress)
        self._error_timer = QTimer(self, singleShot=True, interval=ERROR_VISIBLE_MS)

        # --- Carte -----------------------------------------------------------
        card = QFrame(self)
        card.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)

        row = QHBoxLayout(card)
        row.setContentsMargins(10, 10, 10, 10)
        row.setSpacing(10)

        self.cover = QLabel("♪")
        self.cover.setObjectName("cover")
        self.cover.setFixedSize(COVER, COVER)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.cover, alignment=Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(4)
        self.title = QLabel()
        self.title.setObjectName("title")
        self.artist = QLabel()
        self.artist.setObjectName("artist")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        col.addWidget(self.title)
        col.addWidget(self.artist)
        col.addWidget(self.progress)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.prev_btn = self._button("⏮", self.previous_clicked)
        self.play_btn = self._button("▶", self.toggle_clicked, "play")
        self.next_btn = self._button("⏭", self.next_clicked)
        buttons.addStretch()
        for b in (self.prev_btn, self.play_btn, self.next_btn):
            buttons.addWidget(b)
        buttons.addStretch()
        col.addLayout(buttons)

        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        self.error.hide()
        self._error_timer.timeout.connect(self._hide_error)
        col.addWidget(self.error)

        row.addLayout(col, 1)
        self.update_playback({})

    def _button(self, text: str, signal, name: str = "") -> QPushButton:
        btn = QPushButton(text)
        if name:
            btn.setObjectName(name)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.clicked.connect(signal.emit)
        return btn

    # --- Ouverture / fermeture --------------------------------------------
    def open_near(self, anchor: QWidget) -> None:
        self._anchor = anchor
        self.cancel_hide()
        self.reposition()
        self.show()
        self.raise_()

    def request_hide(self) -> None:
        self._hide_timer.start()

    def cancel_hide(self) -> None:
        self._hide_timer.stop()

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

    def enterEvent(self, event) -> None:
        self.cancel_hide()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.request_hide()
        super().leaveEvent(event)

    def showEvent(self, event) -> None:
        self._progress_timer.start()
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        self._progress_timer.stop()
        super().hideEvent(event)

    # --- Données ------------------------------------------------------------
    def update_playback(self, info: dict) -> None:
        self._info = info
        self._info_time = time.monotonic()
        has_track = bool(info.get("title"))

        self._set_elided(self.title, info.get("title") or "Rien en lecture")
        self._set_elided(self.artist, info.get("artist") or "Lance une musique sur Spotify")
        self.play_btn.setText("⏸" if info.get("is_playing") else "▶")
        self.progress.setVisible(has_track)
        if not has_track:
            self._set_placeholder_cover()
        self._update_progress()

    def set_cover(self, url: str, data: bytes) -> None:
        pix = QPixmap()
        if url != self._info.get("cover_url") or not pix.loadFromData(data):
            return
        self._cover_url = url
        self.cover.setPixmap(pix.scaled(
            COVER, COVER, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        ))

    def show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()
        self._error_timer.start()
        if self.isVisible():
            self.reposition()

    # --- Interne --------------------------------------------------------------
    def _hide_error(self) -> None:
        self.error.hide()
        if self.isVisible():
            self.reposition()

    def _set_placeholder_cover(self) -> None:
        self._cover_url = ""
        self.cover.setPixmap(QPixmap())
        self.cover.setText("♪")

    def _set_elided(self, label: QLabel, text: str) -> None:
        available = WIDTH - COVER - 40
        label.setText(QFontMetrics(label.font()).elidedText(text, Qt.TextElideMode.ElideRight, available))
        label.setToolTip(text)

    def _update_progress(self) -> None:
        duration = self._info.get("duration_ms") or 0
        if not duration:
            self.progress.setValue(0)
            return
        progress = self._info.get("progress_ms") or 0
        if self._info.get("is_playing"):  # interpolation entre deux polls
            progress += (time.monotonic() - self._info_time) * 1000
        self.progress.setValue(int(min(progress / duration, 1.0) * 1000))