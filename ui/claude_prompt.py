"""Bulle de dialogue rétro de Bonnie (style « vieux RPG »), ouverte au double-clic.

Trois temps :
  1. un simple champ de saisie au-dessus de Bonnie (Entrée pour envoyer)
  2. une petite bulle avec trois points qui sautillent pendant qu'elle réfléchit
  3. une boîte de dialogue où la réponse s'écrit lettre par lettre, police pixel

Dans la boîte de réponse :
  - clic / Entrée / Espace : affiche tout de suite le texte, puis ferme
  - Échap : ferme   · clic droit ou Ctrl+C : copier la réponse
  - molette : faire défiler une réponse longue
"""
import time

from PyQt6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QKeySequence, QPainter, QTextBlockFormat,
    QTextCharFormat, QTextCursor, QTextDocument, QTextFormat,
)
from PyQt6.QtWidgets import QApplication, QLineEdit, QMenu, QTextBrowser, QWidget

from ui.retro import (
    ERROR_INK, FONT_PX, INK, PINK, PX, TAIL_H, TIP_INTO_PET,
    paint_arrow, paint_box, paint_tail, pixel_font,
)
from ui.typewriter import Typewriter

HEADING_PX = 24
CODE_BG = QColor(234, 236, 242)
KEYWORD_INK = QColor(214, 40, 104)   # **gras** -> mot mis en couleur (rose de Bonnie, foncé)

INPUT_W, INPUT_H = 340, 52
DOTS_W, DOTS_H = 84, 48
ANSWER_W = 410
ANSWER_MAX_TEXT_H = 300
PAD_X, PAD_TOP, PAD_BOTTOM = 22, 16, 28   # PAD_BOTTOM laisse la place à la flèche ▼

TYPE_MIN_CHARS_PER_S = 40   # vitesse « vieux jeu »
TYPE_MAX_DURATION_S = 5.0   # une longue réponse accélère pour ne pas dépasser ça


