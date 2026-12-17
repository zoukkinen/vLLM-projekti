from .config import Settings
from .manager import Manager


if __name__ == "__main__":
    manager = Manager(Settings.from_env())
    manager.prepare()
    print("Created three stopped environments. Use the web interface to download models.")
