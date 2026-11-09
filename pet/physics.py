"""Étape 2 : Physique & Écran (guide §3.2)."""
from PyQt6.QtWidgets import QApplication

from pet.states import PetState


class Physics:
    def __init__(self, widget, gravity: float = 0.5, foot_offset: int = 0):
        self.widget = widget
        self.gravity = gravity
        self.foot_offset = foot_offset  # pixels transparents sous les pieds du sprite
        self.vx = 0.0
        self.vy = 0.0

    def reset_velocity(self) -> None:
        self.vx = self.vy = 0.0

    def floor_y(self) -> int:
        """Sommet de la barre des tâches (zone utile de l'écran)."""
        area = QApplication.primaryScreen().availableGeometry()
        # TODO Étape 3 : prendre aussi en compte le haut des fenêtres (pet.os_windows)
        return area.bottom() - self.widget.height() + self.foot_offset

    def step(self, state: PetState) -> PetState:
        if state == PetState.WALKING:
            self._walk()
            return state
        if state != PetState.FALLING:
            return state

        self.vy += self.gravity
        x, y = self.widget.x(), self.widget.y() + self.vy
        floor = self.floor_y()

        if y >= floor:
            y = floor
            self.vy = 0
            self.widget.move(int(x), int(y))
            return PetState.IDLE

        self.widget.move(int(x), int(y))
        return PetState.FALLING

    def _walk(self) -> None:
        """Déplacement horizontal, demi-tour sur les bords de l'écran."""
        area = QApplication.primaryScreen().availableGeometry()
        # accumulateur sub-pixel : permet des vitesses < 1 px/tick
        self._sub_x = getattr(self, "_sub_x", 0.0) + self.vx
        step = int(self._sub_x)
        self._sub_x -= step

        x = self.widget.x() + step
        max_x = area.right() - self.widget.width()
        if x <= area.left() or x >= max_x:
            x = max(area.left(), min(x, max_x))
            self.vx = -self.vx
        self.widget.move(x, self.widget.y())
