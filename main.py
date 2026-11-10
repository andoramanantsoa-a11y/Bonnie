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

    for w in workers:
        w.start()
    app.aboutToQuit.connect(lambda: [w.stop() for w in workers])

    # TODO Étapes 4 et 7 : Asana, Gmail
    # from workers.asana_worker import AsanaWorker
    # asana = AsanaWorker(settings)
    # asana.tasks_updated.connect(pet.on_asana_tasks)
    # asana.start()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())