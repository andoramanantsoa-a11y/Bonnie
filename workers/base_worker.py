"""Base commune des workers de polling (communication par pyqtSignal uniquement).

- poll() est appelé toutes les `interval_seconds`
- submit(fn) permet à l'interface d'exécuter une action DANS le thread du worker
  (ex : pause Spotify, terminer une tâche Asana) sans jamais bloquer l'UI ;
  un poll() suit juste après pour rafraîchir l'état
- stop() est immédiat, même avec un intervalle de 5 minutes
"""
import queue
import time
from typing import Callable

from PyQt6.QtCore import QThread, pyqtSignal

REFRESH_AFTER_COMMAND_S = 0.3


class PollingWorker(QThread):
    error = pyqtSignal(str)

    def __init__(self, interval_seconds: int, parent=None):
        super().__init__(parent)
        self.interval_s = float(interval_seconds)
        self._commands: queue.Queue[Callable[[], None] | None] = queue.Queue()
        self._running = True

    # --- À implémenter -----------------------------------------------------
    def poll(self) -> None:
        """Appel réseau + emit des signaux."""
        raise NotImplementedError

    def describe_error(self, exc: Exception) -> str:
        """Message lisible pour l'utilisateur (surchargeable)."""
        return f"{type(self).__name__} : {exc}"

    # --- API thread-safe ---------------------------------------------------
    def submit(self, fn: Callable[[], None]) -> None:
        """Exécute fn dans le thread du worker (appelable depuis l'UI)."""
        self._commands.put(fn)

    def stop(self) -> None:
        self._running = False
        self._commands.put(None)  # réveille la boucle immédiatement
        self.wait(3000)

    # --- Boucle ------------------------------------------------------------
    def _safe(self, fn: Callable[[], None]) -> None:
        try:
            fn()
        except Exception as exc:  # ne jamais tuer le thread sur une erreur réseau
            self.error.emit(self.describe_error(exc))

    def run(self) -> None:
        next_poll = 0.0
        while self._running:
            if time.monotonic() >= next_poll:
                self._safe(self.poll)
                next_poll = time.monotonic() + self.interval_s

            try:
                cmd = self._commands.get(timeout=max(0.0, next_poll - time.monotonic()))
            except queue.Empty:
                continue
            if cmd is None or not self._running:
                break
            self._safe(cmd)
            next_poll = time.monotonic() + REFRESH_AFTER_COMMAND_S