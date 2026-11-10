"""Étape 2 : Physique & Écran (guide §3.2) — gravité, lancer, rebonds."""
from pet.states import PetState

AIR_DRAG = 0.995          # vitesse horizontale conservée à chaque tick en l'air
GROUND_FRICTION = 0.7     # vitesse horizontale conservée à chaque contact avec le sol
WALL_BOUNCE = 0.6         # énergie conservée contre les bords / le haut de l'écran
STOP_BOUNCE_SPEED = 2.5   # en dessous de cette vitesse d'impact : il atterrit


class Physics:
    def __init__(self, widget, gravity: float = 0.5, foot_offset: int = 0,
                 body_width: int | None = None, bounce: float = 0.55,
                 max_speed: float = 45.0):
        self.widget = widget
        self.gravity = gravity
        self.foot_offset = foot_offset  # pixels transparents sous les pieds du sprite
        self.body_width = body_width or widget.width()  # largeur réelle du perso (hitbox)
        self.bounce = bounce            # énergie conservée à chaque rebond au sol
        self.max_speed = max_speed      # vitesse max d'un lancer (px / tick)
        self.vx = 0.0
        self.vy = 0.0
        # position en flottant : permet des vitesses < 1 px/tick et des trajectoires lisses
        self.fx = float(widget.x())
        self.fy = float(widget.y())

    # --- Contrôle ----------------------------------------------------------
    def reset_velocity(self) -> None:
        self.vx = self.vy = 0.0

    def throw(self, vx: float, vy: float) -> None:
        """Donne l'élan du lâcher de souris (px / tick), plafonné à max_speed."""
        speed = (vx * vx + vy * vy) ** 0.5
        if speed > self.max_speed:
            k = self.max_speed / speed
            vx, vy = vx * k, vy * k
        self.vx, self.vy = vx, vy

    # --- Limites de l'écran -------------------------------------------------
    def bounds(self) -> tuple[int, int, int, int]:
        """(min_x, max_x, top, floor) pour la position de la fenêtre.

        Les bords latéraux tiennent compte du padding transparent autour du
        personnage : c'est son corps qui touche le bord, pas sa fenêtre.
        """
        area = self.widget.screen().availableGeometry()
        w = self.widget
        margin = (w.width() - self.body_width) // 2
        min_x = area.left() - margin
        max_x = area.left() + area.width() - w.width() + margin
        top = area.top()
        # TODO Étape 3 : prendre aussi en compte le haut des fenêtres (pet.os_windows)
        floor = area.top() + area.height() - w.height() + self.foot_offset
        return min_x, max_x, top, floor

    def floor_y(self) -> int:
        return self.bounds()[3]

    # --- Boucle ----------------------------------------------------------
    def step(self, state: PetState) -> PetState:
        if state not in (PetState.WALKING, PetState.FALLING):
            return state

        self._sync_from_widget()
        if state == PetState.WALKING:
            self._walk()
        else:
            state = self._fall()
        self.widget.move(round(self.fx), round(self.fy))
        return state

    def _sync_from_widget(self) -> None:
        """Reprend la position réelle si la fenêtre a été déplacée (drag, etc.)."""
        if (round(self.fx), round(self.fy)) != (self.widget.x(), self.widget.y()):
            self.fx, self.fy = float(self.widget.x()), float(self.widget.y())

    def _fall(self) -> PetState:
        min_x, max_x, top, floor = self.bounds()

        self.vy += self.gravity
        self.vx *= AIR_DRAG
        self.fx += self.vx
        self.fy += self.vy

        # Bords gauche / droit
        if self.fx < min_x:
            self.fx, self.vx = min_x, -self.vx * WALL_BOUNCE
        elif self.fx > max_x:
            self.fx, self.vx = max_x, -self.vx * WALL_BOUNCE

        # Haut de l'écran
        if self.fy < top:
            self.fy, self.vy = top, -self.vy * WALL_BOUNCE

        # Sol : rebond tant que l'impact est assez fort, sinon atterrissage
        if self.fy >= floor:
            self.fy = floor
            self.vx *= GROUND_FRICTION
            if self.vy > STOP_BOUNCE_SPEED:
                self.vy = -self.vy * self.bounce
            else:
                self.reset_velocity()
                return PetState.IDLE

        return PetState.FALLING

    def _walk(self) -> None:
        """Déplacement horizontal, demi-tour sur les bords de l'écran."""
        min_x, max_x, _, _ = self.bounds()
        self.fx += self.vx
        if self.fx <= min_x or self.fx >= max_x:
            self.fx = max(min_x, min(self.fx, max_x))
            self.vx = -self.vx