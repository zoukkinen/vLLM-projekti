# Operations and troubleshooting

The Docker commands on this page apply to the NVIDIA profile. For GPU-free tests with `compose.cpu.yaml`, see the [Ubuntu VM guide](ubuntu-vm.md).

<a name="päivitys-cpu-esikatselusta-nvidia-gpu-tilaan"></a>

## Upgrade from CPU preview to NVIDIA GPU mode

Check that `nvidia-smi` works on the server. Download the release installer and start the upgrade from a new directory:

```bash
mkdir -p ~/gpu-studio-alpha7
cd ~/gpu-studio-alpha7
curl -fsSLo install.sh https://github.com/zoukkinen/vLLM-projekti/releases/download/v0.1.0-alpha.7/install.sh
sudo bash install.sh --from-cpu-test
```

The installer copies the settings from `/opt/gpu-starter-cpu/.env` to the GPU installation at `/opt/gpu-starter`. The password, API keys, and dashboard address carry over. The installer stops the CPU dashboard only after preparing the GPU images. If the GPU dashboard fails its health check, the installer tries to restore the previously running CPU dashboard. The CPU preview container, files, and Docker volume are retained.

If the installation files were copied before an interruption, retry with `sudo bash /opt/gpu-starter/install.sh --from-cpu-test`. The installer then uses the settings saved in the GPU installation directory.

Check that `/healthz` on the dashboard address returns `{"status":"ok","mode":"gpu"}`. Then start the small Qwen2.5 1.5B Instruct model from the dashboard and make an API request.

If you roll back to the CPU preview manually, first stop any active GPU model from the dashboard. Then run:

```bash
sudo docker compose --project-directory /opt/gpu-starter stop launcher
sudo docker compose --project-directory /opt/gpu-starter-cpu -f /opt/gpu-starter-cpu/compose.cpu.yaml start launcher
```

## What the installer changes

`install.sh` is intended for a dedicated Ubuntu LTS test server and requires root. By default it copies the project to `/opt/gpu-starter`, creates a `.env` file with permissions `0600`, installs Docker Engine from its official apt repository if needed, and installs NVIDIA Container Toolkit from NVIDIA's apt repository.

The installer uses an existing Docker setup if Engine and Compose are working. Conflicting packages are left in place. If the NVIDIA runtime is unavailable, the installer backs up any existing `/etc/docker/daemon.json`, configures the runtime, and restarts Docker. This may affect other containers on the server. GPU drivers are managed separately.

The installer then checks GPU visibility inside a CUDA container, builds the dashboard and ComfyUI, pulls the vLLM and Omni images, and creates three stopped GPU containers. Only the dashboard container starts automatically when the server reboots.

The installation directory is owned by root with permissions `0700`. Run `sudo -i` before `cd /opt/gpu-starter` and return to your normal shell with `exit`. Running the installer again from that directory preserves `.env`. If the dashboard is running, first stop the GPU environment from the UI and then run `docker compose stop launcher`. Otherwise the launcher lock prevents preparation. The installer refuses to overwrite an unrelated, non-empty directory.

## Ports and credentials

Only the dashboard container's port `8080` is published to the host on `HTTP_PORT`, which defaults to 80. The GPU containers publish no host ports. The dashboard proxies both `/v1/` and `/comfy/`.

- Dashboard password: `ADMIN_PASSWORD` in `.env`.
- Primary API secret: `API_KEY`. The dashboard derives distinct keys for vLLM, Omni, and ComfyUI.
- Session signing key: `SESSION_SECRET`. Sessions last eight hours.
- Hugging Face credential: `HF_TOKEN`. It is used by downloads and model containers and is kept out of the browser.

Changing the password invalidates existing login sessions. Changing `API_KEY` rotates all three API keys. Generate a random secret with a command such as `openssl rand -hex 32`. Recreate the dashboard after changing the setting:

```bash
sudo -i
cd /opt/gpu-starter
docker compose up -d --force-recreate launcher
exit
```

When the launcher restarts, it stops the managed GPU containers to establish a known initial state. Select a model to start it again. Secrets are excluded from `last-run.json` and dashboard logs.

HTTP on port 80 sends the password, cookie, API key, and content unencrypted. Use a private network restricted by the UpCloud firewall, an SSH tunnel, or an HTTPS reverse proxy. Docker-published ports can bypass UFW rules. Behind HTTPS, set `SESSION_SECURE=true`, preserve the Host header, and proxy WebSocket connections.

