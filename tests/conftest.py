from pathlib import Path
from types import SimpleNamespace

import pytest
from docker.errors import NotFound

from launcher.config import LABEL, Settings
from launcher.manager import Manager


class FakeContainer:
    def __init__(self, project, events, status="created"):
        self.project = project
        self.labels = {LABEL: project}
        self.status = status
        self.events = events
        self.image = SimpleNamespace(id="sha256:test-image")
        self.fail_stop = False

    def stop(self, timeout):
        self.events.append(("stop", self.project))
        if self.fail_stop:
            raise RuntimeError("Pysäytys epäonnistui")
        self.status = "exited"

    def start(self):
        self.events.append(("start", self.project))
        self.status = "running"

    def reload(self):
        pass

    def remove(self):
        self.events.append(("remove", self.project))

    def logs(self, tail):
        return b"model server log"


class FakeContainers:
    def __init__(self):
        self.items = {}
        self.events = []
        self.created = []

    def get(self, name):
        if name not in self.items:
            raise NotFound("missing")
        return self.items[name]

    def create(self, image, **kwargs):
        project = kwargs["labels"][LABEL]
        self.created.append((image, kwargs))
        container = FakeContainer(project, self.events)
        self.items[kwargs["name"]] = container
        return container


@pytest.fixture
def settings(tmp_path):
    return Settings(password="test-password-very-long", api_key="test-master-key-very-long",
                    session_secret="test-session-secret-very-long", hf_token="hf_test_secret",
                    data_dir=tmp_path / "state", hf_dir=tmp_path / "hf",
                    comfy_dir=tmp_path / "models", catalog_path=Path("config/models.json"))


@pytest.fixture
def manager(settings, monkeypatch):
    containers = FakeContainers()
    client = SimpleNamespace(containers=containers, images=SimpleNamespace(get=lambda image: image))
    manager = Manager(settings, client)
    monkeypatch.setattr(manager, "plan_download", lambda *args: ())
    yield manager
    manager.lock_file.close()
