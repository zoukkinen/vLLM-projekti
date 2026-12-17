from .config import Settings
from .manager import Manager


if __name__ == "__main__":
    manager = Manager(Settings.from_env())
    manager.prepare()
    print("Kolme ympäristöä luotu pysäytettyinä. Mallit ladataan käyttöliittymästä.")
