import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
CPU_SETTINGS = (
    "ADMIN_PASSWORD=fixture-password-1234\n"
    "API_KEY=fixture-api-key-1234\n"
    "SESSION_SECRET=fixture-session-1234\n"
    "BIND_ADDRESS=127.0.0.1\n"
    "HTTP_PORT=8085\n"
)


@pytest.fixture
def installer(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    cpu_dir = tmp_path / "cpu"
    cpu_dir.mkdir()
    gpu_dir = tmp_path / "gpu"
    (cpu_dir / ".env").write_text(CPU_SETTINGS)
    (cpu_dir / "compose.cpu.yaml").touch()
    os_release = tmp_path / "os-release"
    os_release.write_text("ID=ubuntu\nVERSION_ID=24.04\n")

    # Redirect host paths and run the real installer flow with fake system commands.
    install_script = (ROOT / "install.sh").read_text()
    install_script = install_script.replace("cpu_dir=/opt/gpu-starter-cpu", f"cpu_dir={cpu_dir}")
    install_script = install_script.replace("/etc/os-release", str(os_release))
    install_script = install_script.replace("$EUID -eq 0", "$EUID -ge 0")
    (source_dir / "install.sh").write_text(install_script)
    shutil.copy(ROOT / ".env.example", source_dir)
    for name in ("compose.yaml", "compose.cpu.yaml", "requirements.txt", "requirements-dev.txt",
                 "README.md", ".dockerignore", ".gitignore", "containers", "src", "config", "docs"):
        (source_dir / name).touch()
    (source_dir / "scripts").mkdir()
    shutil.copy(ROOT / "scripts/init_env.py", source_dir / "scripts")

    commands = tmp_path / "bin"
    commands.mkdir()
    for name in ("apt-get", "systemctl", "nvidia-ctk", "nvidia-smi"):
        path = commands / name
        path.write_text("#!/bin/sh\nexit 0\n")
        path.chmod(0o755)
    docker = commands / "docker"
    docker.write_text("""#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
if args[0] == "info":
    print('{"nvidia": {}}')
elif args[:2] == ["compose", "version"]:
    print("2.30.0")
elif args[0] == "compose":
    if "--project-directory" in args:
        project = "cpu"
        operation = args[args.index("-f") + 2]
    else:
        project = "gpu"
        operation = "build" if args[1] == "--profile" else args[1]
    with Path(os.environ["INSTALL_TEST_LOG"]).open("a") as log:
        log.write(json.dumps([project, operation]) + "\\n")
    if operation == "ps" and os.environ["INSTALL_TEST_CPU_RUNNING"] == "true":
        print("existing-cpu-container")
    if operation == os.environ["INSTALL_TEST_FAIL"]:
        sys.exit(1)
""")
    docker.chmod(0o755)

    def run(fail="", cpu_running=True, retry=False):
        log = tmp_path / "docker.log"
        log.write_text("")
        env = {
            **os.environ,
            "PATH": f"{commands}{os.pathsep}{os.environ['PATH']}",
            "INSTALL_TEST_LOG": str(log),
            "INSTALL_TEST_FAIL": fail,
            "INSTALL_TEST_CPU_RUNNING": "true" if cpu_running else "false",
        }
        script = (gpu_dir if retry else source_dir) / "install.sh"
        result = subprocess.run(
            ["bash", script, "--from-cpu-test", "--directory", gpu_dir],
            env=env, capture_output=True, text=True, timeout=15,
        )
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        return result, calls

    return run, cpu_dir, gpu_dir


def test_install_gpu_from_cpu_preserves_settings_and_switches_after_preparation(installer):
    run, cpu_dir, gpu_dir = installer
    result, calls = run()
    assert result.returncode == 0, result.stderr
    assert calls == [["gpu", "build"], ["gpu", "run"], ["cpu", "ps"], ["cpu", "stop"], ["gpu", "up"]]
    assert (cpu_dir / ".env").read_text() == CPU_SETTINGS
    assert (gpu_dir / ".env").read_text().startswith(CPU_SETTINGS)
    assert stat.S_IMODE((gpu_dir / ".env").stat().st_mode) == 0o600


def test_failed_gpu_preparation_leaves_cpu_running(installer):
    run, _, _ = installer
    result, calls = run(fail="run")
    assert result.returncode != 0
    assert calls == [["gpu", "build"], ["gpu", "run"]]


@pytest.mark.parametrize("cpu_running", [True, False])
def test_failed_gpu_start_restores_previous_state_and_allows_retry(installer, cpu_running):
    run, _, gpu_dir = installer
    result, calls = run(fail="up", cpu_running=cpu_running)
    assert result.returncode != 0
    expected = [["gpu", "build"], ["gpu", "run"], ["cpu", "ps"]]
    if cpu_running:
        expected.append(["cpu", "stop"])
    expected.extend([["gpu", "up"], ["gpu", "stop"]])
    if cpu_running:
        expected.append(["cpu", "start"])
    assert calls == expected

    settings = gpu_dir / ".env"
    settings.write_text(settings.read_text().replace("HTTP_PORT=8085", "HTTP_PORT=8090"))
    result, calls = run(retry=True, cpu_running=cpu_running)
    assert result.returncode == 0, result.stderr
    assert calls[-1] == ["gpu", "up"]
    assert "HTTP_PORT=8090" in settings.read_text()
