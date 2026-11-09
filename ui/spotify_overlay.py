"""Mini-lecteur Spotify au survol (guide §3.4)."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class SpotifyOverlay(QWidget):
    toggle_play = pyqtSignal()
    next_track = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.title = QLabel("—")
        self.play_btn = QPushButton("⏯")
        self.next_btn = QPushButton("⏭")
        self.play_btn.clicked.connect(self.toggle_play)
        self.next_btn.clicked.connect(self.next_track)

        layout = QHBoxLayout(self)
        for w in (self.title, self.play_btn, self.next_btn):
            layout.addWidget(w)

    def update_playback(self, info: dict) -> None:
        self.title.setText(f"{info['title']} — {info['artist']}" if info["title"] else "—")
