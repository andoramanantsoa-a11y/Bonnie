"""Effet « machine à écrire » pour un QTextBrowser, Markdown compris.

Principe : la réponse est mise en page entièrement dès le départ (taille finale
connue, rien ne saute), mais tout le texte est rendu transparent. Les caractères
retrouvent ensuite leur format d'origine un par un ; les derniers révélés
apparaissent en fondu, ce qui donne un rendu plus doux qu'un simple
lettre-par-lettre.
"""
from typing import Callable

from PyQt6.QtCore import QElapsedTimer, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QTextBrowser

# Valeurs par défaut (style doux). Le style rétro utilise fade_chars=0 : chaque
# lettre apparaît d'un coup, comme dans les vieux jeux.
FADE_CHARS = 8           # nb de caractères en cours d'apparition (fondu)
MIN_CHARS_PER_S = 55     # vitesse minimale
MAX_DURATION_S = 3.5     # une longue réponse accélère pour ne pas dépasser cette durée


class Typewriter(QObject):
    finished = pyqtSignal()

    def __init__(self, browser: QTextBrowser, parent=None, *,
                 fade_chars: int = FADE_CHARS,
                 min_chars_per_s: float = MIN_CHARS_PER_S,
                 max_duration_s: float = MAX_DURATION_S,
                 format_hook: Callable[[QTextDocument], None] | None = None):
        super().__init__(parent)
        self.browser = browser
        self.fade_chars = fade_chars
        self.min_chars_per_s = min_chars_per_s
        self.max_duration_s = max_duration_s
        # appelé juste après la mise en page du Markdown (ex. imposer une police pixel)
        self.format_hook = format_hook
        self._timer = QTimer(self, interval=16)
        self._timer.timeout.connect(self._tick)
        self._clock = QElapsedTimer()
        self._fragments: list[tuple[int, int, QTextCharFormat]] = []
        self._total = 0
        self._shown = 0      # caractères entièrement révélés
        self._cps = min_chars_per_s
        self._active = False
        self._generation = 0  # invalide un démarrage différé devenu obsolète

    @property
    def running(self) -> bool:
        return self._active

    # --- API ------------------------------------------------------------------
    def start(self, markdown: str, delay_ms: int = 0) -> None:
        """Met en page tout de suite (texte invisible), puis commence à écrire
        après delay_ms (ex. le temps que la zone de réponse s'agrandisse)."""
        self._timer.stop()
        self._generation += 1
        self.browser.setMarkdown(markdown)
        doc = self.browser.document()
        if self.format_hook is not None:
            self.format_hook(doc)

        # formats d'origine, fragment par fragment (+ format des lignes de liste,
        # qui donne la couleur des puces)
        self._fragments = []
        self._list_blocks: list[tuple[int, QTextCharFormat]] = []
        block = doc.begin()
        while block.isValid():
            if block.textList() is not None:
                self._list_blocks.append((block.position(), QTextCharFormat(block.charFormat())))
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid():
                    start = frag.position()
                    self._fragments.append((start, start + frag.length(), QTextCharFormat(frag.charFormat())))
                it += 1
            block = block.next()

        self._total = max(0, doc.characterCount() - 1)
        self._cps = max(self.min_chars_per_s, self._total / self.max_duration_s)
        self._shown = 0

        # tout invisible (texte ET fond, ex. le fond gris du `code`), fragment par
        # fragment : sélectionner tout le document toucherait aussi le format des
        # paragraphes, qui sert à dessiner les puces des listes
        cursor = QTextCursor(doc)
        for start, end, fmt in self._fragments:
            hidden = QTextCharFormat(fmt)
            hidden.setForeground(QColor(0, 0, 0, 0))
            hidden.setBackground(QColor(0, 0, 0, 0))
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(hidden)
        for pos, fmt in self._list_blocks:  # puces invisibles jusqu'à leur ligne
            hidden = QTextCharFormat(fmt)
            hidden.setForeground(QColor(0, 0, 0, 0))
            cursor.setPosition(pos)
            cursor.setBlockCharFormat(hidden)
        self.browser.verticalScrollBar().setValue(0)

        self._active = True
        generation = self._generation
        QTimer.singleShot(delay_ms, lambda: self._begin(generation))

    def _begin(self, generation: int) -> None:
        if generation != self._generation or not self._active:
            return
        self._clock.start()
        self._timer.start()

    def skip(self) -> None:
        """Affiche tout immédiatement."""
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        self._restore(self._shown, self._total, alpha=None)
        self._shown = self._total
        self.finished.emit()

    def stop(self) -> None:
        self.skip()

    # --- Interne ----------------------------------------------------------------
    def _tick(self) -> None:
        head = self._clock.elapsed() / 1000 * self._cps  # position de la « tête d'écriture »
        fade = self.fade_chars
        solid_end = min(self._total, int(head) - fade)
        if solid_end > self._shown:
            self._restore(self._shown, solid_end, alpha=None)
            self._shown = solid_end

        # fondu : plus un caractère est loin derrière la tête, plus il est opaque
        if fade > 0:
            for i in range(max(self._shown, 0), min(self._total, int(head) + 1)):
                alpha = max(0.0, min(1.0, (head - i) / fade))
                self._restore(i, i + 1, alpha=alpha)

        self._follow(min(self._total, int(head)))
        if self._shown >= self._total:
            self._active = False
            self._timer.stop()
            self.finished.emit()

    def _restore(self, a: int, b: int, alpha: float | None) -> None:
        """Rend aux caractères [a, b) leur format d'origine (avec opacité alpha)."""
        if b <= a:
            return
        doc = self.browser.document()
        cursor = QTextCursor(doc)
        default_text = self.browser.palette().text().color()
        for start, end, fmt in self._fragments:
            lo, hi = max(a, start), min(b, end)
            if lo >= hi:
                continue
            f = QTextCharFormat(fmt)
            if alpha is not None:
                color = QColor(fmt.foreground().color()) if fmt.hasProperty(
                    QTextCharFormat.Property.ForegroundBrush) else QColor(default_text)
                color.setAlphaF(color.alphaF() * alpha)
                f.setForeground(color)
                if fmt.hasProperty(QTextCharFormat.Property.BackgroundBrush):
                    bg = QColor(fmt.background().color())
                    bg.setAlphaF(bg.alphaF() * alpha)
                    f.setBackground(bg)
            cursor.setPosition(lo)
            cursor.setPosition(hi, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(f)

        # puce d'une ligne de liste : apparaît avec le premier caractère de la ligne
        for pos, fmt in self._list_blocks:
            if a <= pos < b:
                f = QTextCharFormat(fmt)
                if alpha is not None:
                    color = QColor(fmt.foreground().color()) if fmt.hasProperty(
                        QTextCharFormat.Property.ForegroundBrush) else QColor(default_text)
                    color.setAlphaF(color.alphaF() * alpha)
                    f.setForeground(color)
                cursor.setPosition(pos)
                cursor.setBlockCharFormat(f)

    def _follow(self, pos: int) -> None:
        """Fait défiler pour garder la tête d'écriture visible (réponses longues)."""
        cursor = QTextCursor(self.browser.document())
        cursor.setPosition(pos)
        bottom = self.browser.cursorRect(cursor).bottom()
        view_h = self.browser.viewport().height()
        if bottom > view_h - 6:
            bar = self.browser.verticalScrollBar()
            bar.setValue(bar.value() + bottom - view_h + 12)