class ClaudePrompt(QWidget):
    submitted = pyqtSignal(str)

    MODE_HIDDEN, MODE_INPUT, MODE_THINKING, MODE_ANSWER = range(4)

    def __init__(self, name: str = "Bonnie", parent=None):
        super().__init__(parent, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.name = name
        self.mode = self.MODE_HIDDEN
        self._anchor: QWidget | None = None
        self._busy = False
        self._raw_answer = ""
        self._is_error = False
        self._box_w, self._box_h = INPUT_W, INPUT_H
        self._tail_x = INPUT_W // 2
        self._flash = ""          # petit message temporaire (« Copié ! »)

        # 1. Champ de saisie
        self.input = QLineEdit(self)
        self.input.setFont(pixel_font())
        self.input.setPlaceholderText(f"Demande quelque chose à {name}…")
        self.input.setStyleSheet(
            "QLineEdit { background: transparent; border: none; color: rgb(40,44,56);"
            " selection-background-color: rgb(236,64,122); selection-color: white; }")
        self.input.returnPressed.connect(self._submit)
        self.input.installEventFilter(self)

        # 3. Zone de réponse
        self.text = QTextBrowser(self)
        self.text.setOpenExternalLinks(True)
        self.text.setFrameShape(QTextBrowser.Shape.NoFrame)
        self.text.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text.setStyleSheet("QTextBrowser { background: transparent; border: none; color: rgb(40,44,56); }")
        self.text.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.text.viewport().installEventFilter(self)
        self.text.document().setDocumentMargin(0)
        self.typewriter = Typewriter(
            self.text, self, fade_chars=0,
            min_chars_per_s=TYPE_MIN_CHARS_PER_S, max_duration_s=TYPE_MAX_DURATION_S,
            format_hook=self._pixelize,
        )
        self.typewriter.finished.connect(self.update)

        # animations « image par image » (points, flèche)
        self._anim = QTimer(self, interval=60)
        self._anim.timeout.connect(self.update)

        self._set_mode(self.MODE_HIDDEN)

    # --- API utilisée par PetWindow ------------------------------------------------
    def open_near(self, anchor: QWidget) -> None:
        """Double-clic sur Bonnie : champ de saisie (ou bulle de réflexion si elle réfléchit)."""
        self._anchor = anchor
        if self._busy:
            self._set_mode(self.MODE_THINKING)
        else:
            self.input.clear()
            self._set_mode(self.MODE_INPUT)
        self.show()
        self.raise_()
        self.activateWindow()
        if self.mode == self.MODE_INPUT:
            self.input.setFocus()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy:
            self._set_mode(self.MODE_THINKING)
            self.show()

    def show_answer(self, text: str) -> None:
        self._show_text(text, error=False)

    def show_error(self, message: str) -> None:
        self._show_text(message, error=True)

    def dismiss(self) -> None:
        self.typewriter.skip()
        self._set_mode(self.MODE_HIDDEN)

    def reposition(self) -> None:
        if self._anchor is None:
            return
        a = self._anchor
        area = a.screen().availableGeometry()
        pet_center = a.x() + a.width() // 2
        x = pet_center - self.width() // 2
        x = max(area.left(), min(x, area.left() + area.width() - self.width()))
        y = max(area.top(), a.y() + TIP_INTO_PET - self.height())
        self.move(x, y)
        tail_x = max(5 * PX, min(pet_center - x, self._box_w - 5 * PX))
        if tail_x != self._tail_x:
            self._tail_x = tail_x
            self.update()

    # --- Modes ------------------------------------------------------------------------
    def _set_mode(self, mode: int) -> None:
        self.mode = mode
        self.input.setVisible(mode == self.MODE_INPUT)
        self.text.setVisible(mode == self.MODE_ANSWER)
        if mode == self.MODE_HIDDEN:
            self._anim.stop()
            self.hide()
            return
        if mode == self.MODE_INPUT:
            self._resize_box(INPUT_W, INPUT_H)
            self.input.setGeometry(PAD_X, (INPUT_H - 28) // 2, INPUT_W - 2 * PAD_X, 28)
        elif mode == self.MODE_THINKING:
            self._resize_box(DOTS_W, DOTS_H)
        self._anim.start()
        self.reposition()
        self.update()

    def _resize_box(self, w: int, h: int) -> None:
        self._box_w, self._box_h = w, h
        self.setFixedSize(w, h + TAIL_H)

    def _show_text(self, text: str, error: bool) -> None:
        self._busy = False
        self._is_error = error
        self._raw_answer = text
        if error:
            self.typewriter.start(text.replace("*", "\\*").replace("_", "\\_"))  # texte brut
        else:
            self.typewriter.start(text)

        # taille finale connue tout de suite : rien ne bouge pendant l'écriture
        text_w = ANSWER_W - 2 * PAD_X
        doc = self.text.document()
        doc.setTextWidth(text_w)
        text_h = min(int(doc.size().height()) + 2, ANSWER_MAX_TEXT_H)
        self._resize_box(ANSWER_W, PAD_TOP + text_h + PAD_BOTTOM)
        self.text.setGeometry(PAD_X, PAD_TOP, text_w, text_h)

        self._set_mode(self.MODE_ANSWER)
        self.show()
        self.raise_()
        self.setFocus()  # pour Entrée / Espace / Échap (sans voler le focus d'une autre appli)

    def _pixelize(self, doc: QTextDocument) -> None:
        """Après la mise en page Markdown : tout en police pixel, encre sombre."""
        doc.setDefaultFont(pixel_font())
        doc.setDocumentMargin(0)
        cursor = QTextCursor(doc)
        block = doc.begin()
        while block.isValid():
            size = HEADING_PX if block.blockFormat().headingLevel() > 0 else FONT_PX
            in_code_block = block.blockFormat().hasProperty(QTextFormat.Property.BlockCodeFence)
            next_is_code = block.next().isValid() and block.next().blockFormat().hasProperty(
                QTextFormat.Property.BlockCodeFence)
            # un peu d'air entre les paragraphes ; les lignes d'une liste ou d'un
            # bloc de code restent serrées, et le bloc de code a un fond gris continu
            spacing = QTextBlockFormat()
            if in_code_block:
                spacing.setBottomMargin(0 if next_is_code else 8)
                spacing.setBackground(CODE_BG)
            else:
                spacing.setBottomMargin(2 if block.textList() is not None else 8)
            cursor.setPosition(block.position())
            cursor.mergeBlockFormat(spacing)
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid():
                    fmt = QTextCharFormat(frag.charFormat())
                    font = QFont(fmt.font())
                    is_code = font.fixedPitch() or "mono" in font.family().lower() \
                        or "courier" in font.family().lower()
                    font.setFamily(pixel_font().family())
                    font.setPixelSize(size)
                    font.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
                    fmt.setFont(font)
                    if not fmt.isAnchor():
                        if self._is_error:
                            fmt.setForeground(ERROR_INK)
                        elif fmt.fontWeight() >= QFont.Weight.DemiBold.value:
                            # VT323 n'a pas de gras : comme dans les vieux RPG,
                            # les mots importants sont en couleur
                            fmt.setForeground(KEYWORD_INK)
                        else:
                            fmt.setForeground(INK)
                    if is_code and not in_code_block:
                        fmt.setBackground(CODE_BG)
                    cursor.setPosition(frag.position())
                    cursor.setPosition(frag.position() + frag.length(), QTextCursor.MoveMode.KeepAnchor)
                    cursor.setCharFormat(fmt)
                it += 1
            block = block.next()

    # --- Actions ----------------------------------------------------------------------
    def _submit(self) -> None:
        text = self.input.text().strip()
        if text and not self._busy:
            self.submitted.emit(text)

    def _advance(self) -> None:
        """Comme dans un jeu : d'abord tout afficher, puis fermer."""
        if self.typewriter.running:
            self.typewriter.skip()
        else:
            self.dismiss()

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._raw_answer)
        self._flash = "Copié !"
        self.update()
        QTimer.singleShot(1200, self._clear_flash)

    def _clear_flash(self) -> None:
        self._flash = ""
        self.update()

    def _context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setFont(pixel_font())
        menu.setStyleSheet(
            "QMenu { background: rgb(250,250,248); color: rgb(40,44,56); border: 3px solid rgb(40,44,56); }"
            "QMenu::item { padding: 4px 16px; } QMenu::item:selected { background: rgb(236,64,122); color: white; }")
        menu.addAction("Copier la réponse", self._copy)
        menu.addAction("Fermer", self.dismiss)
        menu.exec(global_pos)

    # --- Souris / clavier ---------------------------------------------------------------
    def mousePressEvent(self, event) -> None:
        if self.mode != self.MODE_ANSWER:
            return super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.RightButton:
            self._context_menu(event.globalPosition().toPoint())
        elif event.button() == Qt.MouseButton.LeftButton:
            self._advance()

    def eventFilter(self, obj, event) -> bool:
        text = getattr(self, "text", None)  # des événements arrivent pendant la construction
        if text is not None and obj is text.viewport() and event.type() == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.RightButton:
                self._context_menu(event.globalPosition().toPoint())
            else:
                self._advance()
            return True
        if obj is getattr(self, "input", None) and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.dismiss()
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        elif self.mode == self.MODE_ANSWER and event.key() in (
                Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._advance()
        elif self.mode == self.MODE_ANSWER and event.matches(QKeySequence.StandardKey.Copy):
            self._copy()
        else:
            super().keyPressEvent(event)

    # --- Rendu ------------------------------------------------------------------------
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        paint_box(p, self._box_w, self._box_h)
        paint_tail(p, self._tail_x, self._box_h)
        t = time.monotonic()

        if self.mode == self.MODE_THINKING:
            # trois points qui sautent l'un après l'autre (par pas de 4 px, façon pixel art)
            active = int(t * 6) % 4
            size = 2 * PX
            x0 = self._box_w // 2 - (3 * size + 2 * 6) // 2
            for i in range(3):
                lift = PX if i == active else 0
                p.fillRect(QRect(x0 + i * (size + 6), self._box_h // 2 - size // 2 - lift, size, size), PINK)

        elif self.mode == self.MODE_ANSWER:
            if not self.typewriter.running:
                bob = 3 if int(t * 2.5) % 2 else 0  # la flèche ▼ sautille
                paint_arrow(p, self._box_w - PAD_X - 6, self._box_h - PAD_BOTTOM + 8 + bob,
                            ERROR_INK if self._is_error else PINK)
            if self._flash:
                p.setFont(pixel_font(18))
                p.setPen(PINK)
                p.drawText(PAD_X, self._box_h - 12, self._flash)