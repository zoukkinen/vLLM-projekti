#!/usr/bin/env python3
"""Install or run the host-side GPU Studio update service."""

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
import uuid

if __package__:
    from .update_release import (
        COMPOSE_FILES, MANIFEST_FILENAME, ReleaseError, ReleaseSource, read_manifest, valid_version, version_key,
    )
else:
    from update_release import (
        COMPOSE_FILES, MANIFEST_FILENAME, ReleaseError, ReleaseSource, read_manifest, valid_version, version_key,
    )


DATA = Path("/var/lib/gpu-studio-updater")
SERVICE = "gpu-studio-updater.service"
SOCKET_DIR = Path("/run/gpu-studio-updater")
REPOSITORY = "zoukkinen/vLLM-projekti"
AUTH_ENV = Path("/etc/gpu-studio-updater.env")
LOG = logging.getLogger("gpu-studio-updater")
HEALTH_SCRIPT = """
import json
from urllib.request import urlopen
base = "http://127.0.0.1:8080"
with urlopen(base + "/healthz", timeout=5) as response:
    health = json.load(response)
for path in ("/", "/static/app.js", "/static/i18n.js"):
    with urlopen(base + path, timeout=5) as response:
        if not response.read(1):
            raise RuntimeError("Empty launcher response")
print(json.dumps(health))
"""
UNIT = f"""[Unit]
Description=GPU Studio host updater
After=docker.service
Requires=docker.service

[Service]
Type=simple
EnvironmentFile=-/etc/gpu-studio-updater.env
ExecStart=/usr/bin/python3 {DATA}/update_host.py serve
Restart=on-failure
UMask=0077

[Install]
WantedBy=multi-user.target
"""


class UpdateError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def write_json(path, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        pending = Path(file.name)
        try:
            json.dump(value, file)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
            os.replace(pending, path)
            descriptor = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        finally:
            pending.unlink(missing_ok=True)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(args, timeout=30):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=timeout).stdout.strip()


def now():
    return datetime.now(timezone.utc).isoformat()


