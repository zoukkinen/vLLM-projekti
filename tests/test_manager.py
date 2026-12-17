import json
import threading
import time
from types import SimpleNamespace

import pytest

from launcher.config import LABEL, validate_repo
from launcher.manager import BusyError, Manager
from conftest import FakeContainer


def wait_finished(manager):
    deadline = time.monotonic() + 3
    while manager.state["busy"] and time.monotonic() < deadline:
        time.sleep(.01)
    assert not manager.state["busy"]


def test_switch_stops_old_before_download_or_start(manager, monkeypatch):
    containers = manager.client.containers
    containers.items["gpu-starter-vllm"] = FakeContainer("vllm", containers.events, "running")

    def download(project, model):
        assert all(c.status != "running" for c in containers.items.values())
        containers.events.append(("download", project))
        return "/hf/model", {"test": "revision"}

    monkeypatch.setattr(manager, "download", download)
    monkeypatch.setattr(manager, "wait_ready", lambda *args: None)
    manager.submit("omni", "flux-schnell")
    wait_finished(manager)
    assert containers.events == [("stop", "vllm"), ("download", "omni"), ("start", "omni")]
    assert manager.snapshot()["phase"] == "ready"
    record = json.loads((manager.settings.data_dir / "last-run.json").read_text())
    assert record["image_id"] == "sha256:test-image"
    assert manager.settings.hf_token not in json.dumps(record)


def test_failed_stop_prevents_new_environment(manager, monkeypatch):
    old = FakeContainer("vllm", manager.client.containers.events, "running")
    old.fail_stop = True
    manager.client.containers.items["gpu-starter-vllm"] = old
    monkeypatch.setattr(manager, "download", lambda *args: pytest.fail("download called"))
    manager.submit("omni", "flux-schnell")
    wait_finished(manager)
    assert manager.state["phase"] == "error"
    assert not manager.client.containers.created


def test_parallel_start_is_rejected(manager, monkeypatch):
    entered, release = threading.Event(), threading.Event()

    def download(*args):
        entered.set()
        assert release.wait(3)
        return "/hf/model", {}

    monkeypatch.setattr(manager, "download", download)
    monkeypatch.setattr(manager, "wait_ready", lambda *args: None)
    manager.submit("vllm", "qwen-small")
    assert entered.wait(1)
    try:
        with pytest.raises(BusyError):
            manager.submit("omni", "flux-schnell")
    finally:
        release.set()
        wait_finished(manager)
    assert len(manager.client.containers.created) == 1


def test_readiness_failure_stops_new_container_and_redacts_secret(manager, monkeypatch):
    monkeypatch.setattr(manager, "download", lambda *args: ("/hf/model", {}))

    def fail(*args):
        raise RuntimeError(manager.settings.hf_token)

    monkeypatch.setattr(manager, "wait_ready", fail)
    manager.submit("vllm", "qwen-small")
    wait_finished(manager)
    assert manager.state["phase"] == "error"
    assert manager.settings.hf_token not in manager.state["error"]
    assert manager.client.containers.items["gpu-starter-vllm"].status == "exited"


def test_unowned_container_is_not_stopped_or_removed(manager):
    container = FakeContainer("vllm", manager.client.containers.events, "running")
    container.labels = {}
    manager.client.containers.items["gpu-starter-vllm"] = container
    with pytest.raises(RuntimeError):
        manager.stop_all()
    assert not manager.client.containers.events


def test_second_controller_rejected(manager):
    with pytest.raises(RuntimeError, match="Toinen hallintaprosessi"):
        Manager(manager.settings, manager.client)


def test_prepare_creates_three_stopped_containers_without_host_ports(manager):
    manager.prepare()
    assert len(manager.client.containers.created) == 3
    for image, config in manager.client.containers.created:
        assert "ports" not in config
        assert config["restart_policy"] == {"Name": "no"}
        assert config["device_requests"][0]["Count"] == 1
    assert all(c.status == "created" for c in manager.client.containers.items.values())


def test_omni_has_explicit_entrypoint(manager):
    manager.create_container("omni", manager.catalog["omni"][0], "/hf/snapshot")
    _, config = manager.client.containers.created[-1]
    assert config["entrypoint"] == ["vllm", "serve"]
    assert "--omni" in config["command"]


@pytest.mark.parametrize("repo", ["--help", "../test", "a/b/../../etc", "http://localhost", "a/b;id", "a/.."])
def test_invalid_repository_rejected(repo):
    with pytest.raises(ValueError):
        validate_repo(repo)


def test_huggingface_download_uses_fixed_revision(manager, monkeypatch):
    calls = []
    fake_api = SimpleNamespace(model_info=lambda *args, **kwargs: SimpleNamespace(sha="fixed-sha"),
                               list_repo_files=lambda *args, **kwargs: ["config.json", "model.safetensors", "README.md", "pytorch_model.bin"])
    monkeypatch.setattr("launcher.manager.HfApi", lambda **kwargs: fake_api)

    def download(repo, file, **kwargs):
        calls.append((file, kwargs["revision"]))
        return "/tmp/download"

    monkeypatch.setattr("launcher.manager.hf_hub_download", download)
    path, revisions = manager.download("vllm", manager.catalog["vllm"][0])
    assert calls == [("config.json", "fixed-sha"), ("model.safetensors", "fixed-sha")]
    assert path.endswith("/snapshots/fixed-sha")
    assert revisions["Qwen/Qwen2.5-1.5B-Instruct"] == "fixed-sha"
