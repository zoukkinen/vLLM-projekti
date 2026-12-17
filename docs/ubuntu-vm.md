# Ubuntu VM without a GPU

`--cpu-test` tests the real Ubuntu installation, Docker, and dashboard without a GPU. Model services are simulated. No actual language or image inference runs on the CPU in this mode.

## Prepare the VM

Use the x86_64 edition of Ubuntu Server 22.04, 24.04, or 26.04 LTS. For a lightweight dashboard test, start with 2 virtual CPU cores, 4 GiB of RAM, and 30 GiB of disk space. These are starting values for this test. Production inference and minimum requirements have not been measured.

The VM needs internet access to install Docker and Python dependencies. Enable SSH and find the VM's IP address. This profile needs neither GPU passthrough nor an NVIDIA driver.

## Install in the VM from GitHub

Run these commands in the VM's Ubuntu terminal or over SSH:

```bash
sudo apt-get update
sudo apt-get install -y git ca-certificates
git clone https://github.com/zoukkinen/vLLM-projekti.git
cd vLLM-projekti
sudo bash install.sh --cpu-test
```

You can clone directly in the VM. The clone excludes your workstation's `.env` and passwords. Reuse an existing checkout if you have one.

The installer copies files to `/opt/gpu-starter-cpu`, creates separate random credentials, and starts only the dashboard container. The `gpu-starter-cpu` Compose project and `gpu-starter-cpu-state` volume are separate from the GPU installation.

In CPU test mode, the installer skips the `nvidia-smi` requirement, NVIDIA Container Toolkit, the CUDA test container, the ComfyUI build, and the vLLM and Omni image pulls. It does not mount a Docker socket or GPU devices into the dashboard or configure the NVIDIA runtime.

## Open the dashboard

Look up the password in the VM:

```bash
sudo nano /opt/gpu-starter-cpu/.env
```

Open `http://VM-IP` in your workstation browser and use `ADMIN_PASSWORD`. The workstation's local preview uses its own password. Look for the preview notice to confirm CPU test mode.

If port 80 is taken, set `HTTP_PORT=8080` in the VM's `.env` and recreate the dashboard from a root shell:

```bash
sudo -i
cd /opt/gpu-starter-cpu
docker compose -f compose.cpu.yaml up -d --force-recreate launcher
exit
```

The new address is `http://VM-IP:8080`. NAT mode may require forwarding a port in the VM software. Use a private VM network or SSH tunnel, since HTTP sends credentials unencrypted.

## Acceptance criteria

- Installation completes without a GPU and the dashboard container is healthy.
- Login, incorrect password handling, and logout work.
- Simulated switches from vLLM to Omni to ComfyUI progress from download through readiness. Only one environment is active at a time.
- Authenticated users can see API instructions and test keys. The model API returns HTTP 501 in the preview.
- Starting the custom vLLM model `demo/fail` produces a recoverable test error.
- After the VM restarts, the dashboard returns and simulated model services wait for a new selection.
- `.env` credentials survive recreation of the dashboard container.

The installation directory is owned by root with permissions `0700`. Open a root shell for maintenance. Check status and logs in the VM:

```bash
sudo -i
cd /opt/gpu-starter-cpu
docker compose -f compose.cpu.yaml ps
docker compose -f compose.cpu.yaml logs --tail=100 launcher
curl -fsS http://127.0.0.1/healthz
exit
```

Confirm that the health response contains `"status":"ok"` and `"mode":"demo"`. Use the selected port if you changed the default.

## Test scope

These checks cover the CPU test profile. Verify GPU driver support, model server images, real downloads, the ComfyUI editor, and generation on the NVIDIA server, along with release of GPU memory between models.

Application and configuration tests cover CPU test mode. A clean VM installation was not run during the initial verification because the agent could not write to `/run/user/1000/libvirt`.
