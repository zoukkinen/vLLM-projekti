import json
import hashlib
import socket
import threading

import pytest

from scripts import update_host


OLD = {"version": "v0.1.0-alpha.7", "commit": "a" * 40, "image_id": "sha256:old",
       "image": "gpu-studio-launcher:old"}
NEW = {"version": "v0.1.0-alpha.8", "commit": "b" * 40, "image_id": "sha256:new",
       "image": "gpu-studio-launcher:new"}


@pytest.fixture
def updater(tmp_path):
    root, data = tmp_path / "install", tmp_path / "state"
    root.mkdir()
    data.mkdir()
    (data / "ipc").mkdir()
    (root / "config").mkdir()
    (root / "config/models.json").write_text('{"local": true}')
    (root / ".env").write_text("HTTP_PORT=8080")
    for filename in update_host.COMPOSE_FILES:
        (root / filename).write_text("services: {}\n")
    config = {"root": str(root), "mode": "gpu", "channel": "alpha",
              "compose_sha256": {name: update_host.digest(root / name) for name in update_host.COMPOSE_FILES},
              "catalog_sha256": "stock-catalog-hash"}
    instance = update_host.HostUpdater(data, config)
    update_host.write_json(instance.journal, {"installed": OLD, "job": None})
    return instance


class Docker:
    def __init__(self, updater, fail_health=False):
        self.updater = updater
        self.active = OLD
        self.fail_health = fail_health
        self.actions = []
        self.model = ""
        self.images = {item["image"]: item for item in (OLD, NEW)}

    def __call__(self, args, timeout=30):
        self.actions.append(args)
        if args[:2] == ["docker", "ps"]:
            return self.model
        if args[:3] == ["docker", "image", "inspect"]:
            return self.images[args[-1]]["image_id"]
        if args[:2] == ["docker", "inspect"]:
            return self.active["image_id"]
        if args[:2] == ["docker", "exec"]:
            data = self.active | {"mode": "gpu", "status": "ok"}
            if self.fail_health and self.active == NEW:
                data["commit"] = OLD["commit"]
            return json.dumps(data)
        if "ps" in args:
            return "container"
        if "up" in args:
            assert {"--no-build", "--wait", "--no-deps", "--force-recreate"}.issubset(args)
            assert args[-1] == "launcher"
            config = update_host.read_json(self.updater.override)
            self.active = self.images[config["services"]["launcher"]["image"]]
            return ""
        raise AssertionError(args)


def job(updater, phase="queued", **extra):
    update_host.write_json(updater.journal, {"installed": OLD, "job": {
        "id": "test", "version": NEW["version"], "phase": phase, "busy": True, "previous": OLD, **extra,
    }})


@pytest.mark.parametrize("fail_health", [False, True])
def test_cutover_or_restore_previous_image(updater, monkeypatch, fail_health):
    docker = Docker(updater, fail_health)
    updater.run = docker
    monkeypatch.setattr(updater, "stage", lambda *_args: NEW)
    job(updater)
    updater.update("test", NEW["version"])
    state = updater.public_state()
    assert state["job"]["busy"] is False
    assert "previous" not in state["job"] and "target" not in state["job"]
    assert state["job"]["phase"] == ("rolled_back" if fail_health else "complete")
    assert docker.active == (OLD if fail_health else NEW)
    assert (updater.root / ".env").read_text() == "HTTP_PORT=8080"
    assert (updater.root / "config/models.json").read_text() == '{"local": true}'
    assert not any("down" in args for args in docker.actions)


def test_queued_worker_does_not_replace_an_active_model(updater):
    docker = Docker(updater)
    docker.model = "running"
    updater.run = docker
    job(updater)
    updater.update("test", NEW["version"])
    assert updater.public_state()["job"]["error"] == "update_model_active"
    assert updater.public_state()["job"]["busy"] is False
    assert not any("up" in args for args in docker.actions)


