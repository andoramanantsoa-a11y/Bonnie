"""Fenêtre principale du pet — Étape 1 : Moteur UI (guide §3.1)."""
import random
import time
from collections import deque

from PyQt6.QtCore import QPoint, QPointF, Qt, QTimer
from PyQt6.QtGui import QMouseEvent, QPainter
from PyQt6.QtWidgets import QWidget

from pet.animation import SpriteAnimator
from pet.physics import Physics
from pet.states import PetState
from services.claude_client import ClaudeClient
from ui.claude_prompt import ClaudePrompt


class PetWindow(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.state = PetState.FALLING
        self.facing_left = False
        self._walk_ticks = 0
        self._drag_offset: QPoint | None = None
        # derniers points de la souris pendant le drag : (temps, position globale)
        self._drag_samples: deque[tuple[float, QPointF]] = deque(maxlen=8)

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
                               foot_offset=self.animator.foot_offset,
                               body_width=self.animator.body_width,
                               bounce=settings.bounce,
                               max_speed=settings.max_throw_speed)

        # Boucle de jeu (~60 FPS)
        self.frame_ms = 1000 / settings.fps
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(int(self.frame_ms))

        # Étape 6 : Claude (double-clic)
        self.claude = ClaudeClient(settings, self)
        self.prompt = ClaudePrompt(settings.pet_name, self)
        self.prompt.submitted.connect(self.claude.ask)
        self.claude.started.connect(lambda: self.prompt.set_busy(True))
        self.claude.answered.connect(self.prompt.show_answer)
        self.claude.failed.connect(self.prompt.show_error)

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
        if self.prompt.isVisible():  # reste sous sa bulle pendant l'échange
            return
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
            self._drag_samples.clear()
            self._drag_samples.append((time.perf_counter(), event.globalPosition()))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            self._drag_samples.append((time.perf_counter(), event.globalPosition()))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            self.physics.throw(*self._release_velocity())
            self.state = PetState.FALLING

    def _release_velocity(self) -> tuple[float, float]:
        """Vitesse de la souris juste avant le lâcher, en px / tick."""
        now = time.perf_counter()
        recent = [(t, p) for t, p in self._drag_samples if now - t <= 0.1]
        if len(recent) < 2:
            return 0.0, 0.0
        (t0, p0), (t1, p1) = recent[0], recent[-1]
        # souris immobile avant le lâcher : simple chute, pas de lancer
        if now - t1 > 0.05 or t1 <= t0:
            return 0.0, 0.0
        k = (self.frame_ms / 1000) / (t1 - t0)  # px/s -> px/tick
        return (p1.x() - p0.x()) * k, (p1.y() - p0.y()) * k

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self.state == PetState.WALKING:
            self.state = PetState.IDLE
            self.physics.vx = 0
        self.prompt.open_near(self)

    def moveEvent(self, event) -> None:
        # si on déplace le pet pendant que la bulle est ouverte, elle suit
        if self.prompt.isVisible():
            self.prompt.reposition()
        super().moveEvent(event)

    # --- Slots pour les workers -----------------------------------------
    def on_asana_tasks(self, tasks: list) -> None:
        # TODO Étape 4 : passer en Mood.STRESSED si tâches en retard
        pass