#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p dist
rm -f dist/install.sh dist/gpu-starter-release.json
metadata=()
if (($#)); then
    [[ $# -eq 2 && $1 =~ ^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$ && $2 =~ ^[a-zA-Z0-9_.-]+$ ]] || {
        echo "Usage: bash scripts/package.sh [OWNER/REPO v0.1.0]" >&2; exit 1;
    }
    work_dir=$(mktemp -d)
    trap 'rm -rf "$work_dir"' EXIT
    python3 - "$2" "$(git rev-parse --verify HEAD)" "$work_dir/release.json" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

version, commit, target = sys.argv[1:]
catalog_sha256 = hashlib.sha256(Path("config/models.json").read_bytes()).hexdigest()
compose_sha256 = {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                  for name in ("compose.yaml", "compose.cpu.yaml")}
manifest = dict(version=version, commit=commit, protocol=1, schema=1,
                catalog_sha256=catalog_sha256, compose_sha256=compose_sha256)
Path(target).write_text(json.dumps(manifest, indent=2) + "\n")
PY
    metadata=(-C "$work_dir" release.json)
fi
tar --exclude=__pycache__ --exclude='*.pyc' -czf dist/gpu-starter.tar.gz \
    install.sh compose.yaml compose.cpu.yaml .env.example .dockerignore .gitignore AGENTS.md README.md \
    requirements.txt requirements-dev.txt requirements-browser.txt package.json package-lock.json \
    pytest.ini containers config src scripts docs tests .github "${metadata[@]}"
(
    cd dist
    sha256sum gpu-starter.tar.gz > gpu-starter.tar.gz.sha256
)
if (($#)); then
    cp "$work_dir/release.json" dist/gpu-starter-release.json
    python3 - "$1" "$2" <<'PY'
from pathlib import Path
import hashlib, sys
repo, version = sys.argv[1:]
checksum = hashlib.sha256(Path('dist/gpu-starter.tar.gz').read_bytes()).hexdigest()
url = f'https://github.com/{repo}/releases/download/{version}/gpu-starter.tar.gz'
source = Path('install.sh').read_text()
source = source.replace('source_url=""', f'source_url="{url}"', 1)
source = source.replace('checksum=""', f'checksum="{checksum}"', 1)
Path('dist/install.sh').write_text(source)
print('Release installer: dist/install.sh (includes the package URL and SHA-256)')
PY
fi
echo "Release package: dist/gpu-starter.tar.gz"
cat dist/gpu-starter.tar.gz.sha256
