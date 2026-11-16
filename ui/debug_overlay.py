"""Mode debug (PET_DEBUG_PLATFORMS=1) : dessine les plateformes détectées.

Fenêtre transparente plein écran, au premier plan, qui laisse passer la souris.
- vert : morceaux de bord sur lesquels Bonnie peut se poser
- orange : la fenêtre sur laquelle elle est posée en ce moment
"""
from PyQt6.QtCore import QPointF, QRect, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class PlatformDebugOverlay(QWidget):
    def __init__(self, physics):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.physics = physics

        # couvre tous les écrans
        rect = QRect()
        for screen in QGuiApplication.screens():
            rect = rect.united(screen.geometry())
        self.setGeometry(rect)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        origin = QPointF(self.x(), self.y())
        ground = self.physics.ground

        for plat in self.physics.platforms:
            color = QColor(255, 140, 0) if ground and plat.hwnd == ground.hwnd else QColor(40, 200, 90)
            p.setPen(QPen(color, 3))
            for a, b in plat.segments:
                p.drawLine(QPointF(a, plat.y) - origin, QPointF(b, plat.y) - origin)

        # légende
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont("Segoe UI", 9))
        where = f"fenêtre {ground.hwnd}" if ground else "barre des tâches / en l'air"
        text = f"Debug plateformes : {len(self.physics.platforms)} détectée(s) — Bonnie : {where}"
        box = p.fontMetrics().boundingRect(text).adjusted(-6, -3, 6, 3)
        box.moveTopLeft(QPointF(10, 10).toPoint())
        p.fillRect(box, QColor(0, 0, 0, 170))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)