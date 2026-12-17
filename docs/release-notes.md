# GPU Studio v0.1.0-alpha.7

An NVIDIA GPU prerelease for Ubuntu servers. The default installation prepares vLLM, vLLM-Omni, and ComfyUI, then starts the password-protected dashboard. Model weights are downloaded the first time a model is selected.

## Changes in this version

- By default, vLLM fits the context length to the model and available GPU memory. Qwen2.5 Coder 32B can use the long context described in its model card through YaRN.
- Automatic tool calling is enabled for vLLM and Omni chat models.
- The Qwen2 tool parser handles both underscore and hyphen spellings of tool tags, including in streaming responses.
- The effective context limit appears next to Model ID when the active API reports it.

## Installation

Download `install.sh` from the release. Check that `nvidia-smi` works on the server, then run:

```bash
sudo bash install.sh
```

If GPU Studio's CPU preview is already installed in `/opt/gpu-starter-cpu`, upgrade with:

```bash
sudo bash install.sh --from-cpu-test
```

The upgrade preserves credentials and port settings. The installer stops the CPU preview after preparing the GPU images and tries to restart it if the GPU dashboard fails to start. See the [operations guide](https://github.com/zoukkinen/vLLM-projekti/blob/main/docs/operations.md#upgrade-from-cpu-preview-to-nvidia-gpu-mode) for details and rollback commands.

Use `--cpu-test` on Ubuntu machines without a GPU. This mode simulates startup and model switching.

For existing GPU installations, see the [operations guide](https://github.com/zoukkinen/vLLM-projekti/blob/main/docs/operations.md#persistent-data-and-upgrades). Replace the old default with `MAX_MODEL_LEN=auto`, rebuild the dashboard container, and start the model from the dashboard.

## Verification

The default context setting, tool calling options, Qwen2 tag handling, and context display were verified locally.
