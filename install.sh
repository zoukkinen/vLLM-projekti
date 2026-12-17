#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

usage() {
    cat <<'EOF'
GPU Studio — Ubuntu 22.04/24.04/26.04 LTS, x86_64

Local package:        sudo bash install.sh
Without a GPU:        sudo bash install.sh --cpu-test
From CPU test to GPU: sudo bash install.sh --from-cpu-test
Remote package:       sudo bash install.sh --source HTTPS_TAR_GZ --sha256 SHA256

  --source URL       Download a public source package (HTTPS, tar.gz).
  --sha256 HASH      Source package SHA-256, required with --source.
  --cpu-test         Run the controller with simulated model services and no GPU or inference.
  --from-cpu-test    Migrate /opt/gpu-starter-cpu settings to the GPU installation.
  --directory PATH   Installation directory (/opt/gpu-starter or /opt/gpu-starter-cpu).
  --help             Show this help without making changes.

Installs Docker Engine, the Compose plugin, and NVIDIA Container Toolkit.
Builds ComfyUI, pulls two model server images, and creates three stopped
GPU environments. Starts only the password-protected controller on port 80.
A working NVIDIA driver is required. The installer skips driver installation
and host reboots. Configuring the Docker runtime may restart Docker.
CPU test mode installs Docker and the controller without NVIDIA tools,
model weights, or live vLLM, Omni, and ComfyUI environments.
EOF
}

source_url=""
checksum=""
install_dir=""
cpu_test=false
from_cpu_test=false
cpu_dir=/opt/gpu-starter-cpu
while (($#)); do
    case "$1" in
        --source|--sha256|--directory)
            (($# >= 2)) || { echo "Missing value: $1" >&2; exit 1; }
            case "$1" in
                --source) source_url=$2 ;;
                --sha256) checksum=$2 ;;
                --directory) install_dir=$2 ;;
            esac
            shift 2 ;;
        --help|-h) usage; exit 0 ;;
        --cpu-test) cpu_test=true; shift ;;
        --from-cpu-test) from_cpu_test=true; shift ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done
if [[ -z $install_dir ]]; then
    if $cpu_test; then
        install_dir=/opt/gpu-starter-cpu
    else
        install_dir=/opt/gpu-starter
    fi
fi

[[ $EUID -eq 0 ]] || { echo "Run sudo bash install.sh" >&2; exit 1; }
[[ -f /etc/os-release ]] || exit 1
# Ubuntu supplies this file as part of the operating system.
# shellcheck disable=SC1091
. /etc/os-release
[[ $ID == ubuntu && ${VERSION_ID} =~ ^(22.04|24.04|26.04)$ ]] || {
    echo "This installer supports Ubuntu Server 22.04, 24.04, and 26.04 LTS." >&2; exit 1;
}
[[ $(uname -m) == x86_64 ]] || { echo "This package requires an x86_64 server." >&2; exit 1; }
[[ $install_dir =~ ^/[a-zA-Z0-9/_-]+$ && $install_dir != / ]] || { echo "Invalid installation path." >&2; exit 1; }
install_dir=$(realpath -m -- "$install_dir")
[[ $install_dir != / ]] || { echo "Invalid installation path." >&2; exit 1; }
if $from_cpu_test; then
    if $cpu_test || [[ $install_dir == "$(realpath -m -- "$cpu_dir")" ]]; then
        echo "--from-cpu-test requires a separate GPU installation directory." >&2
        exit 1
    fi
    if [[ ! -f $cpu_dir/compose.cpu.yaml || ! -f $cpu_dir/.env || -L $cpu_dir/.env ]]; then
        echo "Missing CPU test installation configuration: $cpu_dir" >&2
        exit 1
    fi
    exec 9<"$cpu_dir/compose.cpu.yaml"
    flock -n 9 || { echo "A CPU test installation upgrade is already running." >&2; exit 1; }
