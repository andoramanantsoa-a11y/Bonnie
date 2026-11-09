"""Fenêtre principale du pet — Étape 1 : Moteur UI (guide §3.1)."""
import random

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QMouseEvent, QPainter
from PyQt6.QtWidgets import QWidget

from pet.animation import SpriteAnimator
from pet.physics import Physics
from pet.states import PetState


class PetWindow(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.state = PetState.FALLING
        self.facing_left = False
        self._walk_ticks = 0
        self._drag_offset: QPoint | None = None

        self.animator = SpriteAnimator(settings.sprites_dir / settings.character, settings.scale)

        # Fenêtre sans bordure, toujours au premier plan, absente de la barre des tâches
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(self.animator.width, self.animator.height)

        self.physics = Physics(self, gravity=settings.gravity,
                               foot_offset=self.animator.foot_offset)

        # Boucle de jeu (~60 FPS)
        self.frame_ms = 1000 / settings.fps
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(int(self.frame_ms))

    # --- Boucle ---------------------------------------------------------
    def tick(self) -> None:
        self._wander()
        if self.state != PetState.DRAGGED:
            self.state = self.physics.step(self.state)
        if self.physics.vx:
            self.facing_left = self.physics.vx < 0

        self.animator.play_state(self.state.name)
        self.animator.update(self.frame_ms)
        self.update()

    def _wander(self) -> None:
        """Comportement simple : alterne repos et petites balades."""
        if self.state == PetState.IDLE and random.random() < 1 / 240:
            self.state = PetState.WALKING
            self._walk_ticks = random.randint(60, 240)
            self.physics.vx = random.choice((-1, 1)) * self.settings.walk_speed
        elif self.state == PetState.WALKING:
            self._walk_ticks -= 1
            if self._walk_ticks <= 0:
                self.state = PetState.IDLE
                self.physics.vx = 0

    # --- Rendu ----------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.animator.pixmap(self.facing_left))
        # TODO : accessoires superposés (casque Spotify, enveloppe Gmail)

    # --- Drag & Drop ----------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            self.state = PetState.DRAGGED
            self.physics.reset_velocity()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            self.state = PetState.FALLING

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # TODO Étape 6 : ouvrir ui.claude_prompt.ClaudePrompt au-dessus du pet
        pass

    # --- Slots pour les workers -----------------------------------------
    def on_asana_tasks(self, tasks: list) -> None:
        # TODO Étape 4 : passer en Mood.STRESSED si tâches en retard
        pass
