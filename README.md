# GPU Studio — vLLM-projekti

**Source version v0.1.0-alpha.7.** vLLM language inference and image generation with Omni and ComfyUI were verified on the first Ubuntu GPU server.

A starter kit for Ubuntu GPU servers with **vLLM, vLLM-Omni, and ComfyUI** in one dashboard. Start an environment, select a model, and connect your app to its API. Starting another environment stops the previous one.

The project explores AI models and aims to support **text → image → 3D → Blender**. This version installs three runtimes and model management. TRELLIS.2 and a Blender agent are planned separately.

## What the kit includes

- A single `install.sh` installs Docker, the Compose plugin, and NVIDIA Container Toolkit, builds ComfyUI, and creates three stopped GPU environments.
- The dashboard opens at `http://SERVER-IP:80` by default. It supports English (the default), Swedish, German, and Finnish. The same browser remembers your choice after logout or a server restart, provided you use the same site address and retain site data. The password and server settings are stored in one `.env` file.
- Models are downloaded from Hugging Face when selected. Model files and ComfyUI outputs are stored in Docker volumes.
- The storage view shows cached models and incomplete downloads. Starting a model checks its disk space requirements first. You can delete models from the dashboard or opt in to automatic removal of the least recently used models.
- The dashboard shows downloads, startup, errors, readiness, environment-specific API keys, and ready-to-use `curl` examples.
- With the optional [host updater](docs/ui-managed-update-setup.md), an administrator can install compatible launcher releases from **Software updates**.
- Open ComfyUI from the dashboard. Its HTTP and WebSocket traffic passes through the authenticated proxy.

## Server requirements

- A dedicated **Ubuntu Server 22.04, 24.04, or 26.04 LTS / x86_64** test server.
- For GPU mode, an NVIDIA GPU and a working driver compatible with the containers' CUDA version. Check that `nvidia-smi` works before installation. The installer skips GPU driver installation.
- Root or sudo privileges, internet access, and enough disk space for Docker images, model weights, and the download cache. Allow hundreds of gigabytes for large models. ComfyUI may store a separate copy of the model.
- Enough GPU and system memory for your model. The first GPU tests used an RTX PRO 6000 Blackwell 96 GB.

## Install from GitHub

Run these commands on your Ubuntu server or VM:

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates
git clone https://github.com/zoukkinen/vLLM-projekti.git
cd vLLM-projekti
```

The NVIDIA GPU profile is the default. The installer installs the remaining tools it needs. If you already have the source code, go to its directory and update it with `git pull --ff-only`.

### Ubuntu server with an NVIDIA GPU

First check that `nvidia-smi` works. The installer uses the existing GPU driver.

```bash
nvidia-smi
sudo bash install.sh
```

The installation directory is `/opt/gpu-starter`. Open the dashboard and look up its password on the server with `sudo nano /opt/gpu-starter/.env`.

If the CPU preview is already installed, run `sudo bash install.sh --from-cpu-test`. The upgrade reuses your credentials and port settings. See the [operations guide](docs/operations.md#upgrade-from-cpu-preview-to-nvidia-gpu-mode) for instructions and rollback commands.

The installer may restart Docker to enable the NVIDIA runtime. The default dashboard port for both profiles is 80. The installer refuses to overwrite an unrelated, non-empty destination directory. Run `bash install.sh --help` for more options.

### Ubuntu VM without a GPU

```bash
sudo bash install.sh --cpu-test
```

This installs Docker and the dashboard in `/opt/gpu-starter-cpu`. All three model services are simulated, so they require no NVIDIA driver, GPU, downloads, or CPU inference. The dashboard container runs without the Docker socket.

Open **http://VM-IP**. Find the login password on the `ADMIN_PASSWORD` line:

```bash
sudo nano /opt/gpu-starter-cpu/.env
```

See the [Ubuntu VM guide](docs/ubuntu-vm.md) for network setup, port changes, and acceptance criteria.

### Credentials and local settings

The installer generates a strong random password and any other missing secrets. A fresh Git clone does not include `.env`. To set values before installation, copy `.env.example` to `.env` in the source directory and edit it. The installer copies those settings into the installation directory.

Use a password of at least 16 characters, or leave it blank to generate one. Write settings as `KEY=value` without quotation marks, dollar signs, or shell commands. Keep `.env` out of GitHub.

The installation directory is owned by root with permissions `0700`. See the [operations guide](docs/operations.md) for maintenance commands and how to apply settings.

## Local dashboard preview without a GPU

Run these commands from the project directory:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/dev.py
```

Open **http://127.0.0.1:8080** and use the preview password printed in the terminal. If `.venv` already exists and has the dependencies, run only the last command. Stop the preview with `Ctrl+C`.

The preview needs no Docker, downloads no models, and leaves `.env` unchanged. The login and dashboard APIs work normally, while GPU services are simulated. The API keys are test values and the ComfyUI editor is unavailable. See the [UI testing guide](docs/ui-testing.md) for details.

