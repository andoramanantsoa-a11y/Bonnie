"""Base commune des workers de polling (communication par pyqtSignal uniquement)."""
from PyQt6.QtCore import QThread, pyqtSignal


class PollingWorker(QThread):
    error = pyqtSignal(str)

    def __init__(self, interval_seconds: int, parent=None):
        super().__init__(parent)
        self.interval_ms = interval_seconds * 1000
        self._running = True

    def poll(self) -> None:
        """À implémenter : appel réseau + emit des signaux."""
        raise NotImplementedError

    def run(self) -> None:
        while self._running:
            try:
                self.poll()
            except Exception as exc:  # ne jamais tuer le thread sur une erreur réseau
                self.error.emit(f"{type(self).__name__}: {exc}")
            self.msleep(self.interval_ms)

    def stop(self) -> None:
        self._running = False
        self.wait()
