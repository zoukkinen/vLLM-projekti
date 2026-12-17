"""Talk to the host updater without access to its installation or credentials."""

import json
import re
import socket
from pathlib import Path


SOCKET_PATH = Path("/run/gpu-studio-updater/updater.sock")
RELEASE_PATH = Path("/app/release.json")
MAX_REPLY = 256 * 1024
VERSION_TAG = r"v[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}(?:-[a-zA-Z0-9.-]{1,64})?"


def installed_release(path):
    try:
        metadata = json.loads(path.read_text())
        version = metadata["version"]
        commit = metadata["commit"]
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    if (isinstance(version, str) and re.fullmatch(VERSION_TAG, version)
            and isinstance(commit, str) and re.fullmatch(r"[a-f0-9]{40}", commit)):
        return {"version": version, "commit": commit}
    return {}


class UpdaterUnavailable(Exception):
    pass


class HostUpdater:
    def __init__(self, path=SOCKET_PATH):
        self.path = path

    def request(self, action, version=None):
        request = {"action": action}
        if version is not None:
            request["version"] = version
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(45 if action == "check" else 3)
                connection.connect(str(self.path))
                connection.sendall(json.dumps(request).encode() + b"\n")
                with connection.makefile("rb") as stream:
                    line = stream.readline(MAX_REPLY + 1)
            if len(line) > MAX_REPLY or not line.endswith(b"\n"):
                raise ValueError("Invalid updater response framing")
            response = json.loads(line)
            if not isinstance(response, dict):
                raise ValueError("Invalid updater response")
            return response
        except (OSError, ValueError) as exc:
            raise UpdaterUnavailable from exc
