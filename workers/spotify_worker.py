"""Étape 5 : Contrôleur Spotify (guide §3.4).

Notes :
- Redirect URI : http://127.0.0.1:8888/callback (localhost refusé par Spotify)
- Les commandes play/pause/skip nécessitent un compte Premium
- sp.audio_features() renvoie 403 pour les apps récentes -> pas de BPM natif
"""
import spotipy
from PyQt6.QtCore import pyqtSignal
from spotipy.oauth2 import SpotifyOAuth

from workers.base_worker import PollingWorker

SCOPE = "user-read-playback-state user-modify-playback-state"


class SpotifyWorker(PollingWorker):
    playback_updated = pyqtSignal(dict)  # {"is_playing", "title", "artist"}

    def __init__(self, settings, parent=None):
        super().__init__(settings.spotify_poll_seconds, parent)
        self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
            client_id=settings.spotify_client_id,
            client_secret=settings.spotify_client_secret,
            redirect_uri=settings.spotify_redirect_uri,
            scope=SCOPE,
            cache_path=".cache-spotify",
        ))

    def poll(self) -> None:
        current = self.sp.current_playback()
        if not current or not current.get("item"):
            self.playback_updated.emit({"is_playing": False, "title": "", "artist": ""})
            return
        item = current["item"]
        self.playback_updated.emit({
            "is_playing": current["is_playing"],
            "title": item["name"],
            "artist": ", ".join(a["name"] for a in item["artists"]),
        })

    # TODO : exposer toggle_play / next_track via un signal -> slot dans ce thread
