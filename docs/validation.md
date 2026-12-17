# Verification on November 6, 2026

November 9 update: the local preview and new HTTP and DOM tests are available. 36 Python tests and 9 DOM tests passed. A real browser run was still pending at the time. See the [UI testing guide](ui-testing.md) for detailed results.

## Completed checks

- 26 tests passed on Python 3.12. Tests simulate the Docker client, model downloads, and upstream HTTP without running models on a GPU.
- Tests cover stopping the previous environment before a download, rejecting concurrent requests, stop failures, startup cleanup, container ownership, the launcher process lock, and creating three stopped environments without publishing host ports.
- HTTP tests cover login, CSRF, rate limiting, environment-specific keys, inactive APIs, the ComfyUI origin check, rejection of unauthenticated WebSockets, response streaming, and removing credentials from upstream requests.
- The `.env` tests cover random credentials, permissions `0600`, preserving settings, and rejecting shell expressions.
- `shellcheck install.sh scripts/package.sh`, `bash -n`, `node --check`, and `docker compose --profile build config --quiet` passed.
- Verified release archive creation, SHA-256, and the file list. Tested release installer generation with an example URL. Publication to GitHub was still pending.
- Found `vllm/vllm-openai:v0.30.0` and `vllm/vllm-omni:v0.30.0` for amd64 in the official Docker Hub repositories. PyTorch's official guide lists the combination of torch 2.10.0, torchvision 0.25.0, and CUDA 12.8 used here.

In the sandbox, waking the asyncio loop from a thread stalled even in a small standalone test. The test run used an external driver to limit selector waits to 20 milliseconds. Application code and test expectations stayed the same. Run the tests in a standard GitHub Actions environment as well.

## Checks pending at the time

The sandbox blocked Docker socket access. The Ubuntu installer was not run in a system-modifying mode, and containers were not built or started. Chromium was blocked with `Operation not permitted`, so visual inspection and testing a real ComfyUI editor were still pending.

Verify the following on the first Ubuntu GPU server:

1. Clean installation and GPU visibility inside the container.
2. Login, incorrect password handling, and blocked unauthenticated access to the dashboard, ComfyUI, and the API.
3. Download and start a small Qwen model and check the response to the dashboard's sample API request.
4. Switch from Qwen to Omni to ComfyUI and back to Qwen. Use `nvidia-smi` to check that the previous model process has released GPU resources.
5. Verify ComfyUI static files, file uploads, WebSocket progress, and one FLUX image at `/comfy/`.
6. Check a failed download, missing HF access, an oversized model, and a startup timeout.
7. Reboot the server. Only the dashboard should start. Start the model again from the dashboard.
8. Verify that models, ComfyUI outputs, and the existing `.env` survive reinstallation.

TRELLIS.2 installation and image-to-3D export are outside the scope of this version's validation and installer.

## Ubuntu test mode without a GPU on November 9, 2026

Added `--cpu-test` and a separate `compose.cpu.yaml`. Two new tests check that the Compose project is isolated, the Docker socket and GPU devices are absent, and the application starts in simulation mode without invoking Docker or downloading models. Verified both Compose configurations, Bash syntax, and ShellCheck. 36 Python tests and 9 DOM tests passed.

A clean Ubuntu VM installation was still pending. The agent's libvirt connection was blocked by a read-only runtime directory. See the [Ubuntu VM guide](ubuntu-vm.md) for installation and acceptance criteria. The GPU installation remained a separate, untested step.

## Release preparation on December 17, 2026

- 46 Python, HTTP, and release tests and 9 DOM tests passed. The Python run used the previously described temporary driver because selector wakeups were restricted in the sandbox. Application code and test expectations stayed the same.
- Checked both Compose configurations, Bash syntax, ShellCheck, and JavaScript syntax.
- Fixed a race between `grep -q` and `pipefail` in the installer and corrected the checksum file path so users can verify packages directly from the release download directory.
- Added a release script that handles Git operations in a temporary directory and a source archive checker. The checker excludes local `.env` files, model weights, private keys, known token formats, and locally configured secrets.
- Two subagents reviewed the release process and CI. The release script ran with real Git and a mocked GitHub CLI, without remote changes.
- Browser assertions use the same 20-second timeout as browser actions. At this stage Chromium, a clean VM installation, and GPU runs were pending.
- Prepared the `v0.1.0-alpha.1` prerelease for the personal `zoukkinen/vLLM-projekti` repository. Publishing it to GitHub remained pending at that stage.
