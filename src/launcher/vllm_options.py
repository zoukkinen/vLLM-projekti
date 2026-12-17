"""Engine options derived from the downloaded model before container startup."""

import json
from pathlib import Path


QWEN_PARSER_NAME = "gpu_studio_qwen_hermes"
QWEN_PARSER_FILE = "qwen_tool_parser.py"
QWEN_PARSER_MOUNT = "/gpu-studio"
TOOL_PARSERS = {
    "deepseek_v3": "deepseek_v3",
    "deepseek_v32": "deepseek_v32",
    "glm4_moe": "glm45",
    "gpt_oss": "openai",
    "granite": "granite",
    "kimi_k2": "kimi_k2",
    "llama": "llama3_json",
    "llama4": "llama4_pythonic",
    "mistral": "mistral",
    "mixtral": "mistral",
}


def read_model_config(model_path):
    if model_path:
        try:
            config = json.loads((Path(model_path) / "config.json").read_text())
        except FileNotFoundError:
            return {}
        if isinstance(config, dict):
            return config
    return {}


def tool_parser(repo, config):
    name = repo.split("/", 1)[-1].lower()
    if name.startswith("hermes-"):
        return "hermes"
    if "qwen3-coder" in name:
        return "qwen3_coder"
    if "deepseek-v3.1" in name:
        return "deepseek_v31"
    if name.startswith("kimi-k2"):
        return "kimi_k2"
    if name.startswith("glm-4.7"):
        return "glm47"
    return TOOL_PARSERS.get(config.get("model_type"), "hermes")


def engine_options(project, model, model_path, settings):
    config = read_model_config(model_path)
    if project == "omni":
        # Diffusers packages declare image/video pipelines in model_index.json.
        if not config.get("model_type") or (Path(model_path) / "model_index.json").is_file():
            return []
    parser = tool_parser(model["repo"], config)
    if config.get("model_type") == "qwen2" and parser == "hermes":
        parser = QWEN_PARSER_NAME
    flags = ["--max-model-len", str(settings.max_model_len),
             "--enable-auto-tool-choice", "--tool-call-parser", parser]
    if parser == QWEN_PARSER_NAME:
        flags += ["--tool-parser-plugin", f"{QWEN_PARSER_MOUNT}/{QWEN_PARSER_FILE}"]
    if project == "vllm":
        flags += ["--gpu-memory-utilization", str(settings.gpu_memory_utilization)]
    long_context = model.get("long_context")
    if long_context and settings.max_model_len == "auto" and not (config.get("rope_scaling") or config.get("rope_parameters")):
        if config.get("max_position_embeddings") == long_context["rope_parameters"]["original_max_position_embeddings"]:
            flags += ["--hf-overrides", json.dumps(long_context)]
    return flags
