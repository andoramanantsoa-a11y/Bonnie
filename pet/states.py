"""State machine du sprite (guide §3.1)."""
from enum import Enum, auto


class PetState(Enum):
    IDLE = auto()      # au repos
    WALKING = auto()   # en marche
    FALLING = auto()   # en chute
    DRAGGED = auto()   # tenu par la souris
    ALERT = auto()     # alerte Asana / Gmail
    SLEEPING = auto()  # endormie après un moment d'inactivité


class Mood(Enum):
    CALM = auto()
    STRESSED = auto()  # tâches Asana en retard