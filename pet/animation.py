"""Chargement d'une spritesheet + animations décrites dans animations.json.

- Surcouches (ex. casque) : images sur la même grille que la planche, dessinées
  par-dessus l'image courante (voir "overlays" dans animations.json)
- Points d'ancrage (ex. "zzz") : coordonnées natives dans la frame, converties
  en coordonnées de la fenêtre en tenant compte de l'échelle et du retournement
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

from PyQt6.QtCore import QPointF, QRect, Qt
from PyQt6.QtGui import QPainter, QPixmap, QTransform


@dataclass
class Animation:
    frames_right: list[QPixmap]
    frames_left: list[QPixmap]
    fps: float
    loop: bool
    # nom de surcouche -> (images vers la droite, images vers la gauche)
    overlays: dict[str, tuple[list[QPixmap], list[QPixmap]]] = field(default_factory=dict)


class SpriteAnimator:
    def __init__(self, sprite_dir: Path, scale: int = 3):
        meta = json.loads((sprite_dir / "animations.json").read_text(encoding="utf-8"))
        sheet = self._load(sprite_dir / meta["sheet"])
        overlay_sheets = {name: self._load(sprite_dir / file)
                          for name, file in meta.get("overlays", {}).items()}

        fw, fh = meta["frame_width"], meta["frame_height"]
        # Le personnage n'est pas forcément centré dans sa frame : on ajoute du
        # padding pour que pivot_x (centre du corps) soit au centre, sinon il
        # "saute" sur le côté quand on le retourne.
        pivot = meta.get("pivot_x", fw // 2)
        padded_w = 2 * max(pivot, fw - pivot)

        self.scale = scale
        self._fw, self._fh = fw, fh
        self._pad_left = (padded_w // 2 - pivot) * scale
        self.width = padded_w * scale
        self.height = fh * scale
        self.foot_offset = meta.get("foot_offset", 0) * scale
        self.body_width = meta.get("body_width", padded_w) * scale  # hitbox horizontale
        self.state_map: dict[str, str] = meta.get("states", {})
        self.anchors: dict[str, list[int]] = meta.get("anchors", {})
        self._native_right = meta.get("facing", "right") == "right"

        self.animations: dict[str, Animation] = {}
        for name, a in meta["animations"].items():
            indices = range(a["start"], a["start"] + a["count"])
            right, left = self._cut(sheet, a["row"], indices)
            anim = Animation(right, left, a["fps"], a["loop"])
            for ov_name, ov_sheet in overlay_sheets.items():
                anim.overlays[ov_name] = self._cut(ov_sheet, a["row"], indices)
            self.animations[name] = anim

        self.current = next(iter(self.animations))
        self.frame_index = 0
        self._elapsed_ms = 0.0

    # --- Chargement -------------------------------------------------------
    @staticmethod
    def _load(path: Path) -> QPixmap:
        pix = QPixmap(str(path))
        if pix.isNull():
            raise FileNotFoundError(f"Image introuvable : {path}")
        return pix

    def _cut(self, sheet: QPixmap, row: int, indices) -> tuple[list[QPixmap], list[QPixmap]]:
        """Découpe, agrandit sans lissage, centre sur le pivot ; renvoie (droite, gauche)."""
        frames = []
        for i in indices:
            scaled = sheet.copy(QRect(i * self._fw, row * self._fh, self._fw, self._fh)).scaled(
                self._fw * self.scale, self.height,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation,  # pas de lissage : pixel net
            )
            frame = QPixmap(self.width, self.height)
            frame.fill(Qt.GlobalColor.transparent)
            painter = QPainter(frame)
            painter.drawPixmap(self._pad_left, 0, scaled)
            painter.end()
            frames.append(frame)
        mirrored = [f.transformed(QTransform().scale(-1, 1)) for f in frames]
        return (frames, mirrored) if self._native_right else (mirrored, frames)

    # --- Lecture ------------------------------------------------------------
    def play(self, name: str) -> None:
        """Change d'animation (ne redémarre pas si c'est déjà celle en cours)."""
        if name != self.current and name in self.animations:
            self.current = name
            self.frame_index = 0
            self._elapsed_ms = 0.0

    def play_state(self, state_name: str) -> None:
        self.play(self.state_map.get(state_name, self.current))

    def update(self, dt_ms: float) -> None:
        anim = self.animations[self.current]
        self._elapsed_ms += dt_ms
        frame_ms = 1000 / anim.fps
        while self._elapsed_ms >= frame_ms:
            self._elapsed_ms -= frame_ms
            if self.frame_index < len(anim.frames_right) - 1:
                self.frame_index += 1
            elif anim.loop:
                self.frame_index = 0

    def pixmap(self, facing_left: bool = False) -> QPixmap:
        anim = self.animations[self.current]
        frames = anim.frames_left if facing_left else anim.frames_right
        return frames[self.frame_index]

    def overlay(self, name: str, facing_left: bool = False) -> QPixmap | None:
        """Surcouche (ex. "headphones") de l'image courante, ou None si absente."""
        pair = self.animations[self.current].overlays.get(name)
        if pair is None:
            return None
        return (pair[1] if facing_left else pair[0])[self.frame_index]

    def anchor(self, name: str, facing_left: bool = False) -> QPointF | None:
        """Point d'ancrage (coordonnées natives de animations.json) en
        coordonnées de la fenêtre, retourné si Bonnie regarde de l'autre côté."""
        if name not in self.anchors:
            return None
        nx, ny = self.anchors[name]
        x = self._pad_left + (nx + 0.5) * self.scale
        if facing_left == self._native_right:
            x = self.width - x
        return QPointF(x, (ny + 0.5) * self.scale)