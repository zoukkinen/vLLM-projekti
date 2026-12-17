"""Local UI preview without Docker or model downloads."""

import time
from types import SimpleNamespace

from docker.errors import NotFound

from .messages import Message
from .config import LABEL, PROJECTS
from .manager import Manager


class DemoContainer:
    def __init__(self, project, registry):
        self.project = project
        self.registry = registry
        self.labels = {LABEL: project}
        self.status = "created"
        self.image = SimpleNamespace(id="demo:no-real-image")

    def start(self):
        self.status = "running"

    def stop(self, timeout=30):
        self.status = "exited"

    def reload(self):
        pass

    def remove(self):
        self.registry.pop(f"gpu-starter-{self.project}", None)


class DemoContainers:
    def __init__(self):
        self.items = {}

    def get(self, name):
        try:
            return self.items[name]
        except KeyError as exc:
            raise NotFound("The preview container does not exist.") from exc


class DemoManager(Manager):
    is_demo = True

    def __init__(self, settings, delay=0.8):
        self.delay = delay
        containers = DemoContainers()
        super().__init__(settings, client=SimpleNamespace(containers=containers))
        for project in PROJECTS:
            self.create_container(project, self.catalog[project][0])

    def ensure_image(self, project):
        pass

    def create_container(self, project, model, model_path=None):
        containers = self.client.containers.items
        container = DemoContainer(project, containers)
        containers[f"gpu-starter-{project}"] = container
        return container

    def plan_download(self, project, model):
        return ()

    def download(self, project, model, plan=None):
        self.update(message=Message("demo_download", "Preview: simulating a model download. No files are downloaded."))
        time.sleep(self.delay)
        if model.get("repo") == "demo/fail":
            raise RuntimeError(Message("demo_download_failed", "Preview test error: the model download failed."))
        return "/demo/model", {"demo": "no-download"}

    def wait_ready(self, project, container):
        time.sleep(self.delay)

    def logs(self, project):
        if project not in PROJECTS:
            raise ValueError(Message("unknown_environment", "Unknown environment."))
        container = self.get_container(project)
        return (f"[PREVIEW] {project}: {container.status}\n"
                "Status and startup are simulated without GPU containers or hardware.")

    def close(self):
        with self.operation:
            self.stop_all()
        self.lock_file.close()
