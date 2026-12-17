import json
import socket
import threading

from fastapi.testclient import TestClient

from launcher.updates import HostUpdater, UpdaterUnavailable
from launcher.web import create_app


VERSION = "v0.1.0-alpha.9"
CURRENT = {"version": "v0.1.0-alpha.8", "commit": "a" * 40}


class FakeUpdater:
    job = None
    available = True

    def request(self, action, version=None):
        if not self.available:
            raise UpdaterUnavailable
        if action == "start":
            self.job = {"id": "test-job", "version": version, "phase": "queued", "busy": True,
                        "internal": "/root/private"}
        response = {"job": self.job}
        if action == "check":
            response["release"] = {"version": VERSION, "notes": "<script>notes</script>",
                                   "url": f"https://github.com/zoukkinen/vLLM-projekti/releases/tag/{VERSION}"}
        return response


def sign_in(client, settings):
    response = client.post("/api/login", json={"password": settings.password})
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf"]}


def test_update_routes_require_admin_and_serialize_mutations(settings, manager, tmp_path):
    settings.updater_enabled = True
    metadata = tmp_path / "release.json"
    metadata.write_text(json.dumps(CURRENT))
    updater = FakeUpdater()
    with TestClient(create_app(settings, manager, updater=updater, release_path=metadata),
                    client=("127.0.0.1", 50000)) as client:
        assert client.get("/healthz").json() == {"status": "ok", "mode": "gpu", **CURRENT}
        assert client.get("/api/updates/status").status_code == 401
        assert client.post("/api/updates/check").status_code == 401
        assert client.post("/api/updates", json={"version": VERSION}).status_code == 401
        headers = sign_in(client, settings)
        assert client.post("/api/updates/check").status_code == 403
        assert client.post("/api/updates", json={"version": VERSION}).status_code == 403
        assert client.post("/api/updates/check", headers=headers).json()["release"]["version"] == VERSION
        assert client.post("/api/updates", json={"version": "../release"}, headers=headers).status_code == 422

        assert manager.operation.acquire(blocking=False)
        try:
            assert client.post("/api/updates", json={"version": VERSION}, headers=headers).status_code == 409
        finally:
            manager.operation.release()

        container = manager.create_container("vllm", manager.catalog["vllm"][0])
        container.start()
        response = client.post("/api/updates", json={"version": VERSION}, headers=headers)
        assert response.status_code == 409 and response.json()["error_key"] == "update_model_active"
        assert updater.job is None
        container.stop(timeout=30)
        response = client.post("/api/updates", json={"version": VERSION}, headers=headers)
        assert response.status_code == 202
        assert response.json()["job"] == {"id": "test-job", "version": VERSION, "phase": "queued", "busy": True}
        assert client.get("/api/updates/status").json() == response.json()
        for path, data in (
            ("/api/start", {"project": "vllm", "model_id": "qwen-small"}),
            ("/api/stop", None),
            ("/api/storage/policy", {"enabled": True}),
        ):
            result = client.post(path, headers=headers, json=data)
            assert result.status_code == 409 and result.json()["error_key"] == "update_busy"
        updater.job["busy"] = False
        assert client.post("/api/storage/policy", headers=headers, json={"enabled": True}).status_code == 200


def test_configured_unavailable_updater_fails_closed(settings, manager):
    settings.updater_enabled = True
    updater = FakeUpdater()
    updater.available = False
    with TestClient(create_app(settings, manager, updater=updater)) as client:
        headers = sign_in(client, settings)
        status = client.get("/api/updates/status").json()
        assert status["configured"] and not status["available"]
        response = client.post("/api/stop", headers=headers)
        assert response.status_code == 503
        assert response.json()["error_key"] == "update_unavailable"


def test_updater_unconfigured_leaves_existing_operation_available(settings, manager):
    with TestClient(create_app(settings, manager)) as client:
        headers = sign_in(client, settings)
        status = client.get("/api/updates/status").json()
        assert not status["configured"] and not status["available"]
        assert client.post("/api/storage/policy", headers=headers, json={"enabled": True}).status_code == 200


def test_host_client_sends_one_framed_request(tmp_path):
    path = tmp_path / "updater.sock"
    seen = []
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(path))
        server.listen(1)

        def serve():
            peer, _ = server.accept()
            with peer, peer.makefile("rb") as stream:
                seen.append(json.loads(stream.readline()))
                peer.sendall(b'{"job":null}\n')

        task = threading.Thread(target=serve)
        task.start()
        try:
            assert HostUpdater(path).request("start", VERSION) == {"job": None}
        finally:
            task.join(5)
        assert seen == [{"action": "start", "version": VERSION}]
