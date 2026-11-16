"""Petits effets dessinés par le code (pas dans la spritesheet).

Les « z » du sommeil sont dessinés ici plutôt que dans le sprite : sinon ils
seraient retournés (lettres à l'envers) quand Bonnie regarde à gauche.
"""
import time

from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QColor, QPainter

Z_SMALL = ("###",
           "..#",
           ".#.",
           "###")
Z_BIG = ("####",
         "...#",
         "..#.",
         ".#..",
         "####")
FILL = QColor(255, 255, 255)
OUTLINE = QColor(38, 50, 56)

ZZZ_PERIOD_S = 2.8    # durée de vie d'un z
ZZZ_COUNT = 2         # z visibles en même temps (décalés dans le temps)
ZZZ_RISE = 12         # montée, en pixels natifs
ZZZ_DRIFT = 7         # dérive horizontale, en pixels natifs


def _glyph(p: QPainter, glyph, x: float, y: float, px: float) -> None:
    # contour : glyphe décalé d'un pixel dans les 4 directions, puis remplissage
    for color, offsets in ((OUTLINE, ((-1, 0), (1, 0), (0, -1), (0, 1))), (FILL, ((0, 0),))):
        for ox, oy in offsets:
            for row, line in enumerate(glyph):
                for col, c in enumerate(line):
                    if c == "#":
                        p.fillRect(QRectF(x + (col + ox) * px, y + (row + oy) * px, px, px), color)


def draw_zzz(p: QPainter, anchor: QPointF, scale: int, facing_left: bool) -> None:
    """« z z Z » qui montent depuis la tête et s'éloignent en s'estompant."""
    now = time.monotonic()
    direction = -1 if facing_left else 1
    for i in range(ZZZ_COUNT):
        t = ((now / ZZZ_PERIOD_S) + i / ZZZ_COUNT) % 1.0
        glyph = Z_SMALL if t < 0.45 else Z_BIG
        w = len(glyph[0]) * scale
        x = anchor.x() + direction * t * ZZZ_DRIFT * scale - w / 2
        y = anchor.y() - t * ZZZ_RISE * scale - len(glyph) * scale
        p.setOpacity(min(1.0, (1.0 - t) / 0.3))  # s'estompe sur la fin
        _glyph(p, glyph, x, y, scale)
    p.setOpacity(1.0)