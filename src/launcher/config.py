import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .messages import Message

PROJECTS = ("vllm", "omni", "comfyui")
LABEL = "fi.gpu-starter.managed"


@dataclass
class Settings:
    password: str
    api_key: str
    session_secret: str
    hf_token: str = ""
    data_dir: Path = Path("/data")
    hf_dir: Path = Path("/hf")
    comfy_dir: Path = Path("/comfy-models")
    catalog_path: Path = Path("config/models.json")
    network: str = "gpu-starter"
    vllm_image: str = "vllm/vllm-openai:v0.30.0"
    omni_image: str = "vllm/vllm-omni:v0.30.0"
    comfy_image: str = "gpu-starter-comfyui:local"
    start_timeout: int = 1800
    max_model_len: int | str = "auto"
    gpu_memory_utilization: float = 0.9
    session_secure: bool = False
    demo_mode: bool = False
    updater_enabled: bool = False

    @classmethod
    def from_env(cls):
        context = os.environ.get("MAX_MODEL_LEN", "auto").lower()
        settings = cls(
            password=os.environ.get("ADMIN_PASSWORD", ""),
            api_key=os.environ.get("API_KEY", ""),
            session_secret=os.environ.get("SESSION_SECRET", ""),
            hf_token=os.environ.get("HF_TOKEN", ""),
            catalog_path=Path(os.environ.get("CATALOG_PATH", "config/models.json")),
            network=os.environ.get("NETWORK_NAME", "gpu-starter"),
            vllm_image=os.environ.get("VLLM_IMAGE", cls.vllm_image),
            omni_image=os.environ.get("OMNI_IMAGE", cls.omni_image),
            comfy_image=os.environ.get("COMFY_IMAGE", cls.comfy_image),
            start_timeout=int(os.environ.get("START_TIMEOUT", "1800")),
            max_model_len="auto" if context in ("auto", "-1") else int(context),
            gpu_memory_utilization=float(os.environ.get("GPU_MEMORY_UTILIZATION", ".9")),
            session_secure=os.environ.get("SESSION_SECURE", "false").lower() == "true",
            demo_mode=os.environ.get("DEMO_MODE", "false").lower() == "true",
            updater_enabled=os.environ.get("GPU_STUDIO_UPDATER") == "1",
        )
        if min(len(settings.password), len(settings.api_key), len(settings.session_secret)) < 16:
            raise ValueError("ADMIN_PASSWORD, API_KEY and SESSION_SECRET must be at least 16 characters long.")
        if not 0.1 <= settings.gpu_memory_utilization <= 0.95:
            raise ValueError("GPU_MEMORY_UTILIZATION must be between 0.1 and 0.95.")
        if settings.start_timeout < 30:
            raise ValueError("START_TIMEOUT is too small.")
        if isinstance(settings.max_model_len, int) and settings.max_model_len < 128:
            raise ValueError("MAX_MODEL_LEN must be auto or at least 128 tokens.")
        return settings

    def key_for(self, project):
        return "gpu-" + hmac.new(self.api_key.encode(), project.encode(), hashlib.sha256).hexdigest()

    def redact(self, message):
        value = str(message)
        for secret in (self.password, self.api_key, self.session_secret, self.hf_token,
                       *(self.key_for(p) for p in PROJECTS)):
            if secret:
                value = value.replace(secret, "[redacted]")
        return value


def load_catalog(path):
    catalog = json.loads(Path(path).read_text())
    if set(catalog) != set(PROJECTS) or any(not catalog[p] for p in PROJECTS):
        raise ValueError("The model catalog must contain three environments.")
    for project, models in catalog.items():
        ids = set()
        for model in models:
            if model["id"] in ids:
                raise ValueError("Duplicate model ID.")
            ids.add(model["id"])
            if project != "comfyui":
                validate_repo(model["repo"])
            else:
                for file in model["files"]:
                    validate_repo(file["repo"])
                    for key in ("file", "target"):
                        path = Path(file[key])
                        if path.is_absolute() or ".." in path.parts or "\\" in str(path):
                            raise ValueError("Model paths must be relative.")
    return catalog


def validate_repo(repo):
    if not isinstance(repo, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
        raise ValueError(Message("invalid_repo", "Enter a Hugging Face model as organization/model."))
    if any(part.startswith(("-", ".")) or ".." in part for part in repo.split("/")):
        raise ValueError(Message("invalid_model_id", "Invalid model ID."))
    return repo
