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

    def download(project, model, plan):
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
    with pytest.raises(RuntimeError, match="Another controller process"):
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
    assert "--max-model-len" not in config["command"]


def test_vllm_uses_automatic_context_and_qwen_tools(manager, tmp_path):
    (tmp_path / "config.json").write_text(json.dumps({
        "model_type": "qwen2", "max_position_embeddings": 32768,
    }))
    model = manager.catalog["vllm"][1]
    manager.create_container("vllm", model, str(tmp_path))
    container_config = manager.client.containers.created[-1][1]
    command = container_config["command"]
    assert command[command.index("--max-model-len") + 1] == "auto"
    assert "--enable-auto-tool-choice" in command
    assert command[command.index("--tool-call-parser") + 1] == "gpu_studio_qwen_hermes"
    assert command[command.index("--tool-parser-plugin") + 1] == "/gpu-studio/qwen_tool_parser.py"
    assert container_config["volumes"]["gpu-starter-state"] == {"bind": "/gpu-studio", "mode": "ro"}
    assert (manager.settings.data_dir / "qwen_tool_parser.py").is_file()
    override = json.loads(command[command.index("--hf-overrides") + 1])
    assert override["max_position_embeddings"] == 131072
    assert override["rope_parameters"]["rope_type"] == "yarn"

    manager.settings.max_model_len = 8192
    manager.create_container("vllm", model, str(tmp_path))
    command = manager.client.containers.created[-1][1]["command"]
    assert command[command.index("--max-model-len") + 1] == "8192"
    assert "--hf-overrides" not in command
    assert "--enable-auto-tool-choice" in command


def test_text_omni_uses_agent_defaults_and_diffusion_uses_its_own_options(manager, tmp_path):
    (tmp_path / "config.json").write_text(json.dumps({"model_type": "gpt_oss"}))
    model = {"repo": "openai/gpt-oss-20b"}
    manager.create_container("omni", model, str(tmp_path))
    command = manager.client.containers.created[-1][1]["command"]
    assert command[command.index("--max-model-len") + 1] == "auto"
    assert command[command.index("--tool-call-parser") + 1] == "openai"
    assert "--enable-auto-tool-choice" in command
    (tmp_path / "model_index.json").write_text("{}")
    manager.create_container("omni", model, str(tmp_path))
    command = manager.client.containers.created[-1][1]["command"]
    assert "--max-model-len" not in command
    assert "--enable-auto-tool-choice" not in command


def test_model_start_records_actual_context_length(manager, monkeypatch):
    monkeypatch.setattr(manager, "download", lambda *args: ("/hf/model", {}))
    monkeypatch.setattr(manager, "wait_ready", lambda *args: 81088)
    manager.submit("vllm", "qwen-small")
    wait_finished(manager)
    assert manager.snapshot()["context_length"] == 81088
    record = json.loads((manager.settings.data_dir / "last-run.json").read_text())
    assert record["context_length"] == 81088
    manager.submit()
    wait_finished(manager)
    assert manager.snapshot()["context_length"] is None


@pytest.mark.parametrize("repo", ["--help", "../test", "a/b/../../etc", "http://localhost", "a/b;id", "a/.."])
def test_invalid_repository_rejected(repo):
    with pytest.raises(ValueError):
        validate_repo(repo)


def test_huggingface_download_uses_fixed_revision(manager, monkeypatch):
    calls = []
    from huggingface_hub.hf_api import RepoSibling

    def info(*args, **kwargs):
        assert kwargs["files_metadata"]
        return SimpleNamespace(sha="a" * 40, siblings=[
            RepoSibling(name, size=1, blob_id=str(index) * 40)
            for index, name in enumerate(("config.json", "model.safetensors", "README.md", "pytorch_model.bin"))
        ])

    fake_api = SimpleNamespace(model_info=info)
    monkeypatch.setattr("launcher.manager.HfApi", lambda **kwargs: fake_api)
    monkeypatch.setattr(manager, "plan_download", Manager.plan_download.__get__(manager))
    monkeypatch.setattr(manager.storage, "check", lambda *args: None)

    def download(repo, file, **kwargs):
        calls.append((file, kwargs["revision"]))
        return "/tmp/download"

    monkeypatch.setattr("launcher.manager.hf_hub_download", download)
    path, revisions = manager.download("vllm", manager.catalog["vllm"][0])
    assert calls == [("config.json", "a" * 40), ("model.safetensors", "a" * 40)]
    assert path.endswith("/snapshots/" + "a" * 40)
    assert revisions["Qwen/Qwen2.5-1.5B-Instruct"] == "a" * 40
