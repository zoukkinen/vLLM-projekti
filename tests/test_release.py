import importlib.util
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location("check_release", "scripts/check_release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@pytest.fixture
def stage(tmp_path):
    for name in ("install.sh", "compose.yaml", "compose.cpu.yaml", ".env.example", "README.md"):
        (tmp_path / name).write_text("example\n")
    return tmp_path


def test_release_accepts_source_and_empty_environment_example(stage):
    (stage / ".env.example").write_text("ADMIN_PASSWORD=\nHF_TOKEN=\n")
    assert release.check(stage) == 5


@pytest.mark.parametrize("filename", [".env", ".env.backup", ".venv/config", "data/model", "model.safetensors", "server.key"])
def test_release_rejects_local_settings_keys_and_weights(stage, filename):
    path = stage / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("private")
    with pytest.raises(ValueError):
        release.check(stage)


def test_release_rejects_symlink_to_private_file(stage, tmp_path_factory):
    private = tmp_path_factory.mktemp("private") / "key"
    private.write_text("secret")
    (stage / "link").symlink_to(private)
    with pytest.raises(ValueError, match="link"):
        release.check(stage)


def test_release_detects_configured_secret_without_echoing_it(stage):
    secret = "unique-local-test-secret"
    (stage / "README.md").write_text(secret)
    with pytest.raises(ValueError) as error:
        release.check(stage, secrets=[secret])
    assert secret not in str(error.value)


def test_release_detects_access_token_pattern(stage):
    (stage / "README.md").write_text("hf_" + "A" * 30)
    with pytest.raises(ValueError):
        release.check(stage)