def test_duplicate_start_is_idempotent_and_durable(updater, monkeypatch):
    updater.run = Docker(updater)
    queued = []

    class Thread:
        def __init__(self, *, target, args, daemon):
            self.args = args

        def start(self):
            state = update_host.read_json(updater.journal)
            assert state["job"]["phase"] == "queued"
            queued.append(self.args)

    monkeypatch.setattr(update_host.threading, "Thread", Thread)
    first = updater.start(NEW["version"])
    assert updater.start(NEW["version"]) == first
    with pytest.raises(update_host.UpdateError, match="update_busy"):
        updater.start("v0.1.0-alpha.9")
    assert queued == [(first["job"]["id"], NEW["version"])]


@pytest.mark.parametrize("phase", ["preparing", "restarting", "rolling_back"])
def test_restart_recovers_journal_state(updater, phase):
    docker = Docker(updater)
    updater.run = docker
    updater.set_image(NEW["image"])
    docker.active = NEW
    job(updater, phase, target=NEW)
    updater.recover()
    state = updater.public_state()
    assert state["job"]["busy"] is False
    assert state["job"]["phase"] == {"preparing": "failed", "restarting": "complete", "rolling_back": "rolled_back"}[phase]


@pytest.mark.parametrize("custom", [False, True])
def test_stage_builds_with_stock_or_custom_catalog(updater, tmp_path, monkeypatch, custom):
    stage = tmp_path / "candidate"
    stage.mkdir()
    stock = b'{"stock": 1}'
    next_catalog = b'{"stock": 2}'
    original = updater.root / "config/models.json"
    if not custom:
        original.write_bytes(stock)
    updater.config["catalog_sha256"] = hashlib.sha256(stock).hexdigest()

    def prepare(version, directory, progress):
        assert version == NEW["version"]
        progress("downloading")
        (directory / "config").mkdir()
        (directory / "config/models.json").write_bytes(next_catalog)
        for name in update_host.COMPOSE_FILES:
            (directory / name).write_bytes((updater.root / name).read_bytes())
        return NEW

    def fake_run(args, timeout=30):
        if args[:2] == ["docker", "info"]:
            return str(updater.data)
        if args[:2] == ["docker", "build"]:
            assert (stage / "config/models.json").read_bytes() == (original.read_bytes() if custom else next_catalog)
            return ""
        assert args[:3] == ["docker", "image", "inspect"]
        return NEW["image_id"]

    monkeypatch.setattr(updater.source, "stage", prepare)
    updater.run = fake_run
    job(updater)
    assert updater.stage(NEW["version"], stage, "test")["image_id"] == NEW["image_id"]


def test_concurrent_compose_edit_is_rejected(updater):
    (updater.root / updater.compose_file).write_text("unexpected edit")
    with pytest.raises(update_host.UpdateError, match="update_local_changes"):
        updater.assert_baseline()


def test_release_check_uses_installed_compose_fingerprints(updater, monkeypatch):
    def latest(installed, *, compose_sha256):
        assert installed == OLD["version"]
        assert compose_sha256 == updater.config["compose_sha256"]
        return {"version": NEW["version"]}

    monkeypatch.setattr(updater.source, "latest", latest)
    assert updater.check()["release"]["version"] == NEW["version"]
    updater.check_lock.acquire()
    try:
        with pytest.raises(update_host.UpdateError, match="update_busy"):
            updater.check()
    finally:
        updater.check_lock.release()


def test_unix_socket_serves_status_and_rejects_unexpected_arguments(updater):
    endpoint = updater.ipc / "updater.sock"
    with update_host.Server(str(endpoint), update_host.RequestHandler) as server:
        server.updater = updater
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            for request, expected in (
                ({"action": "status"}, {"job": None, "installed": OLD["version"]}),
                ({"action": "status", "path": "/tmp"}, {"error": "update_invalid_request"}),
            ):
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                    client.settimeout(4)
                    client.connect(str(endpoint))
                    client.sendall(json.dumps(request).encode() + b"\n")
                    with client.makefile("rb") as stream:
                        assert json.loads(stream.readline()) == expected
        finally:
            server.shutdown()
            worker.join()
