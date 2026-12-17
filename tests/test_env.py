import importlib.util
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location("init_env", "scripts/init_env.py")
env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(env)


def test_env_generation_is_private_and_preserves_credentials(tmp_path):
    (tmp_path / ".env.example").write_text(Path(".env.example").read_text())
    path = env.initialize(tmp_path)
    before = env.read_env(path)
    assert len(before["ADMIN_PASSWORD"]) >= 16
    assert path.stat().st_mode & 0o777 == 0o600
    env.initialize(tmp_path)
    assert env.read_env(path) == before


def test_shell_substitution_is_rejected(tmp_path):
    path = tmp_path / ".env"
    path.write_text('ADMIN_PASSWORD=$(id)\n')
    with pytest.raises(ValueError):
        env.read_env(path)