class HostUpdater:
    def __init__(self, data, config, *, source=None, run=command):
        self.data = Path(data)
        self.config = config
        self.root = Path(config["root"])
        self.ipc = self.data / "ipc"
        self.override = self.data / "compose.json"
        self.journal = self.data / "state.json"
        self.mode = config["mode"]
        self.project = "gpu-starter-cpu" if self.mode == "demo" else "gpu-starter"
        self.compose_file = "compose.cpu.yaml" if self.mode == "demo" else "compose.yaml"
        self.source = source or ReleaseSource(REPOSITORY, config["channel"])
        self.run = run
        self.lock = threading.RLock()
        self.check_lock = threading.Lock()

    def compose(self, *args, override=True, timeout=30):
        base = ["docker", "compose", "--project-name", self.project,
                "--project-directory", str(self.root), "--env-file", str(self.root / ".env"),
                "-f", str(self.root / self.compose_file)]
        if override:
            base += ["-f", str(self.override)]
        return self.run([*base, *args], timeout=timeout)

    def set_image(self, image):
        write_json(self.override, {"services": {"launcher": {
            "image": image,
            "environment": {"GPU_STUDIO_UPDATER": "1"},
            "volumes": [{"type": "bind", "source": str(self.ipc), "target": str(SOCKET_DIR),
                         "read_only": True, "bind": {"create_host_path": False}}],
        }}})

    def image_id(self, reference):
        return self.run(["docker", "image", "inspect", "--format", "{{.Id}}", reference])

    def running_image(self, *, override=True):
        container = self.compose("ps", "--status", "running", "-q", "launcher", override=override)
        if not container or "\n" in container:
            raise UpdateError("update_state_unavailable")
        return container, self.run(["docker", "inspect", "--format", "{{.Image}}", container])

    def healthy(self, expected, *, override=True):
        container, actual = self.running_image(override=override)
        if actual != expected["image_id"]:
            raise UpdateError("update_state_unavailable")
        health = json.loads(self.run(["docker", "exec", container, "python", "-c", HEALTH_SCRIPT]))
        if any(health.get(key) != value for key, value in {
            "status": "ok", "mode": self.mode, "version": expected["version"], "commit": expected["commit"],
        }.items()):
            raise UpdateError("update_state_unavailable")

    def assert_idle(self):
        for project in ("vllm", "omni", "comfyui"):
            rows = self.run(["docker", "ps", "-a", "--filter", f"name=^/gpu-starter-{project}$",
                             "--format", "{{.State}}"])
            if any(state not in {"created", "exited", "dead"} for state in rows.splitlines()):
                raise UpdateError("update_model_active")

    def assert_baseline(self):
        for filename, fingerprint in self.config["compose_sha256"].items():
            if digest(self.root / filename) != fingerprint:
                raise UpdateError("update_local_changes")

    def phase(self, phase, **fields):
        with self.lock:
            state = read_json(self.journal)
            if fields.get("installed") is not None:
                state["installed"] = fields.pop("installed")
            state["job"].update(phase=phase, updated_at=now(), **fields)
            write_json(self.journal, state)

    def public_state(self):
        state = read_json(self.journal)
        job = state["job"]
        if job is not None:
            job = {key: value for key, value in job.items()
                   if key not in {"previous", "target", "site_fingerprints"}}
        return {"job": job, "installed": state["installed"]["version"]}

    def check(self):
        if not self.check_lock.acquire(blocking=False):
            raise UpdateError("update_busy")
        try:
            self.assert_baseline()
            installed = self.public_state()["installed"]
            release = self.source.latest(installed, compose_sha256=self.config["compose_sha256"])
            response = self.public_state()
            return {**response, "release": release if response["installed"] == installed else None}
        finally:
            self.check_lock.release()

    def start(self, version):
        if not valid_version(version, self.config["channel"]):
            raise UpdateError("update_invalid_version")
        with self.lock:
            state = read_json(self.journal)
            job = state["job"]
            if job and job["busy"]:
                if version == job["version"]:
                    return self.public_state()
                raise UpdateError("update_busy")
            if version_key(version) <= version_key(state["installed"]["version"]):
                raise UpdateError("update_not_newer")
            operation = uuid.uuid4().hex
            state["job"] = {"id": operation, "version": version, "phase": "queued", "busy": True,
                            "previous": state["installed"], "updated_at": now()}
            write_json(self.journal, state)
            worker = threading.Thread(target=self.update, args=(operation, version), daemon=True)
            worker.start()
            return self.public_state()

    def stage(self, version, directory, operation):
        self.assert_baseline()
        if shutil.disk_usage(self.data).free < 2 * 1024**3:
            raise UpdateError("update_insufficient_space")
        if os.geteuid() == 0:
            docker_data = self.run(["docker", "info", "--format", "{{.DockerRootDir}}"])
            if not Path(docker_data).is_absolute():
                raise UpdateError("update_state_unavailable")
            if shutil.disk_usage(docker_data).free < 2 * 1024**3:
                raise UpdateError("update_insufficient_space")
        manifest = self.source.stage(version, directory, progress=self.phase)
        for filename, fingerprint in self.config["compose_sha256"].items():
            if digest(directory / filename) != fingerprint:
                raise UpdateError("update_incompatible")
        catalog = self.root / "config/models.json"
        if digest(catalog) != self.config["catalog_sha256"]:
            shutil.copyfile(catalog, directory / "config/models.json")
        image = f"gpu-studio-launcher:release-{operation}"
        self.phase("preparing")
        self.run(["docker", "build", "--tag", image, "--file", str(directory / "containers/launcher.Dockerfile"),
                  str(directory)], timeout=900)
        return {"version": manifest["version"], "commit": manifest["commit"], "image_id": self.image_id(image),
                "image": image}

    def activate(self, target):
        if self.image_id(target["image"]) != target["image_id"]:
            raise UpdateError("update_state_unavailable")
        self.set_image(target["image"])
        self.compose("up", "-d", "--no-build", "--no-deps", "--force-recreate",
                     "--wait", "--wait-timeout", "120", "launcher", timeout=150)

    def rollback(self, previous, error):
        self.phase("rolling_back", error=error)
        try:
            self.activate(previous)
            self.healthy(previous)
        except Exception:
            LOG.exception("Could not verify the previous launcher")
            # Leave maintenance active until host intervention or service restart.
            self.phase("recovery_failed", busy=True, error="update_rollback_failed")
        else:
            self.phase("rolled_back", busy=False, installed=previous, error=error)

    def update(self, operation, version):
        state = read_json(self.journal)
        previous = state["job"]["previous"]
        env = self.root / ".env"
        catalog = self.root / "config/models.json"
        entered_cutover = False
        try:
            self.assert_baseline()
            self.assert_idle()
            self.healthy(previous)
            baseline = {path: digest(path) for path in (env, catalog)}
            with tempfile.TemporaryDirectory(prefix="stage-", dir=self.data) as staging:
                target = self.stage(version, Path(staging), operation)
                releases = self.data / "releases"
                releases.mkdir(mode=0o700, exist_ok=True)
                retained = releases / operation
                os.replace(staging, retained)
                target = {**target, "source": str(retained)}
            self.assert_baseline()
            if any(digest(path) != value for path, value in baseline.items()):
                raise UpdateError("update_local_changes")
            self.assert_idle()
            self.phase("restarting", target=target, site_fingerprints={path.name: value for path, value in baseline.items()})
            entered_cutover = True
            self.activate(target)
            self.phase("checking")
            self.healthy(target)
            if any(digest(path) != value for path, value in baseline.items()):
                raise UpdateError("update_local_changes")
            self.phase("complete", busy=False, installed=target)
        except Exception as exc:
            code = exc.code if isinstance(exc, (UpdateError, ReleaseError)) else "update_failed"
            LOG.error("Update %s failed: %s (%s)", operation, code, type(exc).__name__)
            if entered_cutover:
                self.rollback(previous, code)
            else:
                self.phase("failed", busy=False, error=code)

    def recover(self):
        state = read_json(self.journal)
        job = state["job"]
        if not job or not job["busy"]:
            return
        if job["phase"] in {"restarting", "checking"}:
            target = job["target"]
            try:
                # The durable override must match the running target too. Otherwise
                # a subsequent Compose command could silently restore the previous image.
                image = read_json(self.override)["services"]["launcher"]["image"]
                if image != target["image"]:
                    raise UpdateError("update_state_unavailable")
                fingerprints = job.get("site_fingerprints", {})
                for path in (self.root / ".env", self.root / "config/models.json"):
                    if path.name in fingerprints and digest(path) != fingerprints[path.name]:
                        raise UpdateError("update_local_changes")
                self.healthy(target)
            except Exception:
                self.rollback(job["previous"], "update_interrupted")
            else:
                self.phase("complete", busy=False, installed=target)
        elif job["phase"] in {"rolling_back", "recovery_failed"}:
            self.rollback(job["previous"], job.get("error", "update_interrupted"))
        else:
            self.phase("failed", busy=False, error="update_interrupted")

    def request(self, request):
        if not isinstance(request, dict):
            raise UpdateError("update_invalid_request")
        action = request.get("action")
        if action == "status" and set(request) == {"action"}:
            return self.public_state()
        if action == "check" and set(request) == {"action"}:
            return self.check()
        if action == "start" and set(request) == {"action", "version"}:
            return self.start(request["version"])
        raise UpdateError("update_invalid_request")


class RequestHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(4)
        try:
            payload = self.rfile.readline(512)
            if not payload.endswith(b"\n"):
                raise UpdateError("update_invalid_request")
            response = self.server.updater.request(json.loads(payload))
        except (UpdateError, ReleaseError) as exc:
            response = {"error": exc.code}
        except (ValueError, TimeoutError):
            response = {"error": "update_invalid_request"}
        except Exception as exc:
            LOG.error("Updater request failed: %s", type(exc).__name__)
            response = {"error": "update_state_unavailable"}
        try:
            self.wfile.write(json.dumps(response).encode() + b"\n")
        except OSError:
            pass


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


def serve(data):
    with (data / "service.lock").open("a") as hold:
        fcntl.flock(hold, fcntl.LOCK_EX | fcntl.LOCK_NB)
        updater = HostUpdater(data, read_json(data / "config.json"))
        updater.recover()
        socket = updater.ipc / "updater.sock"
        socket.unlink(missing_ok=True)
        with Server(str(socket), RequestHandler) as server:
            server.updater = updater
            socket.chmod(0o600)
            server.serve_forever()


def install(root, channel, cpu):
    if os.getuid() != 0:
        raise SystemExit("Install the updater as root.")
    if not shutil.which("gh"):
        raise SystemExit("Install GitHub CLI before enabling the updater.")
    service_path = Path("/etc/systemd/system") / SERVICE
    if DATA.exists() or DATA.is_symlink() or service_path.exists() or service_path.is_symlink():
        raise SystemExit("Updater files already exist. See docs/ui-managed-update-setup.md.")
    try:
        command(["gh", "release", "verify", "--help"])
        command(["gh", "release", "verify-asset", "--help"])
        if AUTH_ENV.exists() or AUTH_ENV.is_symlink():
            if AUTH_ENV.is_symlink() or not AUTH_ENV.is_file() or AUTH_ENV.stat().st_uid != 0 or AUTH_ENV.stat().st_mode & 0o077:
                raise SystemExit(f"{AUTH_ENV} must be a root-owned regular file with mode 0600.")
        else:
            command(["gh", "auth", "status", "--hostname", "github.com"])
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit("Install a GitHub CLI with release verification and configure its host credential.") from exc
    root = root.resolve(strict=True)
    try:
        metadata_path = root / MANIFEST_FILENAME
        version = read_json(metadata_path)["version"]
        metadata = read_manifest(metadata_path, version)
    except (OSError, ValueError, TypeError, KeyError, ReleaseError) as exc:
        raise SystemExit("Deploy a versioned launcher package before installing the updater.") from exc
    if not valid_version(version, channel):
        raise SystemExit("Deploy a packaged launcher compatible with the selected release channel first.")
    config = {"root": str(root), "mode": "demo" if cpu else "gpu", "channel": channel,
              "compose_sha256": {name: digest(root / name) for name in COMPOSE_FILES},
              "catalog_sha256": metadata["catalog_sha256"]}
    if config["compose_sha256"] != metadata["compose_sha256"]:
        raise SystemExit("This installation has a customized Compose configuration and requires manual upgrades.")
    updater = HostUpdater(DATA, config)
    updater.assert_idle()
    _, image_id = updater.running_image(override=False)
    initial = {"version": metadata["version"], "commit": metadata["commit"], "image_id": image_id,
               "image": "gpu-studio-launcher:baseline-" + image_id.removeprefix("sha256:"),
               "source": str(root)}
    updater.healthy(initial, override=False)
    DATA.mkdir(mode=0o700)
    unit_created = False
    launcher_switch_started = False
    try:
        updater.ipc.mkdir(mode=0o700)
        shutil.copyfile(Path(__file__), DATA / "update_host.py")
        shutil.copyfile(Path(__file__).with_name("update_release.py"), DATA / "update_release.py")
        write_json(DATA / "config.json", config)
        write_json(updater.journal, {"installed": initial, "job": None})
        command(["docker", "image", "tag", image_id, initial["image"]])
        with service_path.open("x", encoding="utf-8") as file:
            unit_created = True
            file.write(UNIT)
        command(["systemctl", "daemon-reload"])
        command(["systemctl", "enable", "--now", SERVICE])
        timeout = time.monotonic() + 10
        while not (updater.ipc / "updater.sock").is_socket():
            if time.monotonic() >= timeout:
                raise UpdateError("update_unavailable")
            time.sleep(0.1)
        launcher_switch_started = True
        updater.activate(initial)
        updater.healthy(initial)
    except Exception:
        # Preserve evidence and the service if even restoring the original
        # launcher fails. Its socket can still report state to an active UI.
        if launcher_switch_started:
            updater.override = DATA / "restore-compose.json"
            write_json(updater.override, {"services": {"launcher": {"image": initial["image"]}}})
            updater.compose("up", "-d", "--no-build", "--no-deps", "--force-recreate",
                            "--wait", "--wait-timeout", "120", "launcher", timeout=150)
            updater.healthy(initial)
        if unit_created:
            subprocess.run(["systemctl", "disable", "--now", SERVICE], timeout=30, check=False)
            service_path.unlink()
            command(["systemctl", "daemon-reload"])
        shutil.rmtree(DATA)
        raise
    print("GPU Studio updater enabled. Open Software updates in the dashboard.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    setup = subparsers.add_parser("install")
    setup.add_argument("--root", type=Path, default=Path("/opt/gpu-starter"))
    setup.add_argument("--channel", choices=("stable", "alpha"), default="stable")
    setup.add_argument("--cpu", action="store_true")
    subparsers.add_parser("serve")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if options.command == "install":
        install(options.root, options.channel, options.cpu)
    else:
        serve(DATA)


if __name__ == "__main__":
    main()
