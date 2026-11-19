"""Asana côté interface (guide §3.3), au style rétro de Bonnie.

- AsanaBadge : petit « ! » qui sautille à côté de la tête de Bonnie, avec le
  nombre de tâches (rouge s'il y a du retard, rose sinon). Clic = liste.
- AsanaTaskList : boîte de dialogue listant les tâches du jour / en retard.
    clic sur la case  -> tâche terminée dans Asana
    clic sur le nom   -> ouvre la tâche dans le navigateur
    Échap ou ✕        -> ferme
"""
import time

from PyQt6.QtCore import QRect, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QFont, QFontMetrics, QPainter
from PyQt6.QtWidgets import QWidget

from ui.retro import (
    BEVEL, ERROR_INK, HOVER_BG, INK, MUTED_INK, PINK, PX, TAIL_H, TIP_INTO_PET,
    paint_box, paint_checkbox, paint_tail, pixel_font,
)

ASANA_HOME = "https://app.asana.com/"


def _popup_flags():
    return (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool)


def _clamp_to_screen(widget: QWidget, anchor: QWidget, x: int, y: int) -> tuple[int, int]:
    area = anchor.screen().availableGeometry()
    x = max(area.left(), min(x, area.left() + area.width() - widget.width()))
    y = max(area.top(), y)
    return x, y


