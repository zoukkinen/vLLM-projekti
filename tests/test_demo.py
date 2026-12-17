import time

import pytest
from fastapi.testclient import TestClient

from launcher.demo import DemoManager
from launcher.web import create_app


@pytest.fixture
def demo(settings, monkeypatch):
    monkeypatch.setattr("launcher.manager.docker.from_env", lambda **kwargs: pytest.fail("Demo must not connect to Docker"))
    monkeypatch.setattr("launcher.manager.hf_hub_download", lambda *args, **kwargs: pytest.fail("Demo must not download files"))
    manager = DemoManager(settings, delay=.01)
    yield manager
    with manager.operation:
        pass
    manager.lock_file.close()


def finish(manager):
    deadline = time.monotonic() + 2
    while manager.state["busy"] and time.monotonic() < deadline:
        time.sleep(.01)
    assert not manager.state["busy"]


def test_demo_switches_one_environment_at_a_time(demo):
    for project, model in (("vllm", "qwen-small"), ("omni", "flux-schnell"), ("comfyui", "flux-schnell-fp8")):
        demo.submit(project, model)
        finish(demo)
        state = demo.snapshot()
        assert state["phase"] == "ready"
        assert list(state["containers"].values()).count("running") == 1
        assert state["containers"][project] == "running"
    demo.submit()
    finish(demo)
    assert all(value != "running" for value in demo.snapshot()["containers"].values())


def test_demo_failure_can_be_retried(demo):
    demo.submit("vllm", custom_repo="demo/fail")
    finish(demo)
    failed = demo.snapshot()
    assert failed["phase"] == "error"
    assert failed["message_key"] == "operation_failed"
    assert failed["error_key"] == "demo_download_failed"
    demo.submit("vllm", "qwen-small")
    finish(demo)
    ready = demo.snapshot()
    assert ready["phase"] == "ready"
    assert ready["message_key"] == "environment_ready"
    assert ready["error"] is None and "error_key" not in ready
    assert "PREVIEW" in demo.logs("vllm")


def test_demo_uses_real_login_but_never_proxies_model_requests(demo, settings):
    with TestClient(create_app(settings, demo)) as client:
        assert client.get("/api/catalog").status_code == 401
        assert client.post("/api/login", json={"password": "wrong"}).status_code == 401
        response = client.post("/api/login", json={"password": settings.password})
        headers = {"X-CSRF-Token": response.json()["csrf"]}
        assert client.get("/api/catalog").json()["demo"] is True
        assert client.post("/api/start", json={"project": "vllm", "model_id": "qwen-small"}, headers=headers).status_code == 202
        finish(demo)
        key = client.get("/api/connections").json()["vllm"]["key"]
        assert client.get("/v1/models", headers={"Authorization": "Bearer " + key}).status_code == 501
        assert client.get("/comfy/").status_code == 501
