"""Docker-toiminnot suoritetaan yhdessä työntekijässä, ilman shell-komentoja."""

import fnmatch
import json
import os
import shutil
import threading
import time
from pathlib import Path

import docker
import httpx
from docker.errors import ImageNotFound, NotFound
from huggingface_hub import HfApi, hf_hub_download

from .config import LABEL, PROJECTS, load_catalog, validate_repo


class BusyError(Exception):
    pass


class Manager:
    def __init__(self, settings, client=None):
        self.settings = settings
        self.client = client or docker.from_env(timeout=120)
        self.catalog = load_catalog(settings.catalog_path)
        self.operation = threading.Lock()
        self.state_lock = threading.Lock()
        self.state = {"phase": "idle", "project": None, "model": None,
                      "message": "Valitse ympäristö ja malli.", "error": None, "busy": False}
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        # Myös toisen ohjainprosessin käyttö estetään. Yksi ohjain, yksi työntekijä.
        import fcntl
        self.lock_file = (settings.data_dir / "controller.lock").open("w")
        try:
            fcntl.flock(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            self.lock_file.close()
            raise RuntimeError("Toinen hallintaprosessi on jo käynnissä.") from exc

    def update(self, **values):
        with self.state_lock:
            self.state.update(values)

    def get_container(self, project):
        try:
            container = self.client.containers.get(f"gpu-starter-{project}")
        except NotFound:
            return None
        if container.labels.get(LABEL) != project:
            raise RuntimeError(f"Kontin nimi gpu-starter-{project} on muun kontin käytössä.")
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
                state.update(phase="error", error="Mallipalvelu on pysähtynyt. Tarkista loki.")
            if sum(s == "running" for s in state["containers"].values()) > 1:
                state.update(phase="error", error="Useita ympäristöjä käynnissä. Pysäytä kaikki ennen jatkamista.")
        except Exception as exc:
            state.update(phase="error", error=self.settings.redact(exc))
        return state

    def select(self, project, model_id=None, custom_repo=None):
        if project not in PROJECTS:
            raise ValueError("Tuntematon ympäristö.")
        if custom_repo:
            if project == "comfyui":
                raise ValueError("ComfyUI käyttää mallipaketteja.")
            return {"id": "custom", "name": custom_repo,
                    "repo": validate_repo(custom_repo), "revision": "main"}
        for model in self.catalog[project]:
            if model["id"] == model_id:
                return model
        raise ValueError("Valitse malli luettelosta.")

    def submit(self, project=None, model_id=None, custom_repo=None):
        model = self.select(project, model_id, custom_repo) if project else None
        if not self.operation.acquire(blocking=False):
            raise BusyError("Edellinen toiminto on vielä kesken.")
        self.update(busy=True, phase="stopping", error=None,
                    message="Pysäytetään edellinen ympäristö…")
        threading.Thread(target=self._work, args=(project, model), daemon=True).start()

    def stop_all(self):
        for project in PROJECTS:
            container = self.get_container(project)
            if container and container.status in ("running", "restarting", "paused"):
                if container.status == "paused":
                    container.unpause()
                container.stop(timeout=30)
                container.reload()
                if container.status not in ("exited", "created", "dead"):
                    raise RuntimeError(f"Ympäristö {project} ei pysähtynyt. Vaihto keskeytettiin.")

    def reconcile(self):
        # Ohjaimen uudelleenkäynnistys ei jatka vanhaa mallia ilman käyttäjän valintaa.
        try:
            self.stop_all()
        except Exception as exc:
            self.update(phase="error", error=self.settings.redact(exc),
                        message="Konttien alkutilan tarkistus epäonnistui.")

    def _work(self, project, model):
        container = None
        try:
            self.stop_all()
            self.update(project=None, model=None)
            if not project:
                self.update(phase="idle", message="Kaikki ympäristöt pysäytetty.")
                return
            self.update(project=project, model=model, phase="downloading",
                        message="Valmistellaan ympäristöä ja mallin latausta…")
            self.ensure_image(project)
            model_path, revisions = self.download(project, model)
            self.update(phase="starting", message="Ladataan malli GPU:lle. Odotetaan palvelun vastausta…")
            old = self.get_container(project)
            if old:
                old.remove()
            container = self.create_container(project, model, model_path)
            container.start()
            self.wait_ready(project, container)
            record = {"project": project, "model": model, "revisions": revisions,
                      "image_id": container.image.id, "time": int(time.time())}
            path = self.settings.data_dir / "last-run.json"
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2))
            os.replace(temporary, path)
            self.update(phase="ready", message="Ympäristö on käyttövalmis.", error=None)
        except Exception as exc:
            cleanup_error = ""
            if container:
                try:
                    container.stop(timeout=10)
                except Exception as cleanup:
                    cleanup_error = f" Pysäytys epäonnistui: {cleanup}"
            self.update(phase="error", error=self.settings.redact(f"{exc}{cleanup_error}"),
                        message="Toiminto epäonnistui. Tarkista virhe ja palveluloki.")
        finally:
            self.update(busy=False)
            self.operation.release()

    def ensure_image(self, project):
        image = self.image_for(project)
        try:
            self.client.images.get(image)
        except ImageNotFound:
            if project == "comfyui":
                raise RuntimeError("ComfyUI-image puuttuu. Suorita asennus loppuun.")
            self.update(message=f"Ladataan Docker-image {image}…")
            for event in self.client.api.pull(image, stream=True, decode=True):
                if event.get("error"):
                    raise RuntimeError(event["error"])

    def image_for(self, project):
        return {"vllm": self.settings.vllm_image, "omni": self.settings.omni_image,
                "comfyui": self.settings.comfy_image}[project]

    def download(self, project, model):
        token = self.settings.hf_token or None
        api = HfApi(token=token)
        revisions = {}
        if project == "comfyui":
            for i, file in enumerate(model["files"], 1):
                revision = api.model_info(file["repo"], revision=file.get("revision", "main")).sha
                self.update(message=f"Ladataan {i}/{len(model['files'])}: {file['file']}…")
                source = hf_hub_download(file["repo"], file["file"], revision=revision,
                                         cache_dir=str(self.settings.hf_dir / "hub"), token=token)
                target = (self.settings.comfy_dir / file["target"]).resolve()
                if not target.is_relative_to(self.settings.comfy_dir.resolve()):
                    raise ValueError("Virheellinen mallin kohdepolku.")
                target.parent.mkdir(parents=True, exist_ok=True)
                # Kovalevylinkki ei onnistu eri Docker-volumeiden välillä.
                # Keskeytynyt kopio ei saa näkyä ComfyUI:ssa valmiina mallina.
                marker = target.with_suffix(target.suffix + ".revision")
                identity = f"{file['repo']}@{revision}:{file['file']}"
                if (not target.exists() or target.stat().st_size != Path(source).stat().st_size
                        or not marker.exists() or marker.read_text() != identity):
                    temporary = target.with_suffix(".partial")
                    shutil.copyfile(source, temporary)
                    os.replace(temporary, target)
                    marker.write_text(identity)
                revisions[file["repo"]] = revision
            return "", revisions
        revision = api.model_info(model["repo"], revision=model.get("revision", "main")).sha
        patterns = ("*.json", "*.safetensors", "*.model", "*.txt", "*.tiktoken", "*.jinja", "*.vocab", "*.merges")
        files = [f for f in api.list_repo_files(model["repo"], revision=revision)
                 if any(fnmatch.fnmatch(f, p) for p in patterns)]
        if not any(f.endswith(".safetensors") for f in files):
            raise ValueError("Mallista ei löytynyt safetensors-painoja. Valitse tuettu julkaisu.")
        source = None
        for i, file in enumerate(files, 1):
            self.update(message=f"Ladataan tiedosto {i}/{len(files)}: {file}…")
            source = hf_hub_download(model["repo"], file, revision=revision,
                                     cache_dir=str(self.settings.hf_dir / "hub"), token=token)
        snapshot = self.settings.hf_dir / "hub" / ("models--" + model["repo"].replace("/", "--")) / "snapshots" / revision
        return str(snapshot), {model["repo"]: revision}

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
            else:
                command += ["--max-model-len", str(self.settings.max_model_len),
                            "--gpu-memory-utilization", str(self.settings.gpu_memory_utilization)]
        return self.client.containers.create(
            self.image_for(project), command=command, entrypoint=entrypoint,
            name=f"gpu-starter-{project}", labels={LABEL: project},
            environment=env, volumes=volumes, network=self.settings.network,
            device_requests=[docker.types.DeviceRequest(count=1, capabilities=[["gpu"]])],
            shm_size="8g", init=True, restart_policy={"Name": "no"},
            log_config=docker.types.LogConfig(type="json-file", config={"max-size": "10m", "max-file": "3"}),
        )

    def wait_ready(self, project, container):
        url = self.upstream(project) + ("/system_stats" if project == "comfyui" else "/health")
        deadline = time.monotonic() + self.settings.start_timeout
        with httpx.Client(timeout=5, trust_env=False) as client:
            while time.monotonic() < deadline:
                container.reload()
                if container.status != "running":
                    raise RuntimeError("Malliprosessi pysähtyi ennen käyttövalmiutta. Katso loki.")
                try:
                    if client.get(url).status_code == 200:
                        return
                except httpx.HTTPError:
                    pass
                time.sleep(3)
        raise TimeoutError("Käynnistyksen aikaraja ylittyi. Tarkista loki ja START_TIMEOUT.")

    @staticmethod
    def upstream(project):
        return f"http://gpu-starter-{project}:" + ("8188" if project == "comfyui" else "8000")

    def logs(self, project):
        if project not in PROJECTS:
            raise ValueError("Tuntematon ympäristö.")
        container = self.get_container(project)
        return self.settings.redact(container.logs(tail=120).decode(errors="replace")) if container else "Ei lokia."

    def prepare(self):
        """Asennuksessa luodaan kaikki ympäristöt pysäytettyinä. Ei mallilatauksia."""
        self.stop_all()
        for project in PROJECTS:
            self.ensure_image(project)
            if not self.get_container(project):
                self.create_container(project, self.catalog[project][0])
