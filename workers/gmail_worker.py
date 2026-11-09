"""Étape 7 : Facteur Gmail (guide §3.6)."""
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from PyQt6.QtCore import pyqtSignal

from workers.base_worker import PollingWorker

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


class GmailWorker(PollingWorker):
    new_mail = pyqtSignal(dict)  # {"id", "from", "subject", "snippet"}

    def __init__(self, settings, parent=None):
        super().__init__(settings.gmail_poll_seconds, parent)
        self.settings = settings
        self.service = None
        self._seen: set[str] = set()

    def _auth(self):
        creds = None
        token = self.settings.gmail_token_path
        if token.exists():
            creds = Credentials.from_authorized_user_file(str(token), SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.settings.gmail_credentials_path), SCOPES
                )
                creds = flow.run_local_server(port=0)
            token.write_text(creds.to_json())
        return build("gmail", "v1", credentials=creds)

    def poll(self) -> None:
        if self.service is None:
            self.service = self._auth()

        result = self.service.users().messages().list(
            userId="me", q=self.settings.gmail_query, maxResults=10
        ).execute()

        for msg in result.get("messages", []):
            if msg["id"] in self._seen:
                continue
            self._seen.add(msg["id"])
            full = self.service.users().messages().get(
                userId="me", id=msg["id"], format="metadata",
                metadataHeaders=["From", "Subject"],
            ).execute()
            headers = {h["name"]: h["value"] for h in full["payload"]["headers"]}
            self.new_mail.emit({
                "id": msg["id"],
                "from": headers.get("From", ""),
                "subject": headers.get("Subject", ""),
                "snippet": full.get("snippet", ""),
            })
