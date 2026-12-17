"""Model volumes, cache inventory and space reservations for a single controller."""

import json
import os
import re
import shutil
import stat
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .messages import Message
from .config import validate_repo


GIB = 1024**3
RESERVE = 10 * GIB
BLOB_NAME = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")


class StorageError(RuntimeError):
    pass


def existing_path(path):
    while not path.exists():
        path = path.parent
    return path


def device(path):
    return existing_path(path).stat().st_dev


def regular_file(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return info if stat.S_ISREG(info.st_mode) else None


def allocations(paths, reclaimable=False):
    """Count filesystem blocks once, and exclude links we would leave behind."""
    blocks = {}
    references = Counter()
    for path in set(paths):
        info = regular_file(path)
        if info:
            key = info.st_dev, info.st_ino
            blocks[key] = info.st_blocks * 512, info.st_nlink
            references[key] += 1
    totals = Counter()
    for (disk, inode), (size, links) in blocks.items():
        if not reclaimable or references[disk, inode] >= links:
            totals[disk] += size
    return totals


@dataclass(frozen=True)
class DownloadFile:
    repo: str
    revision: str
    name: str
    size: int
    blob: str | None
    target: str | None = None
    gated: bool = False

    @property
    def identity(self):
        return f"{self.repo}@{self.revision}:{self.name}"


@dataclass
class CachedModel:
    repo: str
    directory: Path | None = None
    hf_files: list = field(default_factory=list)
    comfy_files: list = field(default_factory=list)
    partial: bool = False
    safe: bool = True
    managed: bool = False
    last_used: int | None = None
    pinned: bool = False

    @property
    def paths(self):
        return self.hf_files + self.comfy_files

    def reclaimable(self):
        return allocations(self.paths, reclaimable=True)

    def can_delete(self, protected):
        identified = self.managed or self.directory is not None
        return identified and self.safe and not self.pinned and self.repo not in protected


class ModelStorage:
    def __init__(self, settings, catalog):
        self.cache = settings.hf_dir / "hub"
        self.comfy = settings.comfy_dir
        self.state_path = settings.data_dir / "model-storage.json"
        self.last_run_path = settings.data_dir / "last-run.json"
        self.catalog_repos = {model["repo"] for project in ("vllm", "omni") for model in catalog[project]}
        self.comfy_sources = {}
        for model in catalog["comfyui"]:
            for item in model["files"]:
                self.catalog_repos.add(item["repo"])
                self.comfy_sources.setdefault(item["target"], set()).add((item["repo"], item["file"]))

    def settings(self):
        try:
            return json.loads(self.state_path.read_text())
        except FileNotFoundError:
            return {"automatic": False, "models": {}, "removed": []}

    def save(self, data):
        with tempfile.NamedTemporaryFile(mode="w", dir=self.state_path.parent, delete=False) as handle:
            path = Path(handle.name)
            try:
                json.dump(data, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
                os.replace(path, self.state_path)
            finally:
                path.unlink(missing_ok=True)

    def set_automatic(self, enabled):
        data = self.settings()
        data["automatic"] = enabled
        self.save(data)

    def set_pinned(self, repo, pinned):
        if repo not in self.inventory()[0]:
            raise StorageError(Message("model_not_cached", "The model was not found in the cache."))
        data = self.settings()
        data["models"].setdefault(repo, {})["pinned"] = pinned
        self.save(data)

    def record_download(self, repos):
        data = self.settings()
        if all(data["models"].get(repo, {}).get("managed") for repo in repos):
            return
        for repo in repos:
            data["models"].setdefault(repo, {})["managed"] = True
        self.save(data)

    def record_use(self, repos):
        data = self.settings()
        for repo in repos:
            data["models"].setdefault(repo, {}).update(managed=True, last_used=int(time.time()))
        self.save(data)

    def repository(self, repo):
        return self.cache / ("models--" + validate_repo(repo).replace("/", "--"))

    def comfy_target(self, relative):
        target = self.comfy / relative
        if not target.resolve().is_relative_to(self.comfy.resolve()) or target.is_symlink():
            raise StorageError(Message("invalid_comfy_target", "The destination path for the ComfyUI model is invalid."))
        return target

    def volumes(self):
        volumes = {}
        for label, root in (("Hugging Face", self.cache), ("ComfyUI", self.comfy)):
            volumes.setdefault(device(root), (root, []))[1].append(label)
        return volumes

    def inventory(self):
        models = {}
        unknown = []
        references = set()
        for folder in self.cache.glob("models--*"):
            repo = folder.name.removeprefix("models--").replace("--", "/", 1)
            try:
                validate_repo(repo)
            except ValueError:
                continue
            if folder.is_symlink() or not folder.is_dir():
                continue
            entry = CachedModel(repo, directory=folder)
            self.scan_repository(entry, references)
            if entry.paths:
                models[repo] = entry
        for repo in references:
            if repo in models:
                models[repo].safe = False

        for root, _, names in os.walk(self.comfy):
            for name in names:
                path = Path(root) / name
                if not regular_file(path) or path.suffix == ".revision":
                    continue
                relative = path.relative_to(self.comfy).as_posix()
                marker = path.with_suffix(path.suffix + ".revision")
                if relative in self.comfy_sources and regular_file(marker):
                    repo_and_revision, _, filename = marker.read_text(errors="replace").partition(":")
                    repo, _, revision = repo_and_revision.partition("@")
                    if (repo, filename) in self.comfy_sources[relative] and BLOB_NAME.fullmatch(revision):
                        models.setdefault(repo, CachedModel(repo)).comfy_files += [path, marker]
                        continue
                unknown.append(path)
        data = self.settings()
        try:
            previous = json.loads(self.last_run_path.read_text()).get("revisions", {})
        except (FileNotFoundError, ValueError):
            previous = {}
        for repo, entry in models.items():
            properties = data["models"].get(repo, {})
            entry.managed = repo in self.catalog_repos or repo in previous or properties.get("managed", False)
            entry.pinned = properties.get("pinned", False)
            entry.last_used = properties.get("last_used")
        return models, unknown

    def scan_repository(self, entry, references):
        folder = entry.directory
        disk = device(folder)
        for root, dirs, names in os.walk(folder):
            directory = Path(root)
            if directory == folder and set(dirs) - {"blobs", "snapshots", "refs", ".no_exist"}:
                entry.safe = False
            if any((directory / name).is_symlink() for name in dirs):
                entry.safe = False
            for name in tuple(dirs):
                subdir = directory / name
                if not subdir.is_symlink() and device(subdir) != disk:
                    entry.safe = False
                    dirs.remove(name)
            for name in names:
                path = directory / name
                category = path.relative_to(folder).parts[0]
                if path.is_symlink():
                    try:
                        link = path.resolve()
                    except (OSError, RuntimeError):
                        entry.safe = False
                        continue
                    if category != "snapshots" or not link.is_relative_to(folder / "blobs"):
                        entry.safe = False
                        if link.is_relative_to(self.cache.resolve()):
                            parts = link.relative_to(self.cache.resolve()).parts
                            if parts and parts[0].startswith("models--"):
                                references.add(parts[0].removeprefix("models--").replace("--", "/", 1))
                    continue
                if not regular_file(path):
                    entry.safe = False
                    continue
                entry.hf_files.append(path)
                if category == "blobs":
                    if directory != folder / "blobs" or not BLOB_NAME.fullmatch(name.removesuffix(".incomplete")):
                        entry.safe = False
                    entry.partial |= name.endswith(".incomplete")
                elif category not in ("snapshots", "refs", ".no_exist"):
                    entry.safe = False

    def snapshot(self, protected, active=()):
        models, unknown = self.inventory()
        total_by_disk = allocations([path for entry in models.values() for path in entry.paths] + unknown)
        volumes = []
        for disk, (root, labels) in self.volumes().items():
            usage = shutil.disk_usage(existing_path(root))
            volumes.append({"labels": labels, "free": usage.free, "total": usage.total,
                            "models": total_by_disk[disk], "reserve": RESERVE})
        rows = []
        for repo, entry in sorted(models.items()):
            status = "unknown"
            if repo in active:
                status = "active"
            elif entry.partial:
                status = "partial"
            elif entry.managed and entry.safe and entry.last_used:
                status = "ready"
            rows.append({"repo": repo, "status": status, "last_used": entry.last_used,
                         "hf_bytes": sum(allocations(entry.hf_files).values()),
                         "comfy_bytes": sum(allocations(entry.comfy_files).values()),
                         "reclaimable": sum(entry.reclaimable().values()) if entry.can_delete(protected) else 0,
                         "pinned": entry.pinned, "protected": repo in protected,
                         "deletable": entry.can_delete(protected)})
        data = self.settings()
        return {"available": True, "volumes": volumes, "models": rows, "automatic": data["automatic"],
                "unknown_comfy_bytes": sum(allocations(unknown).values()), "removed": data["removed"]}

    def delete(self, repo, protected, disks=None):
        entry = self.inventory()[0].get(repo)
        if not entry or not entry.can_delete(protected):
            raise StorageError(Message("model_cannot_delete", "The model cannot be deleted. Check its status and whether it is pinned."))
        automatic = disks is not None
        if automatic and (not entry.managed or entry.partial or not entry.last_used):
            raise StorageError(Message("model_cannot_evict", "Automatic deletion requires a recognized, complete model."))
        data = self.settings()
        # Clear usage first so an interrupted deletion cannot be treated as a complete model.
        data["models"].setdefault(repo, {}).pop("last_used", None)
        self.save(data)
        for path in entry.comfy_files:
            if disks is None or device(path) in disks:
                path.unlink(missing_ok=True)
        if entry.directory and (disks is None or device(entry.directory) in disks):
            shutil.rmtree(entry.directory)
        if (entry.directory and entry.directory.exists()) or any(path.exists() for path in entry.comfy_files):
            data["models"][repo]["last_used"] = entry.last_used
        else:
            data["models"].pop(repo, None)
        data["removed"] = [{"repo": repo, "automatic": automatic, "time": int(time.time())}] + data["removed"][:9]
        self.save(data)

    def cache_bytes(self, file):
        repo = self.repository(file.repo)
        cached = repo / "snapshots" / file.revision / file.name
        blob = repo / "blobs" / file.blob if file.blob else None
        if cached.exists() and cached.resolve().is_relative_to(repo.resolve()) and cached.stat().st_size == file.size:
            return 0
        if blob and (info := regular_file(blob)) and info.st_size == file.size:
            return 0
        partial = regular_file(blob.with_suffix(".incomplete")) if blob else None
        already = min(partial.st_size, partial.st_blocks * 512) if partial else 0
        return file.size - min(file.size, already)

    def copy_bytes(self, file):
        if file.target is None:
            return 0
        target = self.comfy_target(file.target)
        marker = target.with_suffix(target.suffix + ".revision")
        info = regular_file(target)
        if info and info.st_size == file.size and regular_file(marker) and marker.read_text() == file.identity:
            return 0
        return file.size

    def download_bytes(self, files):
        unique = {}
        for file in files:
            if file.target is not None and not self.copy_bytes(file):
                continue
            unique.setdefault((file.repo, file.blob or file.name), file)
        return sum(self.cache_bytes(file) for file in unique.values())

    def requirements(self, files):
        needed = Counter()
        needed[device(self.cache)] += self.download_bytes(files)
        needed[device(self.comfy)] += sum(self.copy_bytes(file) for file in files)
        return needed

    def fit(self, needed):
        volumes = self.volumes()
        return {disk: max(0, size + RESERVE - shutil.disk_usage(existing_path(volumes[disk][0])).free)
                for disk, size in needed.items() if size}

    def eviction_plan(self, shortage, protected):
        if not any(shortage.values()):
            return [], shortage
        models = self.inventory()[0]
        candidates = sorted((entry for entry in models.values() if entry.managed and entry.can_delete(protected)
                             and entry.last_used and not entry.partial), key=lambda entry: (entry.last_used, entry.repo))
        left = dict(shortage)
        chosen = []
        for entry in candidates:
            reclaimed = entry.reclaimable()
            if any(left[disk] and reclaimed[disk] for disk in left):
                chosen.append(entry.repo)
                left = {disk: max(0, missing - reclaimed[disk]) for disk, missing in left.items()}
            if not any(left.values()):
                break
        return chosen if not any(left.values()) else [], left

    def preview(self, files, protected):
        needed = self.requirements(files)
        shortage = self.fit(needed)
        candidates, remaining = self.eviction_plan(shortage, protected | {file.repo for file in files})
        return {"download_bytes": self.download_bytes(files),
                "copy_bytes": sum(self.copy_bytes(file) for file in files),
                "shortage_bytes": sum(shortage.values()), "remaining_bytes": sum(remaining.values()),
                "candidates": candidates, "automatic": self.settings()["automatic"]}

    def check(self, needed):
        shortage = sum(self.fit(needed).values())
        if shortage:
            raise StorageError(Message("disk_full", "Insufficient disk space. The download needs {shortage:.1f} GiB more (including the 10 GiB reserve).", shortage=round(shortage / GIB, 1)))

    def make_room(self, files, protected):
        needed = self.requirements(files)
        protected = protected | {file.repo for file in files}
        if self.settings()["automatic"]:
            while True:
                shortage = self.fit(needed)
                candidates, _ = self.eviction_plan(shortage, protected)
                if not candidates:
                    break
                self.delete(candidates[0], protected, disks={disk for disk, size in shortage.items() if size})
        self.check(needed)