## GitHub Releases installer

Download `install.sh` from the [v0.1.0-alpha.7 prerelease](https://github.com/zoukkinen/vLLM-projekti/releases/tag/v0.1.0-alpha.7) and run `sudo bash install.sh`. To upgrade an existing CPU preview, run `sudo bash install.sh --from-cpu-test`. The release installer downloads the source archive and verifies its SHA-256 checksum.

See the [publishing guide](docs/publishing.md) for packaging and release instructions.

## First use

These steps apply to the NVIDIA profile. In CPU test mode you can try the same controls with simulated services. Real model responses and the ComfyUI editor require GPU mode.

1. Open the dashboard and log in using `ADMIN_PASSWORD` from `.env`.
2. Select vLLM and the small **Qwen2.5 1.5B Instruct** model. Start it and wait until it is ready.
3. Select **Show connection details**. Copy the API URL, API key, and active **Model ID** into an OpenAI-compatible client such as Cline or Hermes. If the client asks for a context limit, use the value shown in the connection details.
4. Select Omni with FLUX.1 schnell or ComfyUI with the FLUX.1 schnell FP8 package. The previous GPU environment stops before the download.
5. In ComfyUI, open a compatible FLUX workflow and select the downloaded checkpoint in its loader node. The dashboard's model selection leaves the open workflow as it is.

Only one operation runs at a time. A download may take a while, and start and stop requests are unavailable until it finishes. Downloads leave previous weights on disk unless automatic removal is enabled. Gated models require accepted terms on Hugging Face and an `HF_TOKEN`.

## Configuration

| Setting | Purpose |
| --- | --- |
| `ADMIN_PASSWORD` | Dashboard password, generated when omitted |
| `API_KEY` | Primary secret used to derive three distinct API keys |
| `SESSION_SECRET` | Signs login sessions, generated when omitted |
| `HF_TOKEN` | Your Hugging Face read token, when required |
| `BIND_ADDRESS`, `HTTP_PORT` | Listen address and port, default `0.0.0.0:80` |
| `SESSION_SECURE` | Set to `true` when serving the dashboard over HTTPS |
| `VLLM_IMAGE`, `OMNI_IMAGE` | Configurable versions of the official model server images |
| `COMFY_REF`, `TORCH_*` | Versions used to build the ComfyUI image |
| `MAX_MODEL_LEN`, `GPU_MEMORY_UTILIZATION` | Default automatic context `auto` and GPU memory fraction `0.90`. Use an integer for a fixed context limit. |
| `START_TIMEOUT` | Model service startup timeout in seconds |

See [config/models.json](config/models.json) for model choices and ComfyUI file packages, and the [model guide](docs/models.md) for adding your own.

**HTTP on port 80 sends credentials unencrypted.** Restrict access to a private network or use an SSH tunnel or HTTPS. The dashboard container's Docker socket grants root-equivalent privileges. The tool is designed for one trusted administrator. See the [operations guide](docs/operations.md) for maintenance, credentials, and network configuration.

## Project layout and development

```text
install.sh                  Ubuntu installer and package download
compose.yaml                Dashboard, network, and build profile
containers/                 Dashboard and ComfyUI Dockerfiles
src/launcher/               Launcher, API proxy, and browser UI
config/models.json          Model catalog and destination paths
scripts/                    .env initialization and release packaging
tests/                      Controller and access-control tests
docs/                       Models, operations, and original project plan
```

The launcher uses Python 3.12 and FastAPI. The browser UI needs no Node dependencies or build step. DOM tests use Node.js and jsdom. The tests run without model downloads, a Docker daemon, or a GPU:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
bash -n install.sh scripts/package.sh
shellcheck install.sh scripts/package.sh
node --check src/launcher/static/app.js
npm ci
npm run test:ui
```

To validate Compose configuration, copy `.env.example` to `.env` and run `docker compose --profile build config --quiet`. GitHub Actions runs the tests and builds the release archive without running GPU models.

## Verification

The last alpha release passed 71 Python, HTTP, installer, and release tests and 11 DOM tests. Installer tests simulate Docker commands and verify that the upgrade preserves settings, restores the CPU dashboard after a startup failure, and can be retried. See the [UI testing guide](docs/ui-testing.md) for the repeatable Chromium test.

The first Ubuntu GPU server ran a Qwen2.5 1.5B Instruct chat request in vLLM, a FLUX.2 Klein 4B image request in vLLM-Omni, and a FLUX.1 Schnell FP8 image workflow with WebSocket forwarding in ComfyUI. Hardware and memory requirements vary by model. See the [GPU validation checks](docs/validation.md).

References include [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), [vLLM GPU](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/), and [vLLM-Omni Docker](https://docs.vllm.ai/projects/vllm-omni/en/stable/getting_started/installation/gpu/). See the [original project plan](docs/project-plan.md) for the initial goals and model discussion.
