"""Étape 5 : Contrôleur Spotify (guide §3.4).

Notes :
- Redirect URI : http://127.0.0.1:8888/callback (localhost refusé par Spotify)
- Première utilisation : le navigateur s'ouvre pour autoriser l'app, le jeton
  est ensuite gardé dans .cache-spotify (ignoré par git)
- Les commandes play/pause/suivant nécessitent un compte Premium
- sp.audio_features() renvoie 403 pour les apps récentes -> pas de BPM natif
"""
import requests
import spotipy
from PyQt6.QtCore import pyqtSignal
from spotipy.exceptions import SpotifyException
from spotipy.oauth2 import SpotifyOAuth

from pet.config import ROOT_DIR
from workers.base_worker import PollingWorker

SCOPE = "user-read-playback-state user-modify-playback-state"

EMPTY = {
    "is_playing": False, "title": "", "artist": "",
    "progress_ms": 0, "duration_ms": 0, "cover_url": "",
}


class SpotifyWorker(PollingWorker):
    # {"is_playing", "title", "artist", "progress_ms", "duration_ms", "cover_url"}
    playback_updated = pyqtSignal(dict)
    cover_loaded = pyqtSignal(str, bytes)  # (url, image)

    def __init__(self, settings, parent=None):
        super().__init__(settings.spotify_poll_seconds, parent)
        self.sp = spotipy.Spotify(
            auth_manager=SpotifyOAuth(
                client_id=settings.spotify_client_id,
                client_secret=settings.spotify_client_secret,
                redirect_uri=settings.spotify_redirect_uri,
                scope=SCOPE,
                cache_path=str(ROOT_DIR / ".cache-spotify"),
                open_browser=True,
            ),
            requests_timeout=10,
            retries=1,
            status_retries=1,
        )
        self._last: dict = dict(EMPTY)
        self._cover_url = ""

    # --- Lecture de l'état ---------------------------------------------------
    def poll(self) -> None:
        current = self.sp.current_playback(additional_types="episode")
        item = (current or {}).get("item")
        if not item:
            self._emit(dict(EMPTY))
            return

        if item.get("type") == "episode":  # podcast
            artist = item.get("show", {}).get("name", "")
            images = item.get("images") or item.get("show", {}).get("images", [])
        else:
            artist = ", ".join(a["name"] for a in item.get("artists", []))
            images = item.get("album", {}).get("images", [])

        # images triées de la plus grande à la plus petite : on prend la plus
        # petite qui fait au moins 64 px
        cover = next((i["url"] for i in reversed(images) if (i.get("width") or 64) >= 64), "")

        self._emit({
            "is_playing": bool(current.get("is_playing")),
            "title": item.get("name", ""),
            "artist": artist,
            "progress_ms": current.get("progress_ms") or 0,
            "duration_ms": item.get("duration_ms") or 0,
            "cover_url": cover,
        })

    def _emit(self, info: dict) -> None:
        self._last = info
        self.playback_updated.emit(info)
        url = info["cover_url"]
        if url and url != self._cover_url:
            self._cover_url = url
            try:
                resp = requests.get(url, timeout=10)
                resp.raise_for_status()
                self.cover_loaded.emit(url, resp.content)
            except requests.RequestException:
                pass  # pas de pochette : le lecteur garde son icône par défaut

    # --- Commandes (appelables depuis l'UI) ----------------------------------
    def toggle_play(self) -> None:
        self.submit(self._toggle)

    def next_track(self) -> None:
        self.submit(self.sp.next_track)

    def previous_track(self) -> None:
        self.submit(self.sp.previous_track)

    def _toggle(self) -> None:
        if self._last.get("is_playing"):
            self.sp.pause_playback()
        else:
            self.sp.start_playback()

    # --- Erreurs lisibles ----------------------------------------------------
    def describe_error(self, exc: Exception) -> str:
        if isinstance(exc, SpotifyException):
            reason = (getattr(exc, "reason", "") or "").upper()
            if reason == "PREMIUM_REQUIRED":
                return "Les commandes nécessitent Spotify Premium."
            if reason == "NO_ACTIVE_DEVICE" or exc.http_status == 404:
                return "Aucun appareil actif : lance une musique sur Spotify d'abord."
            if exc.http_status == 401:
                return "Session Spotify expirée : supprime .cache-spotify et relance."
            if exc.http_status == 429:
                return "Spotify demande de ralentir, réessaie dans un instant."
            return f"Spotify : {exc.msg}"
        if isinstance(exc, requests.RequestException):
            return "Spotify injoignable (connexion ?)."
        return f"Spotify : {exc}"