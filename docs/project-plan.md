> Original project plan, November 6, 2026. This describes the starting point before the starter kit was built. See [README.md](../README.md) for current instructions.

# vLLM-projekti

An environment for experimenting with AI models on an Ubuntu server and using the results on a workstation. The first goal is **text → image → textured 3D model → Blender**. This phase is for testing only.

## Initial status

The repository contains the project plan and [contributor guidelines](../AGENTS.md). Installation, container configuration, integrations, and hardware testing are still pending at this stage.

The target hardware specified by the client is an NVIDIA RTX PRO 6000 Blackwell with 96 GB of GPU memory. The experiment is planned for UpCloud. Server availability, the actual GPU, Ubuntu version, system RAM, and disk space still need confirmation. This document proposes an architecture.

## First workflow

1. Write a prompt in ComfyUI and generate an image with FLUX.
2. Review and refine the image before proceeding.
3. Free the GPU memory used by image generation.
4. Use TRELLIS.2 to generate a 3D model from the image.
5. Export the result as GLB, transfer it to the workstation, and open it in Blender.

The first acceptance criterion is a textured object generated from text whose geometry and materials appear correctly in Blender. Assess topology, scale, material corrections, and any rigging separately. Blender can import the file directly.

## Runtimes and their roles

| Environment | Role in the experiment | Proposed implementation |
| --- | --- | --- |
| vLLM | Language model API, prompt assistance, and later coding experiments | Dedicated Docker container |
| vLLM-Omni | Compare image generation through an API | Dedicated Docker container with its required vLLM version |
| ComfyUI | Image generation and visual workflows | Dedicated environment |
| TRELLIS.2 | Textured 3D model from an image and GLB export | Start with a separate environment and choose a ComfyUI integration after testing |
| Blender on the workstation | Review and refine the result | Import the GLB |

The [vLLM installation guide](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/) covers Linux GPU installation and Docker. The [vLLM-Omni installation guide](https://docs.vllm.ai/projects/vllm-omni/en/latest/getting_started/installation/) lists compatible dependencies. Pin versions before implementation.

Omni's [supported model list](https://docs.vllm.ai/projects/vllm-omni/en/latest/models/supported_models/) includes FLUX.1-dev and FLUX.2-dev. Verify each quantization and container version on the target server. Microsoft's [TRELLIS.2 implementation](https://github.com/microsoft/TRELLIS.2) includes an image-to-3D example and GLB export. Test the Blackwell configuration separately.

AnythingLLM is an option for a future chat UI. The first image-to-3D workflow can be tested independently of a language model service.

## Sharing one GPU between runtimes

The plan is to run one memory-intensive environment on the GPU at a time. Stop vLLM before starting vLLM-Omni or vice versa. Apply the same memory management rules to ComfyUI and TRELLIS.2.

- Stop the previous model service and confirm its processes have exited.
- Check running processes and remaining GPU memory usage with `nvidia-smi`.
- Start the next environment, wait for the model to load, and run a small functional test.
- Keep model weights on persistent storage, with separate caches where needed.

Model services continue running after the browser closes. GPU memory must be managed explicitly across containers. A server reboot is outside the normal switching workflow.

## Candidate models and memory budget

The client's language model candidates are Qwen2.5 Coder 32B FP16, Qwen2.5 72B Instruct FP8, and DeepSeek R1 Distill 70B FP8. The image model candidates are FLUX.1-dev and FLUX.2-dev. The candidate for the 3D stage is TRELLIS.2.

Compatibility is still to be verified for each candidate. Record the exact Hugging Face model ID, revision, weight format, quantization, and runtime version. Availability on Hugging Face alone does not establish compatibility.

Treat the client's memory estimates as starting points. Measure peak usage across the entire stage, including weights, the language model's KV cache, intermediates, and other runtime allocations. Record context length, resolution, concurrency, and any CPU offloading with the results. Compare one large model with several small models by task later.

## Connect from a workstation

The proposal uses an SSH tunnel or private network for the ComfyUI browser interface and model APIs. Keep services off the public internet during the experiment. Initially, transfer the completed GLB to Blender. AI control of Blender is a later integration.

## Implementation and test plan

1. Confirm the server hardware, storage, and a Blackwell-compatible driver, CUDA, and PyTorch stack.
2. Test TRELLIS.2 with an existing image through GLB export and import into Blender.
3. Test FLUX independently and record the image, settings, generation time, and peak GPU memory usage.
4. Combine the two stages in a ComfyUI workflow after both work independently.
5. Test vLLM with one language model and vLLM-Omni as a separate image generation option.
6. Verify switching in both directions and check that no residual process is holding GPU memory.

Record software and model versions, inputs, settings, timings, memory usage, and errors in `docs/`. Record successful startup, successful generation, and verified output individually. Check the models' download and usage terms for test use.

## Decisions before installation

- UpCloud server details and administrative access.
- The first FLUX version and its exact weight release.
- TRELLIS.2 dependencies and GLB export on Blackwell.
- Choice of ComfyUI extension or integration with a separate TRELLIS service.
- Workstation OS, Blender version, and file transfer method.

Installation and startup commands are pending selection of the first configuration. At this stage a tested deployment procedure is still pending.