# ==========================================================================
class AsanaBadge(QWidget):
    clicked = pyqtSignal()

    BOX_H = 40
    TAIL_X = 5 * PX          # la pointe est à gauche : le badge se place en haut à droite de la tête

    def __init__(self, parent=None):
        super().__init__(parent, _popup_flags() | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Tâches Asana du jour")
        self._count = 0
        self._overdue = False
        self._anchor: QWidget | None = None
        self._bob = QTimer(self, interval=420)
        self._bob.timeout.connect(self.reposition)
        self._set_width()

    def set_count(self, count: int, overdue: bool) -> None:
        self._count, self._overdue = count, overdue
        self.setToolTip(f"{count} tâche(s) Asana" + (" — en retard !" if overdue else " pour aujourd'hui"))
        self._set_width()
        self.update()

    def _set_width(self) -> None:
        text_w = QFontMetrics(pixel_font(22)).horizontalAdvance(str(self._count))
        self._box_w = max(52, 34 + text_w + 14)
        self.setFixedSize(self._box_w, self.BOX_H + TAIL_H)

    def show_near(self, anchor: QWidget) -> None:
        self._anchor = anchor
        self.reposition()
        self.show()
        self._bob.start()

    def hideEvent(self, event) -> None:
        self._bob.stop()
        super().hideEvent(event)

    def reposition(self) -> None:
        if self._anchor is None:
            return
        a = self._anchor
        bob = 2 if int(time.monotonic() * 2.4) % 2 else 0  # sautille
        tip_x = a.x() + a.width() // 2 + 26           # au-dessus de l'épaule droite
        tip_y = a.y() + TIP_INTO_PET + 4
        x, y = _clamp_to_screen(self, a, tip_x - self.TAIL_X, tip_y - self.height() - bob)
        self.move(x, y)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        paint_box(p, self._box_w, self.BOX_H)
        paint_tail(p, self.TAIL_X, self.BOX_H)
        color = ERROR_INK if self._overdue else PINK
        # « ! » en blocs de pixels
        x, y = 16, 9
        p.fillRect(QRect(x, y, 6, 14), color)
        p.fillRect(QRect(x, y + 17, 6, 5), color)
        p.setFont(pixel_font(22))
        p.setPen(INK)
        p.drawText(QRect(28, 4, self._box_w - 34, self.BOX_H - 8),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, str(self._count))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()


# ==========================================================================
class AsanaTaskList(QWidget):
    complete_requested = pyqtSignal(str)  # gid

    W = 420
    PAD_X, PAD_TOP, PAD_BOTTOM = 22, 16, 14
    HEADER_H, ROW_H, FOOTER_H = 30, 28, 24
    MAX_ROWS = 8
    CHECK_W = 26               # zone cliquable de la case

    def __init__(self, parent=None):
        super().__init__(parent, _popup_flags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self._anchor: QWidget | None = None
        self._tasks: list[dict] = []
        self._pending: set[str] = set()   # gids en cours de validation
        self._error = ""
        self._hover = -1
        self._tail_x = self.W // 2
        self._error_timer = QTimer(self, singleShot=True, interval=6000)
        self._error_timer.timeout.connect(self._clear_error)
        self._layout()

    # --- Données ----------------------------------------------------------------
    @property
    def tasks(self) -> list[dict]:
        return self._tasks

    def set_tasks(self, tasks: list[dict]) -> None:
        gids = {t["gid"] for t in tasks}
        self._pending &= gids
        self._tasks = list(tasks)
        self._layout()

    def mark_completed(self, gid: str) -> None:
        self._pending.discard(gid)
        self._tasks = [t for t in self._tasks if t["gid"] != gid]
        self._layout()

    def mark_failed(self, gid: str, message: str) -> None:
        self._pending.discard(gid)
        self._error = message
        self._error_timer.start()
        self._layout()

    def show_error(self, message: str) -> None:
        self._error = message
        self._error_timer.start()
        self._layout()

    def _clear_error(self) -> None:
        self._error = ""
        self._layout()

    # --- Géométrie -----------------------------------------------------------------
    def _visible_rows(self) -> int:
        return min(len(self._tasks), self.MAX_ROWS)

    def _has_more(self) -> bool:
        return len(self._tasks) > self.MAX_ROWS

    def _box_h(self) -> int:
        rows = max(1, self._visible_rows()) + (1 if self._has_more() else 0)
        h = self.PAD_TOP + self.HEADER_H + rows * self.ROW_H + self.FOOTER_H + self.PAD_BOTTOM
        if self._error:
            h += self.ROW_H
        return h

    def _row_rect(self, i: int) -> QRect:
        y = self.PAD_TOP + self.HEADER_H + i * self.ROW_H
        return QRect(self.PAD_X - 6, y, self.W - 2 * self.PAD_X + 12, self.ROW_H)

    def _close_rect(self) -> QRect:
        return QRect(self.W - self.PAD_X - 16, self.PAD_TOP - 2, 20, 20)

    def _layout(self) -> None:
        self.setFixedSize(self.W, self._box_h() + TAIL_H)
        self.reposition()
        self.update()

    # --- Ouverture / placement --------------------------------------------------------
    def open_near(self, anchor: QWidget, activate: bool = True) -> None:
        self._anchor = anchor
        self._layout()
        self.show()
        self.raise_()
        if activate:
            self.activateWindow()
            self.setFocus()

    def dismiss(self) -> None:
        self.hide()

    def reposition(self) -> None:
        if self._anchor is None:
            return
        a = self._anchor
        pet_center = a.x() + a.width() // 2
        x, y = _clamp_to_screen(self, a, pet_center - self.W // 2, a.y() + TIP_INTO_PET - self.height())
        self.move(x, y)
        tail_x = max(5 * PX, min(pet_center - x, self.W - 5 * PX))
        if tail_x != self._tail_x:
            self._tail_x = tail_x
            self.update()

    # --- Rendu ---------------------------------------------------------------------------
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        box_h = self._box_h()
        paint_box(p, self.W, box_h)
        paint_tail(p, self._tail_x, box_h)

        # en-tête
        overdue = sum(1 for t in self._tasks if t["overdue"])
        p.setFont(pixel_font(22))
        p.setPen(PINK)
        p.drawText(self.PAD_X, self.PAD_TOP + 18, "Tâches du jour")
        p.setFont(pixel_font(18))
        p.setPen(ERROR_INK if overdue else MUTED_INK)
        summary = (f"{len(self._tasks)} à faire" + (f" · {overdue} en retard" if overdue else "")
                   if self._tasks else "")
        fm = QFontMetrics(p.font())
        p.drawText(self.W - self.PAD_X - 26 - fm.horizontalAdvance(summary), self.PAD_TOP + 17, summary)
        # ✕
        c = self._close_rect()
        p.setPen(INK)
        p.setFont(pixel_font(20))
        p.drawText(c, Qt.AlignmentFlag.AlignCenter, "x")
        # séparateur
        sep_y = self.PAD_TOP + self.HEADER_H - 6
        p.fillRect(QRect(self.PAD_X, sep_y, self.W - 2 * self.PAD_X, 2), BEVEL)

        font = pixel_font(20)
        fm = QFontMetrics(font)
        if not self._tasks:
            p.setFont(font)
            p.setPen(INK)
            p.drawText(self._row_rect(0), Qt.AlignmentFlag.AlignCenter, "Rien d'urgent aujourd'hui !")
        for i, task in enumerate(self._tasks[:self.MAX_ROWS]):
            r = self._row_rect(i)
            pending = task["gid"] in self._pending
            if i == self._hover and not pending:
                p.fillRect(r, HOVER_BG)
            paint_checkbox(p, r.x() + 6, r.y() + (self.ROW_H - 14) // 2, pending)

            label = task["due_label"]
            p.setFont(pixel_font(18))
            lfm = QFontMetrics(p.font())
            label_w = lfm.horizontalAdvance(label)
            p.setPen(ERROR_INK if task["overdue"] else MUTED_INK)
            p.drawText(r.right() - 6 - label_w, r.y() + 19, label)

            name_x = r.x() + 6 + self.CHECK_W
            name_w = r.right() - 6 - label_w - 12 - name_x
            f = QFont(font)
            f.setStrikeOut(pending)
            p.setFont(f)
            p.setPen(MUTED_INK if pending else INK)
            p.drawText(name_x, r.y() + 19, fm.elidedText(task["name"], Qt.TextElideMode.ElideRight, name_w))

        y_next = self.PAD_TOP + self.HEADER_H + max(1, self._visible_rows()) * self.ROW_H
        if self._has_more():
            p.setFont(font)
            p.setPen(PINK)
            p.drawText(self.PAD_X, y_next + 19, f"… et {len(self._tasks) - self.MAX_ROWS} autre(s) dans Asana")
            y_next += self.ROW_H
        if self._error:
            p.setFont(pixel_font(18))
            p.setPen(ERROR_INK)
            p.drawText(QRect(self.PAD_X, y_next, self.W - 2 * self.PAD_X, self.ROW_H),
                       Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine,
                       QFontMetrics(p.font()).elidedText(self._error, Qt.TextElideMode.ElideRight,
                                                         self.W - 2 * self.PAD_X))
            y_next += self.ROW_H

        p.setFont(pixel_font(16))
        p.setPen(MUTED_INK)
        p.drawText(self.PAD_X, y_next + 18, "case : terminer · nom : ouvrir · Échap : fermer")

    # --- Souris / clavier --------------------------------------------------------------
    def _row_at(self, pos) -> int:
        for i in range(self._visible_rows()):
            if self._row_rect(i).contains(pos):
                return i
        return -1

    def mouseMoveEvent(self, event) -> None:
        pos = event.position().toPoint()
        row = self._row_at(pos)
        clickable = row >= 0 or self._close_rect().contains(pos) or self._more_rect().contains(pos)
        self.setCursor(Qt.CursorShape.PointingHandCursor if clickable else Qt.CursorShape.ArrowCursor)
        if row != self._hover:
            self._hover = row
            self.update()

    def leaveEvent(self, event) -> None:
        if self._hover != -1:
            self._hover = -1
            self.update()
        super().leaveEvent(event)

    def _more_rect(self) -> QRect:
        if not self._has_more():
            return QRect()
        return self._row_rect(self.MAX_ROWS)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        if self._close_rect().contains(pos):
            self.dismiss()
            return
        if self._more_rect().contains(pos):
            QDesktopServices.openUrl(QUrl(ASANA_HOME))
            return
        row = self._row_at(pos)
        if row < 0:
            return
        task = self._tasks[row]
        if pos.x() < self._row_rect(row).x() + 6 + self.CHECK_W:
            if task["gid"] not in self._pending:
                self._pending.add(task["gid"])
                self.update()
                self.complete_requested.emit(task["gid"])
        elif task.get("permalink"):
            QDesktopServices.openUrl(QUrl(task["permalink"]))

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(event)