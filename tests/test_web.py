import httpx
import pytest
from fastapi.testclient import TestClient

from launcher.web import create_app


@pytest.fixture
def client(settings, manager):
    with TestClient(create_app(settings, manager)) as client:
        yield client


def login(client, settings):
    result = client.post("/api/login", json={"password": settings.password})
    assert result.status_code == 200
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "SameSite=strict" in result.headers["set-cookie"]
    return {"X-CSRF-Token": result.json()["csrf"]}


def test_credentials_status_logs_and_commands_require_login(client):
    for path in ("/api/connections", "/api/status", "/api/catalog", "/api/logs/vllm", "/api/storage"):
        assert client.get(path).status_code == 401
    assert client.post("/api/stop").status_code == 401
    assert client.get("/comfy/").status_code == 401
    assert client.get("/v1/models").status_code == 401


def test_csrf_required_for_start_and_stop(client, settings):
    headers = login(client, settings)
    assert client.post("/api/stop").status_code == 403
    assert client.post("/api/start", json={"project": "omni", "model_id": "flux-dev"}).status_code == 403
    assert client.post("/api/logout", headers=headers).status_code == 200
    assert client.get("/api/connections").status_code == 401


def test_storage_policy_and_mutations_require_csrf(client, settings):
    headers = login(client, settings)
    data = client.get("/api/storage").json()
    assert data["automatic"] is False
    assert data["volumes"][0]["reserve"] == 10 * 1024**3
    assert client.post("/api/storage/policy", json={"enabled": True}).status_code == 403
    assert client.post("/api/storage/delete", json={"repo": "Qwen/model"}).status_code == 403
    response = client.post("/api/storage/policy", json={"enabled": True}, headers=headers)
    assert response.status_code == 200 and response.json()["automatic"] is True
    assert client.get("/api/storage").json()["automatic"] is True
    response = client.post("/api/storage/delete", json={"repo": "../../tmp"}, headers=headers)
    assert response.status_code == 400


def test_login_throttling(client):
    for _ in range(8):
        response = client.post("/api/login", json={"password": "wrong"})
        assert response.status_code == 401
        assert response.json() == {"detail": "Incorrect password.", "error_key": "invalid_password", "error_params": {}}
    response = client.post("/api/login", json={"password": "wrong"})
    assert response.status_code == 429
    seconds = int(response.headers["Retry-After"])
    assert 1 <= seconds <= 60
    assert response.json()["error_key"] == "login_rate_limit"
    assert response.json()["error_params"] == {"seconds": seconds}


def test_successful_login_clears_past_failures(client, settings):
    for _ in range(7):
        assert client.post("/api/login", json={"password": "wrong"}).status_code == 401
    login(client, settings)
    assert client.post("/api/login", json={"password": "wrong"}).status_code == 401


def test_api_keys_are_distinct_and_do_not_expose_master(client, settings):
    login(client, settings)
    result = client.get("/api/connections")
    keys = [value["key"] for value in result.json().values()]
    assert len(set(keys)) == 3
    assert settings.api_key not in result.text
    assert settings.hf_token not in client.get("/api/catalog").text


def test_inactive_api_returns_503_with_valid_key(client, settings):
    assert client.get("/v1/models", headers={"Authorization": "Bearer " + settings.key_for("vllm")}).status_code == 503


def test_wrong_project_key_cannot_access_active_api(client, settings, manager):
    manager.update(project="omni", phase="ready")
    assert client.get("/v1/models", headers={"Authorization": "Bearer " + settings.key_for("vllm")}).status_code == 503


def test_comfy_cookie_mutation_rejects_foreign_origin(client, settings, manager):
    login(client, settings)
    manager.update(project="comfyui", phase="ready")
    response = client.post("/comfy/prompt", headers={"Origin": "http://malicious.example"}, json={})
    assert response.status_code == 403


def test_api_proxy_keeps_body_and_does_not_forward_secrets(client, settings, manager, monkeypatch):
    manager.update(project="vllm", phase="ready")
    seen = []
    original = httpx.AsyncClient

    def handler(request):
        seen.append(request)
        assert request.headers.get("authorization") is None
        assert request.headers.get("cookie") is None
        assert request.url.host == "gpu-starter-vllm"
        return httpx.Response(200, stream=httpx.ByteStream(b'data: {"ok":true}\n\ndata: [DONE]\n\n'),
                              headers={"content-type": "text/event-stream"})

    monkeypatch.setattr("launcher.web.httpx.AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    response = client.post("/v1/chat/completions", headers={"Authorization": "Bearer " + settings.key_for("vllm")},
                           json={"model": "test", "stream": True})
    assert response.status_code == 200
    assert "[DONE]" in response.text
    assert seen[0].read() == b'{"model":"test","stream":true}'


def test_websocket_rejects_missing_authentication(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/comfy/ws"):
            pass
