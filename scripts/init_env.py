#!/usr/bin/env python3
"""Luo .env suorittamatta sen sisältöä koodina; säilytä aiemmat asetukset."""

import argparse
import os
from pathlib import Path
import re
import secrets


def read_env(path):
    values = {}
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([A-Z][A-Z0-9_]*)=(.*)", line)
        if not match:
            raise ValueError(".env: käytä KEY=value-muotoa ilman export-etuliitettä.")
        key, value = match.groups()
        if any(c in value for c in "'\"`$") or value != value.strip():
            raise ValueError(f".env: {key}: lainausmerkit, $ ja reunavälilyönnit eivät ole sallittuja.")
        if key in values:
            raise ValueError(f".env: asetus {key} toistuu.")
        values[key] = value
    return values


def initialize(directory):
    directory = Path(directory)
    path = directory / ".env"
    if path.is_symlink():
        raise ValueError(".env ei saa olla symbolinen linkki.")
    template = directory / ".env.example"
    values = read_env(path) if path.exists() else {}
    defaults = read_env(template)
    for key in ("ADMIN_PASSWORD", "API_KEY", "SESSION_SECRET"):
        if not values.get(key):
            values[key] = secrets.token_urlsafe(32)
        if len(values[key]) < 16:
            raise ValueError(f"{key}: vähintään 16 merkkiä.")
    # Säilytä kommentit ja käyttäjän asetukset; täydennä uudet oletukset.
    lines = path.read_text().splitlines() if path.exists() else template.read_text().splitlines()
    found = set()
    for i, line in enumerate(lines):
        if line and not line.startswith("#"):
            key = line.split("=", 1)[0]
            if key in values:
                lines[i] = f"{key}={values[key]}"
            found.add(key)
    for key, value in defaults.items():
        if key not in found:
            lines.append(f"{key}={values.get(key, value)}")
            found.add(key)
    temporary = path.with_name(".env.tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write("\n".join(lines) + "\n")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", default=".")
    args = parser.parse_args()
    initialize(args.directory)
    print(".env valmis. Nykyiset asetukset ja salaisuudet säilytetty.")
