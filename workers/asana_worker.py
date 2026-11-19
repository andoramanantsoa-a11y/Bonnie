"""Étape 4 : Asana Worker (guide §3.3).

- Tâches qui te sont assignées, non terminées, dues aujourd'hui ou en retard
- Toutes les pages de résultats (pagination par next_page.offset)
- Espace de travail détecté tout seul si ASANA_WORKSPACE_GID est vide
- Échéance à la journée (due_on) ou à l'heure près (due_at)
- complete_task() s'exécute dans le thread du worker (l'interface ne gèle jamais)
"""
from datetime import date, datetime

import requests
from PyQt6.QtCore import pyqtSignal

from workers.base_worker import PollingWorker

API = "https://app.asana.com/api/1.0"
OPT_FIELDS = "name,due_on,due_at,permalink_url"


def classify(task: dict, now: datetime) -> dict | None:
    """Ajoute overdue / days_late / due_label, ou None si la tâche n'est pas
    due aujourd'hui (ou sans échéance)."""
    today = now.date()
    due_at, due_on = task.get("due_at"), task.get("due_on")
    if due_at:
        when = datetime.fromisoformat(due_at.replace("Z", "+00:00")).astimezone(now.tzinfo)
        due_date, overdue = when.date(), when < now
        time_label = when.strftime("%H:%M")
    elif due_on:
        due_date, time_label = date.fromisoformat(due_on), ""
        overdue = due_date < today
    else:
        return None
    if due_date > today:
        return None

    days_late = (today - due_date).days
    if days_late >= 2:
        label = f"en retard · {days_late} j"
    elif days_late == 1:
        label = "depuis hier"
    elif overdue:
        label = f"dépassée · {time_label}"
    else:
        label = f"aujourd'hui {time_label}".strip()

    return {
        "gid": task["gid"],
        "name": task.get("name") or "(sans titre)",
        "overdue": overdue,
        "days_late": days_late,
        "due_label": label,
        "permalink": task.get("permalink_url", ""),
        "sort_key": (0 if overdue else 1, due_date.isoformat(), due_at or ""),
    }


class AsanaWorker(PollingWorker):
    tasks_updated = pyqtSignal(list)        # tâches classées : en retard d'abord
    task_completed = pyqtSignal(str)        # gid
    complete_failed = pyqtSignal(str, str)  # gid, message
    status = pyqtSignal(str)                # infos (ex. espace de travail choisi)

    def __init__(self, settings, parent=None):
        super().__init__(settings.asana_poll_seconds, parent)
        self.token = settings.asana_token
        self.workspace = settings.asana_workspace_gid
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        })

    # --- Lecture ------------------------------------------------------------
    def poll(self) -> None:
        if not self.workspace:
            self.workspace = self._detect_workspace()

        raw, offset = [], None
        while True:
            params = {
                "assignee": "me",
                "workspace": self.workspace,   # obligatoire avec assignee
                "completed_since": "now",      # seulement les tâches non terminées
                "opt_fields": OPT_FIELDS,
                "limit": 100,
            }
            if offset:
                params["offset"] = offset
            resp = self.session.get(f"{API}/tasks", params=params, timeout=15)
            resp.raise_for_status()
            body = resp.json()
            raw.extend(body.get("data", []))
            offset = (body.get("next_page") or {}).get("offset")
            if not offset:
                break

        now = datetime.now().astimezone()
        tasks = [t for t in (classify(r, now) for r in raw) if t is not None]
        tasks.sort(key=lambda t: t["sort_key"])
        self.tasks_updated.emit(tasks)

    def _detect_workspace(self) -> str:
        resp = self.session.get(f"{API}/users/me", params={"opt_fields": "workspaces.name"}, timeout=15)
        resp.raise_for_status()
        workspaces = resp.json()["data"].get("workspaces", [])
        if not workspaces:
            raise RuntimeError("aucun espace de travail Asana trouvé pour ce compte")
        chosen = workspaces[0]
        others = ", ".join(f"{w['name']} ({w['gid']})" for w in workspaces[1:])
        msg = f"espace de travail : {chosen['name']} ({chosen['gid']})"
        if others:
            msg += f" — autres : {others}. Pour en changer, renseigne ASANA_WORKSPACE_GID."
        self.status.emit(msg)
        return chosen["gid"]

    # --- Actions (appelables depuis l'UI) ------------------------------------
    def complete_task(self, gid: str) -> None:
        self.submit(lambda: self._complete(gid))

    def _complete(self, gid: str) -> None:
        try:
            resp = self.session.put(f"{API}/tasks/{gid}", json={"data": {"completed": True}}, timeout=15)
            resp.raise_for_status()
        except Exception as exc:
            self.complete_failed.emit(gid, self.describe_error(exc))
            return
        self.task_completed.emit(gid)
        # un poll() suit automatiquement (file de commandes du PollingWorker)

    # --- Erreurs lisibles ------------------------------------------------------
    def describe_error(self, exc: Exception) -> str:
        if isinstance(exc, requests.HTTPError) and exc.response is not None:
            code = exc.response.status_code
            try:
                detail = exc.response.json()["errors"][0]["message"]
            except Exception:
                detail = ""
            if code == 401:
                return "Asana : token invalide ou expiré (ASANA_TOKEN)."
            if code == 403:
                return "Asana : accès refusé à cet espace de travail."
            if code == 404:
                return "Asana : introuvable (vérifie ASANA_WORKSPACE_GID)."
            if code == 429:
                return "Asana demande de ralentir, réessaie dans un instant."
            return f"Asana : erreur {code}" + (f" — {detail}" if detail else "")
        if isinstance(exc, requests.RequestException):
            return "Asana injoignable (connexion ?)."
        return f"Asana : {exc}"