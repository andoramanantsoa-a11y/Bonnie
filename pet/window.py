"""Fenêtre principale du pet — Étape 1 : Moteur UI (guide §3.1)."""
import random
import time
from collections import deque

from PyQt6.QtCore import QPoint, QPointF, Qt, QTimer
from PyQt6.QtGui import QMouseEvent, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

from pet import os_windows
from pet.animation import SpriteAnimator
from pet.effects import draw_zzz
from pet.physics import Physics
from pet.states import PetState
from services.claude_client import ClaudeClient
from ui.asana_panel import AsanaBadge, AsanaTaskList
from ui.claude_prompt import ClaudePrompt
from ui.retro import retro_menu
from ui.spotify_overlay import SpotifyOverlay

ALERT_TICKS = 80          # durée d'une alerte (coup d'épée), en images (~1,3 s)
STRESS_ALERT_CHANCE = 1 / 1500   # par image au repos quand des tâches sont en retard (~1 fois / 25 s)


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
        self._last_interaction = time.monotonic()  # dernier contact avec Bonnie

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

        # Étape 3 : fenêtres = plateformes (rescannées régulièrement)
        self.debug_overlay = None
        if settings.debug_platforms:
            from ui.debug_overlay import PlatformDebugOverlay
            self.debug_overlay = PlatformDebugOverlay(self.physics)
            self.debug_overlay.show()
        self.platform_timer = QTimer(self)
        self.platform_timer.timeout.connect(self._refresh_platforms)
        self.platform_timer.start(settings.platform_refresh_ms)
        self._refresh_platforms()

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

        # Étape 5 : Spotify (branché par attach_spotify depuis main.py)
        self.spotify_overlay: SpotifyOverlay | None = None
        self.music_playing = False

        # Étape 4 : Asana (branché par attach_asana depuis main.py)
        self.asana_badge: AsanaBadge | None = None
        self.asana_list: AsanaTaskList | None = None
        self._asana_seen: set[str] = set()   # tâches déjà signalées (pas de nouvelle alerte)
        self.stressed = False                 # des tâches sont en retard
        self._alert_ticks = 0

    def attach_spotify(self, worker) -> None:
        """Relie le worker Spotify au mini-lecteur affiché au survol."""
        overlay = SpotifyOverlay(self)
        worker.playback_updated.connect(overlay.update_playback)
        worker.playback_updated.connect(self._on_playback)
        worker.cover_loaded.connect(overlay.set_cover)
        worker.error.connect(overlay.show_error)
        overlay.previous_clicked.connect(worker.previous_track)
        overlay.toggle_clicked.connect(worker.toggle_play)
        overlay.next_clicked.connect(worker.next_track)
        self.spotify_overlay = overlay

    def _on_playback(self, info: dict) -> None:
        self.music_playing = info.get("is_playing", False)  # -> casque sur la tête

    def attach_asana(self, worker) -> None:
        """Relie le worker Asana au badge « ! » et à la liste des tâches."""
        self.asana_badge = AsanaBadge(self)
        self.asana_list = AsanaTaskList(self)
        worker.tasks_updated.connect(self._on_asana_tasks)
        worker.task_completed.connect(self.asana_list.mark_completed)
        worker.task_completed.connect(lambda _gid: self._refresh_asana_counts())
        worker.complete_failed.connect(self.asana_list.mark_failed)
        worker.error.connect(self.asana_list.show_error)
        self.asana_list.complete_requested.connect(worker.complete_task)
        self.asana_badge.clicked.connect(self.open_asana_list)

    def _on_asana_tasks(self, tasks: list) -> None:
        self.asana_list.set_tasks(tasks)
        self._refresh_asana_counts()
        new = {t["gid"] for t in tasks} - self._asana_seen
        self._asana_seen |= new
        # nouvelles tâches : Bonnie dégaine son épée et montre la liste
        # (sans voler le clavier, et pas si elle dort ou si on est occupé avec elle)
        if new and self.state not in (PetState.SLEEPING, PetState.DRAGGED) and not self.prompt.isVisible():
            self._start_alert()
            if self.spotify_overlay:
                self.spotify_overlay.hide()
            self.asana_list.open_near(self, activate=False)

    def _refresh_asana_counts(self) -> None:
        tasks = self.asana_list.tasks
        self.stressed = any(t["overdue"] for t in tasks)
        self.asana_badge.set_count(len(tasks), self.stressed)

    def open_asana_list(self) -> None:
        if self.asana_list is None:
            return
        self._touch()
        self._stop_walking()
        self.prompt.dismiss()
        if self.spotify_overlay:
            self.spotify_overlay.hide()
        self.asana_list.open_near(self)

    def _start_alert(self) -> None:
        if self.state in (PetState.IDLE, PetState.WALKING):
            self._stop_walking()
            self.state = PetState.ALERT
            self._alert_ticks = ALERT_TICKS

    def _update_badge(self) -> None:
        """Le badge n'apparaît que s'il y a des tâches et que rien d'autre n'est ouvert."""
        if self.asana_badge is None:
            return
        show = (bool(self.asana_list.tasks)
                and self.state not in (PetState.DRAGGED, PetState.SLEEPING)
                and not self._popup_open())
        if show and not self.asana_badge.isVisible():
            self.asana_badge.show_near(self)
        elif not show and self.asana_badge.isVisible():
            self.asana_badge.hide()

    # --- Boucle ---------------------------------------------------------
    def tick(self) -> None:
        if self.state == PetState.ALERT:
            self._alert_ticks -= 1
            if self._alert_ticks <= 0:
                self.state = PetState.IDLE
        self._update_sleep()
        self._wander()
        self._update_badge()
        if self.state != PetState.DRAGGED:
            self.state = self.physics.step(self.state)
        if self.physics.vx:
            self.facing_left = self.physics.vx < 0

        self.animator.play_state(self.state.name)
        self.animator.update(self.frame_ms)
        self.update()

    def _refresh_platforms(self) -> None:
        self.physics.refresh_platforms()
        if self.debug_overlay is not None:
            self.debug_overlay.update()

    def _wander(self) -> None:
        """Comportement simple : alterne repos et petites balades."""
        if self._popup_open():  # reste sous sa bulle / son lecteur
            return
        if self.stressed and self.state == PetState.IDLE and random.random() < STRESS_ALERT_CHANCE:
            self._start_alert()  # stressée : elle agite son épée de temps en temps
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

    # --- Sommeil --------------------------------------------------------
    def _touch(self) -> None:
        """Interaction avec Bonnie : remet le compteur d'inactivité à zéro."""
        self._last_interaction = time.monotonic()
        if self.state == PetState.SLEEPING:
            self.state = PetState.IDLE

    def _idle_seconds(self) -> float:
        pet_idle = time.monotonic() - self._last_interaction
        if self.settings.sleep_mode == "pc":
            pc_idle = os_windows.system_idle_seconds()  # None hors Windows
            if pc_idle is not None:
                return min(pc_idle, pet_idle)
        return pet_idle

    def _update_sleep(self) -> None:
        limit = self.settings.sleep_after_seconds
        if limit <= 0:
            return
        idle = self._idle_seconds()
        if self.state == PetState.SLEEPING:
            if idle < limit:
                self.state = PetState.IDLE  # réveil
        elif (self.state in (PetState.IDLE, PetState.WALKING)
              and idle >= limit and not self._popup_open()):
            self._stop_walking()
            self.state = PetState.SLEEPING

    # --- Rendu ----------------------------------------------------------
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.animator.pixmap(self.facing_left))

        sleeping = self.state == PetState.SLEEPING
        if self.music_playing and not sleeping:
            headphones = self.animator.overlay("headphones", self.facing_left)
            if headphones is not None:
                painter.drawPixmap(0, 0, headphones)
        if sleeping:
            anchor = self.animator.anchor("zzz", self.facing_left)
            if anchor is not None:
                draw_zzz(painter, anchor, self.animator.scale, self.facing_left)

    # --- Drag & Drop ----------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._touch()
            self._context_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._touch()
            self._drag_offset = event.globalPosition().toPoint() - self.pos()
            if self.spotify_overlay:
                self.spotify_overlay.hide()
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
        self._open_prompt()

    def _open_prompt(self) -> None:
        self._touch()
        self._stop_walking()
        if self.spotify_overlay:
            self.spotify_overlay.hide()
        if self.asana_list:
            self.asana_list.dismiss()
        self.prompt.open_near(self)

    def _context_menu(self, global_pos: QPoint) -> None:
        """Clic droit sur Bonnie."""
        menu = retro_menu(self)
        if self.asana_list is not None:
            n = len(self.asana_list.tasks)
            menu.addAction(f"Mes tâches Asana ({n})", self.open_asana_list)
        menu.addAction(f"Demander quelque chose à {self.settings.pet_name}…", self._open_prompt)
        menu.addSeparator()
        menu.addAction(f"Quitter {self.settings.pet_name}", QApplication.quit)
        menu.exec(global_pos)

    def moveEvent(self, event) -> None:
        # si le pet bouge pendant qu'une bulle est ouverte, elle suit
        for popup in (self.prompt, self.spotify_overlay, self.asana_list, self.asana_badge):
            if popup is not None and popup.isVisible():
                popup.reposition()
        super().moveEvent(event)

    # --- Survol (mini-lecteur Spotify) ------------------------------------
    def enterEvent(self, event) -> None:
        self._touch()  # la survoler la réveille
        if (self.spotify_overlay and self.state != PetState.DRAGGED
                and not self.prompt.isVisible()
                and not (self.asana_list and self.asana_list.isVisible())):
            self._stop_walking()  # pour pouvoir atteindre les boutons
            self.spotify_overlay.open_near(self)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        if self.spotify_overlay:
            self.spotify_overlay.request_hide()
        super().leaveEvent(event)

    # --- Utilitaires --------------------------------------------------------
    def _popup_open(self) -> bool:
        return (self.prompt.isVisible()
                or bool(self.spotify_overlay and self.spotify_overlay.isVisible())
                or bool(self.asana_list and self.asana_list.isVisible()))

    def _stop_walking(self) -> None:
        if self.state == PetState.WALKING:
            self.state = PetState.IDLE
            self.physics.vx = 0