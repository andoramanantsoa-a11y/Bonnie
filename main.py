import sys

from PyQt6.QtWidgets import QApplication

from pet.config import settings
from pet.window import PetWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    pet = PetWindow(settings)
    pet.show()

    # TODO Étape 4-7 : démarrer les workers et brancher leurs signaux
    # from workers.asana_worker import AsanaWorker
    # asana = AsanaWorker(settings)
    # asana.tasks_updated.connect(pet.on_asana_tasks)
    # asana.start()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
