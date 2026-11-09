"""Étape 6 : Claude Assistant (guide §3.5).

Mode "cli" : QProcess non bloquant sur `claude -p <prompt>`.
Mode "api" : SDK Anthropic (à exécuter dans un QThread).
"""
from PyQt6.QtCore import QObject, QProcess, pyqtSignal


class ClaudeClient(QObject):
    answered = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.process: QProcess | None = None

    def ask(self, prompt: str) -> None:
        if self.settings.claude_mode == "api":
            # TODO : implémenter via le SDK anthropic dans un QThread
            self.failed.emit("Mode API pas encore implémenté")
            return
        self._ask_cli(prompt)

    def _ask_cli(self, prompt: str) -> None:
        self.process = QProcess(self)
        self.process.finished.connect(self._on_finished)
        self.process.errorOccurred.connect(lambda e: self.failed.emit(str(e)))
        self.process.start("claude", ["-p", prompt])

    def _on_finished(self, exit_code: int, _status) -> None:
        out = bytes(self.process.readAllStandardOutput()).decode("utf-8", "replace").strip()
        err = bytes(self.process.readAllStandardError()).decode("utf-8", "replace").strip()
        if exit_code == 0:
            self.answered.emit(out)
        else:
            self.failed.emit(err or f"claude a quitté avec le code {exit_code}")
