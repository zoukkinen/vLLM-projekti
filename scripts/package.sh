#!/usr/bin/env bash
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p dist
rm -f dist/install.sh
tar --exclude=__pycache__ --exclude='*.pyc' -czf dist/gpu-starter.tar.gz \
    install.sh compose.yaml compose.cpu.yaml .env.example .dockerignore .gitignore AGENTS.md README.md \
    requirements.txt requirements-dev.txt requirements-browser.txt package.json package-lock.json \
    pytest.ini containers config src scripts docs tests .github
(
    cd dist
    sha256sum gpu-starter.tar.gz > gpu-starter.tar.gz.sha256
)
if (($#)); then
    [[ $# -eq 2 && $1 =~ ^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$ && $2 =~ ^[a-zA-Z0-9_.-]+$ ]] || {
        echo "Usage: bash scripts/package.sh [OWNER/REPO v0.1.0]" >&2; exit 1;
    }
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
