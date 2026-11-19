"""Style « vieux RPG » partagé par les bulles de Bonnie (Claude, Asana…).

Police pixel VT323, boîtes blanches à bordure sombre aux coins en escalier,
double cadre intérieur, pointe en escalier et flèche ▼.
"""
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QPainter
from PyQt6.QtWidgets import QMenu

from pet.config import ROOT_DIR

FONT_PATH = ROOT_DIR / "assets" / "fonts" / "VT323-Regular.ttf"
FONT_PX = 20          # taille du texte (VT323 est net sur ces tailles)

PX = 4                # « pixel » de la bordure, en pixels écran
INK = QColor(40, 44, 56)
PAPER = QColor(250, 250, 248)
BEVEL = QColor(208, 212, 222)
PINK = QColor(236, 64, 122)
ERROR_INK = QColor(192, 57, 43)
MUTED_INK = QColor(130, 134, 150)
HOVER_BG = QColor(253, 228, 238)

TAIL_H = 4 * PX
TIP_INTO_PET = 8      # la pointe descend un peu dans la zone transparente au-dessus de la tête

_font_family: str | None = None


def pixel_font(px: int = FONT_PX) -> QFont:
    """Police pixel (VT323), chargée une seule fois, sans anticrénelage."""
    global _font_family
    if _font_family is None:
        fid = QFontDatabase.addApplicationFont(str(FONT_PATH))
        families = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _font_family = families[0] if families else "Consolas"
    f = QFont(_font_family)
    f.setPixelSize(px)
    f.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def retro_menu(parent=None) -> QMenu:
    """Menu contextuel au style rétro (police pixel, bordure sombre, survol rose)."""
    menu = QMenu(parent)
    menu.setFont(pixel_font())
    menu.setStyleSheet(
        "QMenu { background: rgb(250,250,248); color: rgb(40,44,56); border: 3px solid rgb(40,44,56);"
        " padding: 4px 0; }"
        "QMenu::item { padding: 4px 18px; }"
        "QMenu::item:selected { background: rgb(236,64,122); color: white; }"
        "QMenu::item:disabled { color: rgb(130,134,150); }"
        "QMenu::separator { height: 2px; background: rgb(208,212,222); margin: 4px 8px; }")
    return menu


def paint_box(p: QPainter, w: int, h: int, x0: int = 0, y0: int = 0) -> None:
    """Boîte blanche, bordure sombre aux coins en escalier, double cadre intérieur."""
    s = PX
    for x, y, ww, hh in ((2 * s, 0, w - 4 * s, h), (0, 2 * s, w, h - 4 * s), (s, s, w - 2 * s, h - 2 * s)):
        p.fillRect(QRect(x0 + x, y0 + y, ww, hh), INK)
    for x, y, ww, hh in ((3 * s, s, w - 6 * s, h - 2 * s), (s, 3 * s, w - 2 * s, h - 6 * s),
                         (2 * s, 2 * s, w - 4 * s, h - 4 * s)):
        p.fillRect(QRect(x0 + x, y0 + y, ww, hh), PAPER)
    # double cadre façon vieux RPG
    i = 2 * s
    for x, y, ww, hh in ((i + s, i, w - 2 * i - 2 * s, 2), (i + s, h - i - 2, w - 2 * i - 2 * s, 2),
                         (i, i + s, 2, h - 2 * i - 2 * s), (w - i - 2, i + s, 2, h - 2 * i - 2 * s)):
        p.fillRect(QRect(x0 + x, y0 + y, ww, hh), BEVEL)


def paint_tail(p: QPainter, cx: int, box_bottom: int) -> None:
    """Pointe en escalier sous la boîte, centrée sur cx."""
    s = PX
    cx = round(cx / s) * s  # aligné sur la grille des « pixels »
    p.fillRect(QRect(cx - 3 * s, box_bottom - s, 6 * s, s), PAPER)  # ouverture dans la bordure
    for k, half in enumerate((3, 2, 1)):
        y = box_bottom + k * s
        p.fillRect(QRect(cx - (half + 1) * s, y, (2 * half + 2) * s, s), INK)
        p.fillRect(QRect(cx - half * s, y, 2 * half * s, s), PAPER)
    p.fillRect(QRect(cx - s, box_bottom + 3 * s, 2 * s, s), INK)


def paint_arrow(p: QPainter, x: int, y: int, color: QColor) -> None:
    """Flèche ▼ « appuie pour continuer »."""
    u = 3
    for k, half in enumerate((2, 1, 0)):
        p.fillRect(QRect(x - half * u, y + k * u, (2 * half + 1) * u, u), color)


def paint_checkbox(p: QPainter, x: int, y: int, checked: bool, color: QColor = INK) -> None:
    """Case à cocher pixel 14x14 (coche rose si cochée)."""
    p.fillRect(QRect(x, y, 14, 14), color)
    p.fillRect(QRect(x + 2, y + 2, 10, 10), PAPER)
    if checked:
        for dx, dy in ((3, 7), (4, 8), (5, 9), (6, 8), (7, 7), (8, 6), (9, 5), (10, 4)):
            p.fillRect(QRect(x + dx, y + dy - 1, 2, 2), PINK)