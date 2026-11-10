"""Chargement d'une spritesheet + animations décrites dans animations.json."""
import json
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QPainter, QPixmap, QTransform


@dataclass
class Animation:
    frames_right: list[QPixmap]
    frames_left: list[QPixmap]
    fps: int
    loop: bool


class SpriteAnimator:
    def __init__(self, sprite_dir: Path, scale: int = 3):
        meta = json.loads((sprite_dir / "animations.json").read_text(encoding="utf-8"))
        sheet = QPixmap(str(sprite_dir / meta["sheet"]))
        if sheet.isNull():
            raise FileNotFoundError(f"Spritesheet introuvable : {sprite_dir / meta['sheet']}")

        fw, fh = meta["frame_width"], meta["frame_height"]
        # Le personnage n'est pas forcément centré dans sa frame : on ajoute du
        # padding pour que pivot_x (centre du corps) soit au centre, sinon il
        # "saute" sur le côté quand on le retourne.
        pivot = meta.get("pivot_x", fw // 2)
        padded_w = 2 * max(pivot, fw - pivot)
        pad_left = (padded_w // 2 - pivot) * scale

        self.width = padded_w * scale
        self.height = fh * scale
        self.foot_offset = meta.get("foot_offset", 0) * scale
        self.body_width = meta.get("body_width", padded_w) * scale  # hitbox horizontale
        self.state_map: dict[str, str] = meta.get("states", {})
        native_right = meta.get("facing", "right") == "right"
        mirror = QTransform().scale(-1, 1)

        self.animations: dict[str, Animation] = {}
        for name, a in meta["animations"].items():
            frames = []
            for i in range(a["start"], a["start"] + a["count"]):
                scaled = sheet.copy(QRect(i * fw, a["row"] * fh, fw, fh)).scaled(
                    fw * scale, self.height,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,  # pas de lissage : pixel net
                )
                frame = QPixmap(self.width, self.height)
                frame.fill(Qt.GlobalColor.transparent)
                painter = QPainter(frame)
                painter.drawPixmap(pad_left, 0, scaled)
                painter.end()
                frames.append(frame)
            mirrored = [f.transformed(mirror) for f in frames]
            right, left = (frames, mirrored) if native_right else (mirrored, frames)
            self.animations[name] = Animation(right, left, a["fps"], a["loop"])

        self.current = next(iter(self.animations))
        self.frame_index = 0
        self._elapsed_ms = 0.0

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