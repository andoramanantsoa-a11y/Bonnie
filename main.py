import sys

from PyQt6.QtWidgets import QApplication

from pet.config import settings
from pet.window import PetWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    pet = PetWindow(settings)
    pet.show()
    workers = []

    # Étape 5 : Spotify (seulement si les identifiants sont renseignés dans .env)
    if settings.spotify_client_id and settings.spotify_client_secret:
        from workers.spotify_worker import SpotifyWorker
        spotify = SpotifyWorker(settings)
        pet.attach_spotify(spotify)
        spotify.error.connect(lambda msg: print(f"[spotify] {msg}"))
        workers.append(spotify)

    # Étape 4 : Asana (seulement si le token est renseigné dans .env)
    if settings.asana_token:
        from workers.asana_worker import AsanaWorker
        asana = AsanaWorker(settings)
        pet.attach_asana(asana)
        asana.status.connect(lambda msg: print(f"[asana] {msg}"))
        asana.error.connect(lambda msg: print(f"[asana] {msg}"))
        workers.append(asana)
        print("[asana] activé")
    else:
        print("[asana] désactivé : ASANA_TOKEN absent du .env")

    for w in workers:
        w.start()
    app.aboutToQuit.connect(lambda: [w.stop() for w in workers])

    # TODO Étape 7 : Gmail

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())