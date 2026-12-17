from dataclasses import replace
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest
import yaml

from launcher.config import Settings
from launcher.demo import DemoManager
from launcher.web import create_app


def test_cpu_profile_has_no_host_control_or_gpu_access():
    cpu = yaml.safe_load(Path("compose.cpu.yaml").read_text())
    gpu = yaml.safe_load(Path("compose.yaml").read_text())
    launcher = cpu["services"]["launcher"]
    assert set(cpu["services"]) == {"launcher"}
    assert cpu["name"] != gpu["name"]
    assert launcher["environment"]["DEMO_MODE"] == "true"
    assert launcher["environment"]["HF_TOKEN"] == ""
    assert launcher["volumes"] == ["state:/data"]
    assert all(key not in launcher for key in ("devices", "gpus", "privileged", "deploy", "cap_add"))
    assert cpu["volumes"]["state"]["name"] != gpu["volumes"]["state"]["name"]
    assert gpu["services"]["launcher"]["environment"]["DEMO_MODE"] == "false"


def test_cpu_environment_selects_demo_without_docker_or_downloads(settings, monkeypatch):
    for key, value in (("ADMIN_PASSWORD", settings.password), ("API_KEY", settings.api_key),
                       ("SESSION_SECRET", settings.session_secret), ("DEMO_MODE", "true")):
        monkeypatch.setenv(key, value)
    loaded = replace(Settings.from_env(), data_dir=settings.data_dir, catalog_path=settings.catalog_path)
    assert loaded.demo_mode is True
    monkeypatch.setattr("launcher.manager.docker.from_env", lambda **kwargs: pytest.fail("CPU mode accessed Docker"))
    monkeypatch.setattr("launcher.manager.hf_hub_download", lambda *args, **kwargs: pytest.fail("CPU mode downloaded a model"))
    app = create_app(settings=loaded)
    with TestClient(app) as client:
        manager = app.state.manager
        assert isinstance(manager, DemoManager)
        assert client.get("/healthz").json() == {"status": "ok", "mode": "demo"}
        assert client.get("/api/status").status_code == 401
        login = client.post("/api/login", json={"password": settings.password})
        headers = {"X-CSRF-Token": login.json()["csrf"]}
        assert client.get("/api/catalog").json()["demo"] is True
        assert client.post("/api/start", headers=headers, json={"project": "vllm", "model_id": "qwen-small"}).status_code == 202
        deadline = time.monotonic() + 5
        while manager.state["busy"] and time.monotonic() < deadline:
            time.sleep(.05)
        assert manager.snapshot()["phase"] == "ready"
        assert list(manager.snapshot()["containers"].values()).count("running") == 1
    assert manager.lock_file.closed
    assert all(container.status != "running" for container in manager.client.containers.items.values())
