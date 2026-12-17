"""Run Docker operations in a single worker without shell commands."""

import fnmatch
import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import docker
import httpx
from docker.errors import ImageNotFound, NotFound
from huggingface_hub import HfApi, get_hf_file_metadata, hf_hub_download, hf_hub_url

from .messages import Message, message_fields, redact_error
from .config import LABEL, PROJECTS, load_catalog, validate_repo
from .storage import BLOB_NAME, DownloadFile, ModelStorage, StorageError, device
from .vllm_options import QWEN_PARSER_FILE, QWEN_PARSER_MOUNT, engine_options


class BusyError(Exception):
    pass


class Manager:
    def __init__(self, settings, client=None):
        self.settings = settings
        self.client = client or docker.from_env(timeout=120)
        self.catalog = load_catalog(settings.catalog_path)
        self.storage = ModelStorage(settings, self.catalog)
        self.operation = threading.Lock()
        self.state_lock = threading.Lock()
        self.state = {"phase": "idle", "project": None, "model": None, "context_length": None,
                      "message": Message("select_environment", "Select an environment and model."), "error": None, "busy": False}
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        # The file lock also prevents another controller process from running.
        import fcntl
        self.lock_file = (settings.data_dir / "controller.lock").open("w")
        try:
            fcntl.flock(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            self.lock_file.close()
            raise RuntimeError("Another controller process is already running.") from exc

    def update(self, **values):
        with self.state_lock:
            self.state.update(values)

    def get_container(self, project):
        try:
            container = self.client.containers.get(f"gpu-starter-{project}")
        except NotFound:
            return None
        if container.labels.get(LABEL) != project:
            raise RuntimeError(f"Another container already uses the name gpu-starter-{project}.")
        return container

    def snapshot(self):
        with self.state_lock:
            state = dict(self.state)
        state["containers"] = {}
        try:
            for project in PROJECTS:
                container = self.get_container(project)
                state["containers"][project] = container.status if container else "missing"
            active = state.get("project")
            if state["phase"] == "ready" and state["containers"].get(active) != "running":
                state.update(phase="error", error=Message("environment_stopped", "The model service stopped. Check the log."))
            if sum(s == "running" for s in state["containers"].values()) > 1:
                state.update(phase="error", error=Message("multiple_environments", "Several environments are running. Stop them all before continuing."))
        except Exception as exc:
            state.update(phase="error", error=redact_error(exc, self.settings.redact))
        for field in ("message", "error"):
            state.update(message_fields(state.get(field), field, self.settings.redact))
        return state

    def select(self, project, model_id=None, custom_repo=None):
        if project not in PROJECTS:
            raise ValueError(Message("unknown_environment", "Unknown environment."))
        if custom_repo:
            if project == "comfyui":
                raise ValueError(Message("comfy_uses_packages", "ComfyUI uses model packages."))
            repo = validate_repo(custom_repo)
            known = next((model for model in self.catalog[project] if model["repo"] == repo), {})
            return {**known, "id": "custom", "name": repo, "repo": repo, "revision": "main"}
        for model in self.catalog[project]:
            if model["id"] == model_id:
                return model
        raise ValueError(Message("select_model", "Select a model from the list."))

    def submit(self, project=None, model_id=None, custom_repo=None):
        model = self.select(project, model_id, custom_repo) if project else None
        if not self.operation.acquire(blocking=False):
            raise BusyError(Message("operation_busy", "The previous operation is still in progress."))
        with self.state_lock:
            previous = dict(self.state)
            self.state.update(busy=True, error=None)
            if project:
                if previous["phase"] != "ready":
                    self.state["phase"] = "checking"
                self.state["message"] = Message("checking_disk_space", "Checking the disk space required by the model…")
            else:
                self.state.update(phase="stopping", message=Message("stopping_environment", "Stopping the previous environment…"))
        threading.Thread(target=self._work, args=(project, model, previous), daemon=True).start()

    def protected_repos(self):
        with self.state_lock:
            project = self.state["project"]
            model = self.state["model"] or {}
            busy = self.state["busy"]
        protected = {model["repo"]} if busy and model.get("repo") else set()
        for candidate in PROJECTS:
            container = self.get_container(candidate)
            if container and container.status in ("running", "paused", "restarting"):
                if candidate != project or not model:
                    return set(self.storage.inventory()[0])
                if candidate == "comfyui":
                    # The editor can load a different checkpoint from the initial selection.
                    protected.update(repo for sources in self.storage.comfy_sources.values() for repo, _ in sources)
                elif model.get("repo"):
                    protected.add(model["repo"])
        return protected

    def storage_status(self):
        if self.settings.demo_mode or getattr(self, "is_demo", False):
            return {"available": False}
        with self.state_lock:
            model = (self.state["model"] or {}) if self.state["phase"] == "ready" else {}
        active = {model["repo"]} if model.get("repo") else {file["repo"] for file in model.get("files", [])}
        return self.storage.snapshot(self.protected_repos(), active)

    def storage_estimate(self, project, model_id, custom_repo):
        self.require_storage()
        model = self.select(project, model_id, custom_repo)
        return self.storage.preview(self.plan_download(project, model), self.protected_repos())

    def require_storage(self):
        if self.settings.demo_mode or getattr(self, "is_demo", False):
            raise StorageError(Message("storage_unavailable", "Model storage management is available in GPU installations."))

    def update_storage(self, action, repo=None, enabled=None):
        self.require_storage()
        if not self.operation.acquire(blocking=False):
            raise BusyError(Message("operation_busy", "The previous operation is still in progress."))
        try:
            if action == "delete":
                self.storage.delete(repo, self.protected_repos())
            elif action == "pin":
                self.storage.set_pinned(repo, enabled)
            else:
                self.storage.set_automatic(enabled)
            return self.storage_status()
        finally:
            self.operation.release()

    def stop_all(self):
        for project in PROJECTS:
            container = self.get_container(project)
            if container and container.status in ("running", "restarting", "paused"):
                if container.status == "paused":
                    container.unpause()
                container.stop(timeout=30)
                container.reload()
                if container.status not in ("exited", "created", "dead"):
                    raise RuntimeError(Message("stop_failed", "Could not switch environments because {project} did not stop.", project=project))

    def reconcile(self):
        # Leave models stopped after a controller restart until the user picks one.
        try:
            self.stop_all()
        except Exception as exc:
            self.update(phase="error", error=redact_error(exc, self.settings.redact),
                        message=Message("initial_check_failed", "Could not check the initial container state."))

    def _work(self, project, model, previous):
        container = None
        switching = False
        try:
            plan = self.plan_download(project, model) if project else ()
            if plan:
                self.check_access(plan)
                self.storage.make_room(plan, self.protected_repos())
                self.storage.record_download({file.repo for file in plan})
            switching = True
            self.update(phase="stopping", message=Message("stopping_environment", "Stopping the previous environment…"))
            self.stop_all()
            self.update(project=None, model=None, context_length=None)
            if not project:
                self.update(phase="idle", message=Message("environments_stopped", "All environments stopped."))
                return
            self.update(project=project, model=model, phase="downloading",
                        message=Message("preparing_download", "Preparing the environment and model download…"))
            self.ensure_image(project)
            model_path, revisions = self.download(project, model, plan)
            self.update(phase="starting", message=Message("starting_model", "Loading the model onto the GPU and waiting for the service…"))
            old = self.get_container(project)
            if old:
                old.remove()
            container = self.create_container(project, model, model_path)
            container.start()
            context_length = self.wait_ready(project, container)
            record = {"project": project, "model": model, "revisions": revisions,
                      "image_id": container.image.id, "time": int(time.time())}
            if context_length is not None:
                record["context_length"] = context_length
            path = self.settings.data_dir / "last-run.json"
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2))
            os.replace(temporary, path)
            if plan:
                self.storage.record_use(revisions)
            self.update(phase="ready", message=Message("environment_ready", "The environment is ready."), error=None,
                        context_length=context_length)
        except Exception as exc:
            cleanup_error = ""
            if container:
                try:
                    container.stop(timeout=10)
                except Exception as cleanup:
                    cleanup_error = f" Could not stop the container: {cleanup}"
            if not switching and previous["phase"] == "ready":
                self.update(phase="ready", error=redact_error(exc, self.settings.redact), message=previous["message"])
            else:
                self.update(phase="error", error=redact_error(exc, self.settings.redact, cleanup_error),
                            message=Message("operation_failed", "The operation failed. Check the error and service log."))
        finally:
            self.update(busy=False)
            self.operation.release()

    def ensure_image(self, project):
        image = self.image_for(project)
        try:
            self.client.images.get(image)
        except ImageNotFound:
            if project == "comfyui":
                raise RuntimeError(Message("missing_comfy_image", "The ComfyUI image is missing. Complete the installation."))
            self.update(message=Message("downloading_image", "Downloading Docker image {image}…", image=image))
            for event in self.client.api.pull(image, stream=True, decode=True):
                if event.get("error"):
                    raise RuntimeError(event["error"])

    def image_for(self, project):
        return {"vllm": self.settings.vllm_image, "omni": self.settings.omni_image,
                "comfyui": self.settings.comfy_image}[project]

    def plan_download(self, project, model):
        api = HfApi(token=self.settings.hf_token or None)
        metadata = {}

        def repo_files(repo, revision):
            key = repo, revision
            if key not in metadata:
                info = api.model_info(repo, revision=revision, files_metadata=True, timeout=15)
                if not info.sha or not BLOB_NAME.fullmatch(info.sha) or not info.siblings:
                    raise StorageError(Message("model_metadata_unavailable", "Could not retrieve file metadata for {repo}.", repo=repo))
                metadata[key] = info.sha, {file.rfilename: file for file in info.siblings}, bool(getattr(info, "gated", False))
            return metadata[key]

        def planned_file(repo, revision, file, gated, target=None):
            name = Path(file.rfilename)
            if name.is_absolute() or ".." in name.parts or "\\" in file.rfilename:
                raise StorageError(Message("invalid_repo_path", "Repository {repo} contains an invalid file path.", repo=repo))
            if file.size is None or file.size < 0:
                raise StorageError(Message("file_size_unavailable", "Could not determine the size of {name}. The download was skipped.", name=file.rfilename))
            blob = file.lfs.sha256 if file.lfs else file.blob_id
            if not blob or not BLOB_NAME.fullmatch(blob):
                blob = None
            return DownloadFile(repo, revision, file.rfilename, file.size, blob, target, gated)

        if project == "comfyui":
            files = []
            for item in model["files"]:
                repo = item["repo"]
                revision, remote, gated = repo_files(repo, item.get("revision", "main"))
                if item["file"] not in remote:
                    raise StorageError(Message("model_file_missing", "Model file {name} was missing from {repo}.", name=item['file'], repo=repo))
                files.append(planned_file(repo, revision, remote[item["file"]], gated, item["target"]))
            if not files:
                raise StorageError(Message("empty_comfy_package", "The ComfyUI package has no model files."))
            return files
        repo = model["repo"]
        revision, remote, gated = repo_files(repo, model.get("revision", "main"))
        patterns = ("*.json", "*.safetensors", "*.model", "*.txt", "*.tiktoken", "*.jinja", "*.vocab", "*.merges")
        files = [file for name, file in remote.items() if any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)]
        if not any(file.rfilename.endswith(".safetensors") for file in files):
            raise ValueError(Message("missing_weights", "The model has no safetensors weights. Select a supported release."))
        return [planned_file(repo, revision, file, gated) for file in files]

    def check_access(self, plan):
        checked = set()
        for file in sorted(plan, key=lambda item: not item.name.endswith(".safetensors")):
            if not file.gated or file.repo in checked or not self.storage.cache_bytes(file):
                continue
            if file.target is not None and not self.storage.copy_bytes(file):
                continue
            url = hf_hub_url(file.repo, file.name, revision=file.revision)
            get_hf_file_metadata(url, token=self.settings.hf_token or None, timeout=15)
            checked.add(file.repo)

    def download(self, project, model, plan=None):
        files = plan if plan is not None else self.plan_download(project, model)
        revisions = {}
        for i, file in enumerate(files, 1):
            revisions[file.repo] = file.revision
            if file.target is not None and not self.storage.copy_bytes(file):
                continue
            self.update(message=Message("downloading_file", "Downloading file {current}/{total}: {name}…", current=i, total=len(files), name=file.name))
            self.storage.check({device(self.storage.cache): self.storage.cache_bytes(file)})
            source = hf_hub_download(file.repo, file.name, revision=file.revision,
                                     cache_dir=str(self.storage.cache), token=self.settings.hf_token or None)
            if file.target is not None and (size := self.storage.copy_bytes(file)):
                self.storage.check({device(self.storage.comfy): size})
                target = self.storage.comfy_target(file.target)
                target.parent.mkdir(parents=True, exist_ok=True)
                # Expose the weights to the editor only once the copy is complete.
                temporary = target.with_suffix(".partial")
                if temporary.is_symlink():
                    raise StorageError(Message("invalid_comfy_temp_path", "The temporary path for the ComfyUI model is invalid."))
                shutil.copyfile(source, temporary)
                os.replace(temporary, target)
                marker = target.with_suffix(target.suffix + ".revision")
                if marker.is_symlink():
                    raise StorageError(Message("invalid_comfy_download_marker", "The ComfyUI model download marker is invalid."))
                marker.write_text(file.identity)
        if project == "comfyui":
            return "", revisions
        repo = model["repo"]
        return str(self.storage.repository(repo) / "snapshots" / revisions[repo]), revisions

    def create_container(self, project, model, model_path=None):
        volumes = {"gpu-starter-hf": {"bind": "/hf", "mode": "rw"}}
        env = {"HF_HOME": "/hf", "HF_TOKEN": self.settings.hf_token,
               "HF_HUB_DISABLE_XET": "1", "DO_NOT_TRACK": "1"}
        if project == "comfyui":
            command = ["--listen", "0.0.0.0", "--port", "8188", "--disable-auto-launch"]
            volumes.update({
                "gpu-starter-comfy-models": {"bind": "/opt/ComfyUI/models", "mode": "rw"},
                "gpu-starter-comfy-output": {"bind": "/opt/ComfyUI/output", "mode": "rw"},
                "gpu-starter-comfy-input": {"bind": "/opt/ComfyUI/input", "mode": "rw"},
                "gpu-starter-comfy-user": {"bind": "/opt/ComfyUI/user", "mode": "rw"},
            })
            entrypoint = ["python", "main.py"]
        else:
            entrypoint = ["vllm", "serve"]
            command = [model_path or model["repo"], "--host", "0.0.0.0", "--port", "8000",
                       "--served-model-name", model["repo"]]
            if project == "omni":
                command += ["--omni"]
            options = engine_options(project, model, model_path, self.settings)
            if "--tool-parser-plugin" in options:
                self.install_qwen_parser()
                volumes["gpu-starter-state"] = {"bind": QWEN_PARSER_MOUNT, "mode": "ro"}
            command += options
        return self.client.containers.create(
            self.image_for(project), command=command, entrypoint=entrypoint,
            name=f"gpu-starter-{project}", labels={LABEL: project},
            environment=env, volumes=volumes, network=self.settings.network,
            device_requests=[docker.types.DeviceRequest(count=1, capabilities=[["gpu"]])],
            shm_size="8g", init=True, restart_policy={"Name": "no"},
            log_config=docker.types.LogConfig(type="json-file", config={"max-size": "10m", "max-file": "3"}),
        )

    def install_qwen_parser(self):
        source = Path(__file__).with_name(QWEN_PARSER_FILE)
        destination = self.settings.data_dir / QWEN_PARSER_FILE
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
            temporary = Path(handle.name)
            try:
                handle.write(source.read_bytes())
                handle.flush()
                os.fchmod(handle.fileno(), 0o644)
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)

    def wait_ready(self, project, container):
        url = self.upstream(project) + ("/system_stats" if project == "comfyui" else "/health")
        deadline = time.monotonic() + self.settings.start_timeout
        with httpx.Client(timeout=5, trust_env=False) as client:
            while time.monotonic() < deadline:
                container.reload()
                if container.status != "running":
                    raise RuntimeError(Message("model_exit", "The model process stopped during startup. Check the log."))
                try:
                    if client.get(url).status_code == 200:
                        return self.reported_context_length(client, project)
                except httpx.HTTPError:
                    pass
                time.sleep(3)
        raise TimeoutError(Message("startup_timeout", "Startup timed out. Check the log and START_TIMEOUT."))

    def reported_context_length(self, client, project):
        if project == "comfyui":
            return None
        try:
            response = client.get(self.upstream(project) + "/v1/models")
            response.raise_for_status()
            models = response.json().get("data", [])
            for model in models:
                length = model.get("max_model_len")
                if type(length) is int and length > 0:
                    return length
        except (httpx.HTTPError, AttributeError, ValueError):
            pass
        return None

    @staticmethod
    def upstream(project):
        return f"http://gpu-starter-{project}:" + ("8188" if project == "comfyui" else "8000")

    def logs(self, project):
        if project not in PROJECTS:
            raise ValueError(Message("unknown_environment", "Unknown environment."))
        container = self.get_container(project)
        return self.settings.redact(container.logs(tail=120).decode(errors="replace")) if container else "No log available."

    def prepare(self):
        """Create all environments in the stopped state without downloading models."""
        self.stop_all()
        for project in PROJECTS:
            self.ensure_image(project)
            if not self.get_container(project):
                self.create_container(project, self.catalog[project][0])
