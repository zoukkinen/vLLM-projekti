#!/usr/bin/env python3
"""Tarkista julkaisun rajattu tiedostosisältö paljastamatta salaisuuksia."""

import argparse
import importlib.util
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
DENIED_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "data", "test-results"}
DENIED_SUFFIXES = {".pem", ".key", ".safetensors", ".gguf", ".pyc"}
TOKEN = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{30,}|hf_[A-Za-z0-9]{20,})\b")


def configured_secrets():
    path = ROOT / ".env"
    if not path.exists():
        return []
    spec = importlib.util.spec_from_file_location("init_env", ROOT / "scripts/init_env.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    values = module.read_env(path)
    return [value for key, value in values.items()
            if key in {"ADMIN_PASSWORD", "API_KEY", "SESSION_SECRET", "HF_TOKEN"} and len(value) >= 16]


def check(directory, secrets=()):
    directory = Path(directory)
    count = 0
    for path in directory.rglob("*"):
        relative = path.relative_to(directory)
        if path.is_symlink():
            raise ValueError(f"Symbolinen linkki julkaisussa: {relative}")
        if set(relative.parts) & DENIED_DIRS:
            raise ValueError(f"Paikallinen tiedosto julkaisussa: {relative}")
        if not path.is_file():
            continue
        if ((path.name == ".env" or path.name.startswith(".env.")) and path.name != ".env.example") or path.suffix in DENIED_SUFFIXES:
            raise ValueError(f"Julkaisuun kuulumaton tiedosto: {relative}")
        content = path.read_text(encoding="utf-8")
        if re.search(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", content):
            raise ValueError(f"Yksityinen avain tiedostossa: {relative}")
        if TOKEN.search(content) or any(secret in content for secret in secrets):
            raise ValueError(f"Mahdollinen salaisuus tiedostossa: {relative}")
        count += 1
    required = ("install.sh", "compose.yaml", "compose.cpu.yaml", ".env.example", "README.md")
    if not all((directory / name).is_file() for name in required):
        raise ValueError("Julkaisusta puuttuu pakollisia tiedostoja.")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(f"Julkaisun sisältö tarkistettu: {check(args.directory, configured_secrets())} tiedostoa.")
