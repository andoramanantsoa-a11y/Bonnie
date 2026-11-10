"""Étape 6 : Claude Assistant (guide §3.5) — mode CLI via `claude -p`.

- QProcess : non bloquant, s'intègre à la boucle Qt (pas besoin de QThread)
- La question passe par stdin : pas de problème de guillemets, de caractères
  spéciaux ni de longueur de ligne de commande sous Windows
- shutil.which() trouve aussi bien claude.exe (installeur natif) que
  claude.cmd (installation npm)
"""
import shutil

from PyQt6.QtCore import QCoreApplication, QObject, QProcess, QTimer, pyqtSignal


class ClaudeClient(QObject):
    started = pyqtSignal()
    answered = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.process: QProcess | None = None
        self._prompt = b""
        self._timed_out = False
        self._cancelled = False

        self._timeout = QTimer(self)
        self._timeout.setSingleShot(True)
        self._timeout.timeout.connect(self._on_timeout)

        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.cancel)

    # --- API publique ----------------------------------------------------
    @property
    def busy(self) -> bool:
        return self.process is not None

    def ask(self, prompt: str) -> None:
        prompt = prompt.strip()
        if not prompt or self.busy:
            return

        if self.settings.claude_mode != "cli":
            self.failed.emit("Seul le mode CLI est disponible pour l'instant (CLAUDE_MODE=cli).")
            return

        program = self.settings.claude_cli_path or shutil.which("claude")
        if not program:
            self.failed.emit(
                "Commande « claude » introuvable. Installe Claude Code "
                "ou renseigne CLAUDE_CLI_PATH dans .env."
            )
            return

        self._prompt = prompt.encode("utf-8")
        self._timed_out = self._cancelled = False

        proc = QProcess(self)
        proc.started.connect(self._on_started)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)
        self.process = proc

        args = ["-p"]
        # Personnalité (Bonnie) : remplace le system prompt par défaut de Claude Code
        if self.settings.persona_file.is_file():
            args += ["--system-prompt-file", str(self.settings.persona_file)]
        proc.start(program, args)
        self._timeout.start(self.settings.claude_timeout_seconds * 1000)
        self.started.emit()

    def cancel(self) -> None:
        if self.process is not None:
            self._cancelled = True
            self.process.kill()
            self.process.waitForFinished(1000)

    # --- Interne ---------------------------------------------------------
    def _on_started(self) -> None:
        self.process.write(self._prompt)
        self.process.closeWriteChannel()

    def _on_timeout(self) -> None:
        if self.process is not None:
            self._timed_out = True
            self.process.kill()

    def _release(self) -> QProcess | None:
        self._timeout.stop()
        proc, self.process = self.process, None
        if proc is not None:
            proc.deleteLater()
        return proc

    def _on_error(self, error: QProcess.ProcessError) -> None:
        # FailedToStart n'est pas suivi de finished : on termine ici.
        # Les autres erreurs (crash, kill) passent ensuite par _on_finished.
        if error == QProcess.ProcessError.FailedToStart:
            self._release()
            self.failed.emit("Impossible de lancer « claude ». Vérifie l'installation ou CLAUDE_CLI_PATH.")

    def _on_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        proc = self._release()
        if proc is None or self._cancelled:
            return

        out = bytes(proc.readAllStandardOutput().data()).decode("utf-8", "replace").strip()
        err = bytes(proc.readAllStandardError().data()).decode("utf-8", "replace").strip()

        if self._timed_out:
            self.failed.emit(f"Pas de réponse après {self.settings.claude_timeout_seconds} s, requête annulée.")
        elif exit_status == QProcess.ExitStatus.CrashExit:
            self.failed.emit("Le processus claude s'est arrêté brutalement.")
        elif exit_code == 0 and out:
            self.answered.emit(out)
        else:
            self.failed.emit(err or out or f"claude a quitté avec le code {exit_code}.")