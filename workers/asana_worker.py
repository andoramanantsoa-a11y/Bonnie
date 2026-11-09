"""Étape 4 : Asana Worker (guide §3.3)."""
from datetime import date

import requests
from PyQt6.QtCore import pyqtSignal

from workers.base_worker import PollingWorker

API = "https://app.asana.com/api/1.0"


class AsanaWorker(PollingWorker):
    tasks_updated = pyqtSignal(list)   # tâches dues aujourd'hui ou en retard

    def __init__(self, settings, parent=None):
        super().__init__(settings.asana_poll_seconds, parent)
        self.token = settings.asana_token
        self.workspace = settings.asana_workspace_gid

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def poll(self) -> None:
        resp = requests.get(
            f"{API}/tasks",
            headers=self.headers,
            params={
                "assignee": "me",
                "workspace": self.workspace,  # obligatoire avec assignee
                "completed_since": "now",
                "opt_fields": "name,due_on,due_at",
            },
            timeout=15,
        )
        resp.raise_for_status()
        today = date.today().isoformat()
        tasks = [t for t in resp.json()["data"] if t.get("due_on") and t["due_on"] <= today]
        self.tasks_updated.emit(tasks)

    def complete_task(self, task_gid: str) -> None:
        # TODO : appeler depuis un thread (pas depuis l'UI directement)
        requests.put(
            f"{API}/tasks/{task_gid}",
            headers=self.headers,
            json={"data": {"completed": True}},
            timeout=15,
        ).raise_for_status()