fi
if [[ -n $source_url ]]; then
    [[ $source_url == https://* && $checksum =~ ^[a-fA-F0-9]{64}$ ]] || {
        echo "Remote packages require an HTTPS URL and a --sha256 checksum." >&2; exit 1;
    }
fi
if ! $cpu_test && { ! command -v nvidia-smi >/dev/null || ! nvidia-smi >/dev/null; }; then
    echo "A working NVIDIA driver is required. Follow your provider's driver installation instructions, then run this installer again." >&2
    exit 1
fi

echo "[1/7] Checking prerequisites and installing dependencies"
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl gnupg python3 tar
work_dir=$(mktemp -d)
cutover=false
cpu_was_running=false
cpu_compose=(docker compose --project-directory "$cpu_dir" --env-file "$cpu_dir/.env" -f "$cpu_dir/compose.cpu.yaml")
cleanup() {
    local status=$?
    if ((status != 0)) && $cutover; then
        echo "GPU controller startup failed. Restoring the previous state." >&2
        if ! "${compose[@]}" stop launcher; then
            echo "Could not stop the GPU controller. Check the container status." >&2
        fi
        if $cpu_was_running && ! "${cpu_compose[@]}" start launcher; then
            echo "Could not restore the CPU test controller. Check the container status." >&2
        fi
    fi
    rm -rf "$work_dir"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if [[ -n $source_url ]]; then
    curl --proto '=https' --proto-redir '=https' -fSL --retry 3 "$source_url" -o "$work_dir/package.tar.gz"
    printf '%s  %s\n' "$checksum" "$work_dir/package.tar.gz" | sha256sum --check --status || {
        echo "The package SHA-256 does not match." >&2; exit 1;
    }
    # Python 3.10/3.12/3.14: allow only regular files and directories.
    python3 - "$work_dir/package.tar.gz" "$work_dir/source" <<'PY'
import pathlib, sys, tarfile
root = pathlib.Path(sys.argv[2])
root.mkdir()
with tarfile.open(sys.argv[1]) as archive:
    for member in archive.getmembers():
        path = pathlib.PurePosixPath(member.name)
        if path.is_absolute() or '..' in path.parts or not (member.isfile() or member.isdir()):
            raise SystemExit('The package contains an invalid path or a link.')
    archive.extractall(root, filter='data') if sys.version_info >= (3, 12) else archive.extractall(root)
PY
    mapfile -t roots < <(find "$work_dir/source" -name compose.yaml -type f)
    [[ ${#roots[@]} -eq 1 ]] || { echo "The package must contain exactly one project." >&2; exit 1; }
    package_dir=$(dirname "${roots[0]}")
else
    package_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
    [[ -f $package_dir/compose.yaml ]] || { echo "Download the full project or use --source." >&2; exit 1; }
fi
if [[ -d $install_dir && $package_dir != "$install_dir" ]] && [[ -n $(ls -A "$install_dir") ]]; then
    echo "The destination is not empty. See docs/operations.md to upgrade an existing installation." >&2
    exit 1
fi
install -d -m 0700 "$install_dir"
if [[ $package_dir != "$install_dir" ]]; then
    # Copy only the listed public source files.
    for entry in compose.yaml compose.cpu.yaml requirements.txt requirements-dev.txt containers src config scripts docs README.md .env.example .dockerignore .gitignore; do
        cp -R "$package_dir/$entry" "$install_dir/"
    done
    cp "$package_dir/install.sh" "$install_dir/"
    if [[ -f $package_dir/release.json ]]; then
        install -m 0644 "$package_dir/release.json" "$install_dir/"
    fi
    # Preserve existing local .env settings without printing them.
    if ! $from_cpu_test && [[ -f $package_dir/.env && -z $source_url ]]; then
        install -m 0600 "$package_dir/.env" "$install_dir/.env"
    fi
fi
cd "$install_dir"
if $from_cpu_test && [[ ! -e .env && ! -L .env ]]; then
    install -m 0600 "$cpu_dir/.env" .env
fi
python3 scripts/init_env.py .
compose=(docker compose)
if $cpu_test; then
    compose+=(-f compose.cpu.yaml)
fi

echo "[2/7] Docker Engine and Compose"
if ! command -v docker >/dev/null; then
    for conflict in docker.io docker-compose docker-compose-v2 podman-docker containerd runc; do
        if [[ $(dpkg-query -W -f='${Status}' "$conflict" 2>/dev/null || true) == 'install ok installed' ]]; then
            echo "Conflicting package $conflict. Check the existing container setup before installation." >&2; exit 1
        fi
    done
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
    apt-get update
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker
docker info >/dev/null
docker compose version --short | python3 -c 'import re,sys; v=tuple(map(int,re.search(r"(\d+)\.(\d+)",sys.stdin.read()).groups())); assert v >= (2,30), "Docker Compose >= 2.30 is required"'

if ! $cpu_test; then
    echo "[3/7] NVIDIA Container Toolkit"
    if ! command -v nvidia-ctk >/dev/null; then
        curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey -o "$work_dir/nvidia-key"
        gpg --batch --yes --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg "$work_dir/nvidia-key"
        curl -fsSL https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list -o "$work_dir/nvidia.list"
        sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' "$work_dir/nvidia.list" > /etc/apt/sources.list.d/nvidia-container-toolkit.list
        apt-get update
        apt-get install -y nvidia-container-toolkit
    fi
    if ! docker info --format '{{json .Runtimes}}' | python3 -c 'import json,sys; sys.exit(0 if "nvidia" in json.load(sys.stdin) else 1)'; then
        if [[ -f /etc/docker/daemon.json ]]; then
            cp /etc/docker/daemon.json "/etc/docker/daemon.json.gpu-starter.$(date +%s).bak"
        fi
        nvidia-ctk runtime configure --runtime=docker
        echo "Restarting Docker to apply the NVIDIA runtime configuration."
        systemctl restart docker
    fi
    echo "[4/7] Checking GPU access inside a container"
    docker run --rm --gpus '"device=0"' nvidia/cuda:12.8.1-base-ubuntu24.04 nvidia-smi
else
    echo "[3/7] CPU test mode: skipping NVIDIA tools"
    echo "[4/7] CPU test mode: skipping the GPU check"
fi

if $cpu_test; then
    echo "[5/7] Building the controller image"
    "${compose[@]}" build launcher
    echo "[6/7] Simulating three model services without downloading models or GPU images"
else
    echo "[5/7] Building controller and ComfyUI images (this may take a while)"
    "${compose[@]}" --profile build build
    echo "[6/7] Creating three stopped environments and pulling service images"
    # Preparation uses the same lock as the controller.
    "${compose[@]}" run --rm --no-deps launcher python -m launcher.prepare
fi
echo "[7/7] Starting the controller"
if $from_cpu_test; then
    running_cpu=$("${cpu_compose[@]}" ps --status running -q launcher)
    if [[ -n $running_cpu ]]; then
        cpu_was_running=true
    fi
    cutover=true
    if $cpu_was_running; then
        echo "Switching from the CPU test controller to the GPU controller."
        "${cpu_compose[@]}" stop launcher
    fi
fi
if ! "${compose[@]}" up -d --wait --wait-timeout 120 launcher; then
    echo "Controller startup failed. Check: cd $install_dir && ${compose[*]} logs launcher" >&2
    exit 1
fi
cutover=false
echo "Done. Open http://SERVER-IP:80 (or use HTTP_PORT from .env)."
echo "Password and other settings: $install_dir/.env (root only)."
if $cpu_test; then
    echo "CPU test mode: sign-in works and model runs and switching are simulated."
fi
echo "Use a private network, SSH tunnel, or HTTPS reverse proxy. HTTP sends passwords unencrypted."
