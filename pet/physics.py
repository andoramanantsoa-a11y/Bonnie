"""Étapes 2 et 3 : Physique & Écran (guide §3.2).

Gravité, lancer, rebonds, marche — et plateformes : Bonnie peut se poser sur
le bord supérieur des fenêtres, y marcher, être transportée quand on déplace la
fenêtre, et retomber si la fenêtre est fermée, réduite ou recouverte.

Les plateformes sont « traversables par le dessous » : lancée vers le haut,
Bonnie passe à travers une fenêtre et ne se pose dessus qu'en redescendant.
"""
import random

from pet import os_windows
from pet.os_windows import Platform
from pet.states import PetState

AIR_DRAG = 0.995          # vitesse horizontale conservée à chaque tick en l'air
GROUND_FRICTION = 0.7     # vitesse horizontale conservée à chaque contact avec le sol
WALL_BOUNCE = 0.6         # énergie conservée contre les bords / le haut de l'écran
STOP_BOUNCE_SPEED = 2.5   # en dessous de cette vitesse d'impact : il atterrit
LAND_TOLERANCE = 6        # px : se pose même si les pieds ont légèrement dépassé le bord
TURN_AT_EDGE = 0.7        # au bout d'une fenêtre : 70 % demi-tour, 30 % saute dans le vide

GROUNDED = (PetState.IDLE, PetState.WALKING, PetState.ALERT, PetState.SLEEPING)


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

        self.platforms: list[Platform] = []
        self.ground: Platform | None = None  # fenêtre sous ses pieds (None = barre des tâches)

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
        self.ground = None

    def refresh_platforms(self) -> None:
        """Rescanne les fenêtres (appelé régulièrement par un QTimer)."""
        headroom = self.widget.height() - self.foot_offset
        self.platforms = os_windows.scan_platforms(self.body_width, headroom)
        if self.ground is not None:
            # même fenêtre, avec ses morceaux visibles à jour. Si elle n'est plus
            # une plateforme (recouverte, maximisée…), ground devient None : comme
            # Bonnie n'est pas sur la barre des tâches, elle tombera au tick suivant.
            self.ground = next((p for p in self.platforms if p.hwnd == self.ground.hwnd), None)

    # --- Géométrie ----------------------------------------------------------
    @property
    def center_x(self) -> float:
        return self.fx + self.widget.width() / 2

    def feet_y(self, fy: float | None = None) -> float:
        return (self.fy if fy is None else fy) + self.widget.height() - self.foot_offset

    def _set_feet(self, y: float) -> None:
        self.fy = y - self.widget.height() + self.foot_offset

    def bounds(self) -> tuple[int, int, int, int]:
        """(min_x, max_x, top, floor) pour la position de la fenêtre de Bonnie.

        Les bords latéraux tiennent compte du padding transparent autour du
        personnage : c'est son corps qui touche le bord, pas sa fenêtre.
        floor = barre des tâches (les fenêtres sont gérées à part).
        """
        area = self.widget.screen().availableGeometry()
        w = self.widget
        margin = (w.width() - self.body_width) // 2
        min_x = area.left() - margin
        max_x = area.left() + area.width() - w.width() + margin
        top = area.top()
        floor = area.top() + area.height() - w.height() + self.foot_offset
        return min_x, max_x, top, floor

    def floor_y(self) -> int:
        return self.bounds()[3]

    # --- Boucle ----------------------------------------------------------
    def step(self, state: PetState) -> PetState:
        if state == PetState.DRAGGED:
            self.ground = None
            return state

        self._sync_from_widget()

        if state in GROUNDED:
            if not self._still_supported():
                self.ground = None
                state = PetState.FALLING  # garde vx : petit saut en arc s'il marchait
            elif state == PetState.WALKING:
                state = self._walk()

        if state == PetState.FALLING:
            state = self._fall()

        self.widget.move(round(self.fx), round(self.fy))
        return state

    def _sync_from_widget(self) -> None:
        """Reprend la position réelle si la fenêtre a été déplacée (drag, etc.)."""
        if (round(self.fx), round(self.fy)) != (self.widget.x(), self.widget.y()):
            self.fx, self.fy = float(self.widget.x()), float(self.widget.y())

    def _still_supported(self) -> bool:
        """Au sol : suit la fenêtre porteuse et vérifie qu'il y a encore quelque chose sous ses pieds."""
        if self.ground is None:
            # barre des tâches : on vérifie juste qu'il est bien posé dessus
            return self.fy >= self.floor_y() - 2

        pos = os_windows.window_top_left(self.ground.hwnd)
        if pos is None:  # fermée, réduite, maximisée, cachée…
            # on la retire aussi du cache, sinon elle se reposerait dessus
            # avant le prochain scan
            gone = self.ground.hwnd
            self.platforms = [p for p in self.platforms if p.hwnd != gone]
            return False
        dx, dy = pos[0] - self.ground.left, pos[1] - self.ground.y
        if dx or dy:  # la fenêtre a bougé : Bonnie bouge avec elle
            self.ground = self.ground.shifted(dx, dy)
            self.fx += dx
            self.fy += dy
        return self.ground.supports(self.center_x)

    def _fall(self) -> PetState:
        min_x, max_x, top, floor = self.bounds()
        prev_feet = self.feet_y()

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

        # Surface touchée : la plus haute fenêtre traversée en descendant, sinon la barre des tâches
        surface, platform = None, None
        if self.vy > 0:
            new_feet = self.feet_y()
            cx = self.center_x
            for p in self.platforms:
                if prev_feet - LAND_TOLERANCE <= p.y <= new_feet and p.supports(cx):
                    if surface is None or p.y < surface:
                        surface, platform = p.y, p
        floor_feet = self.feet_y(floor)
        if self.feet_y() >= floor_feet and (surface is None or floor_feet < surface):
            surface, platform = floor_feet, None

        if surface is not None:
            self._set_feet(surface)
            self.vx *= GROUND_FRICTION
            if self.vy > STOP_BOUNCE_SPEED:
                self.vy = -self.vy * self.bounce
            else:
                self.reset_velocity()
                self.ground = platform
                return PetState.IDLE

        return PetState.FALLING

    def _walk(self) -> PetState:
        """Déplacement horizontal : demi-tour aux bords de l'écran, et au bout
        d'une fenêtre demi-tour ou saut dans le vide."""
        min_x, max_x, _, _ = self.bounds()
        self.fx += self.vx
        if self.fx <= min_x or self.fx >= max_x:
            self.fx = max(min_x, min(self.fx, max_x))
            self.vx = -self.vx

        if self.ground is not None and not self.ground.supports(self.center_x):
            if random.random() < TURN_AT_EDGE:
                self.fx -= self.vx
                self.vx = -self.vx
            else:
                self.ground = None
                return PetState.FALLING
        return PetState.WALKING