For SSH access, set `BIND_ADDRESS=127.0.0.1`, recreate the container, and run the following from the workstation:

```bash
ssh -L 8080:127.0.0.1:80 ubuntu@SERVER-IP
```

Open the dashboard at `http://localhost:8080`. Keep the tunnel open while the application makes API requests.

## Switching models and handling errors

On new installations, `MAX_MODEL_LEN=auto` fits context to the model and available GPU memory. If your existing `.env` contains the old default `MAX_MODEL_LEN=8192`, change it to `auto` and recreate the dashboard container. Start the model from the dashboard and check the effective context length in the connection details. Keep a fixed value if you set a deliberate context limit.

The launcher accepts one operation at a time. A concurrent start request returns HTTP 409. It stops all three managed GPU containers before downloading or starting a model. If a stop fails, the switch is aborted. The launcher manages only containers marked with its own label.

The phases are `stopping → downloading → starting → ready`. Readiness requires a successful model service HTTP check. The API returns 503 when no suitable environment is ready. The timeout covers startup, after the download. If startup fails, the new container is stopped. Restart the previous model from the dashboard if needed.

Long downloads block other operations and cannot be canceled from the dashboard. During maintenance, stop the dashboard container to interrupt a download, then stop the GPU containers as well. Hugging Face's cache lets the library resume partial downloads when supported.

```bash
sudo -i
cd /opt/gpu-starter
docker compose logs --tail=100 launcher
docker logs --tail=100 gpu-starter-vllm
docker logs --tail=100 gpu-starter-omni
docker logs --tail=100 gpu-starter-comfyui
nvidia-smi
df -h
exit
```

To stop everything in an emergency without using the dashboard:

```bash
sudo -i
cd /opt/gpu-starter
docker compose stop launcher
docker stop gpu-starter-vllm gpu-starter-omni gpu-starter-comfyui
exit
```

`docker compose down` stops only the Compose-managed dashboard. Stop the GPU containers created through the SDK separately. Starting them manually bypasses the launcher's one-operation limit. The launcher manages its own GPU containers only.

<a name="pysyvät-tiedot-ja-päivitys"></a>

## Persistent data and upgrades

Install compatible launcher releases from **Software updates** after setting up the [host updater](ui-managed-update-setup.md). On a managed installation, use the Compose override from that guide when managing the launcher from the command line.

Docker volumes are `gpu-starter-state`, `gpu-starter-hf`, `gpu-starter-comfy-models`, `gpu-starter-comfy-input`, `gpu-starter-comfy-output`, and `gpu-starter-comfy-user`. The model cache and ComfyUI directories can hold separate copies of the same weight file. The **Disk space and models** section shows both and counts shared free space once when the volumes use the same disk.

Select **Estimate download space** on the model card to check a new model's needs. Before switching environments, the dashboard checks whether the download and any ComfyUI copy fit. It leaves 10 GiB of free space per disk after downloading. The estimate includes only missing files and the required copy space.

Use the model list to delete recognized cached Hugging Face revisions and managed model copies. You can also remove files from interrupted downloads once they have stopped. Choose **Keep model** to pin a model and protect it. Optional automatic removal starts with the least recently used verified model and runs only during a new download's space check. It is off by default. Active, incomplete, and unrecognized models are protected from automatic removal. ComfyUI workflows and outputs are preserved. Previously downloaded models appear in the list, which records use after each successful start.

Before upgrading, back up `.env`, `config/models.json`, the state volume, and ComfyUI's input, output, and user volumes. Stop the environments, update the source files, and keep your local `.env`. Rebuild:

```bash
sudo -i
cd /opt/gpu-starter
docker compose --profile build build
docker compose up -d --force-recreate launcher
exit
```

Changes to model server images in `.env` apply the next time a model starts. Missing images are pulled automatically. Pin a verified image by digest after a successful GPU test. The actual Hugging Face commit and image ID from the last successful run are recorded in `last-run.json` in the state volume. The `main` revision can change between downloads. Set a commit in the catalog for reproducible runs.

The dashboard container's Docker socket grants root-equivalent access to the server. This test tool is intended for one trusted administrator. Restrict access to the dashboard password, model catalog, container images, and installation package to trusted users.
