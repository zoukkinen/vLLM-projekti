# Select and add models

The model catalog is stored in `config/models.json`. The dashboard also accepts a custom `organization/model` for vLLM and Omni. The field accepts only a Hugging Face model ID. Command-line arguments, local paths, and arbitrary download URLs are rejected.

A custom ID does not guarantee compatibility. The starter kit downloads safetensors weights and standard configuration and tokenizer files. GGUF releases, models available only as `.bin` weights, and models that require `trust_remote_code` fall outside the automatic download path. Try a small model from the catalog before adding custom models.

## vLLM

The first model is `Qwen/Qwen2.5-1.5B-Instruct`, and the second is `Qwen/Qwen2.5-Coder-32B-Instruct`. vLLM receives the local path of the downloaded Hugging Face snapshot. Clients still use the original repository ID in the `model` field.

The default `MAX_MODEL_LEN=auto` asks vLLM to choose the longest context supported by the model that fits in GPU memory after the weights load. `GPU_MEMORY_UTILIZATION=0.90` is the default fraction of GPU memory vLLM can use. The context limit includes input and output tokens. The dashboard shows the effective value in the connection details when the model's `/v1/models` endpoint reports it. [vLLM context settings](https://docs.vllm.ai/en/v0.30.0/configuration/engine_args/)

In automatic mode Qwen2.5 Coder 32B Instruct uses the model card's YaRN extension, with an upper limit of 131,072 tokens before adjustment for GPU memory. A fixed `MAX_MODEL_LEN` uses the model's own context configuration. For other models automatic mode uses the downloaded model configuration. [Qwen Coder model card](https://huggingface.co/Qwen/Qwen2.5-Coder-32B-Instruct#processing-long-texts)

Automatic tool calling is enabled by default for vLLM and Omni chat models. The launcher selects a parser based on model family. Generating a tool call requires support from both the model and its chat template. Image generation models use their own pipeline settings. [vLLM tool calling guide](https://docs.vllm.ai/en/v0.30.0/features/tool_calling/)

The exact weight releases for the proposed 72B and 70B FP8 models are still undecided. The catalog lists verified choices only. The size of the weights excludes the KV cache and other runtime allocations.

## vLLM-Omni

The catalog includes FLUX.1 schnell, FLUX.1 dev, and FLUX.2 dev. The official Omni image starts the server with `vllm serve <snapshot> --omni ...`. See the [installation guide](https://docs.vllm.ai/projects/vllm-omni/en/stable/getting_started/installation/gpu/) for the image and command-line options and the [supported models list](https://docs.vllm.ai/projects/vllm-omni/en/latest/models/supported_models/) for supported implementations.

FLUX.2 dev is a demanding experiment. The kit omits automatic CPU offload, quantization, and model-specific deployment configurations. Startup may fail even on a 96 GB GPU. The dashboard displays the error and stops the failed container.

To use a gated repository, accept the terms on the Hugging Face model page with your account and put a read token from that account in `HF_TOKEN` in `.env`. You must accept the terms yourself. Check the image generation API parameters in the documentation for your model.

## ComfyUI

The packages download Comfy-Org FP8 checkpoints from the [Schnell repository](https://huggingface.co/Comfy-Org/Flux-1-Schnell) and the [Dev repository](https://huggingface.co/Comfy-Org/Flux-1-Dev). The installer places the weights in `models/checkpoints`. Select the corresponding file in ComfyUI's `Load Checkpoint` node and use a compatible FLUX workflow. The dashboard prepares the file and leaves your open workflow as it is.

Example of a new package:

```json
{
  "id": "custom-package",
  "name": "Custom ComfyUI model package",
  "note": "Describe the compatible workflow and loader nodes.",
  "files": [
    {
      "repo": "organization/model",
      "revision": "HUGGING_FACE_COMMIT",
      "file": "split_files/diffusion_models/model.safetensors",
      "target": "diffusion_models/model.safetensors"
    }
  ]
}
```

List the required text encoders and VAE in the same way. `target` is relative to the ComfyUI model directory. Rebuild the dashboard container after editing the catalog. A FLUX.2 package is planned once a specific set of model components and the workflow have been tested.

TRELLIS.2 and its ComfyUI extension are planned separately. The [official implementation](https://github.com/microsoft/TRELLIS.2) and its Blackwell dependencies are part of that work. The complete text → image → 3D → Blender workflow is still pending.
