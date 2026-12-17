from collections import namedtuple
from pathlib import Path

import pytest

from launcher.config import load_catalog
from launcher.storage import RESERVE, DownloadFile, ModelStorage, StorageError, allocations
from conftest import FakeContainer
from test_manager import wait_finished


BLOCK = 4096
REVISION = "a" * 40
BLOB = "b" * 64
Usage = namedtuple("Usage", "total used free")


@pytest.fixture
def storage(settings):
    settings.data_dir.mkdir()
    return ModelStorage(settings, load_catalog(settings.catalog_path))


def blob(storage, repo, *, partial=False, blocks=1, digest=BLOB):
    folder = storage.repository(repo) / "blobs"
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / (digest + (".incomplete" if partial else ""))
    file.write_bytes(b"x" * BLOCK * blocks)
    return file


def free_space(monkeypatch, bytes_free):
    monkeypatch.setattr("launcher.storage.shutil.disk_usage",
                        lambda _: Usage(100 * RESERVE, 0, bytes_free() if callable(bytes_free) else bytes_free))


def used(storage, repo, at):
    data = storage.settings()
    data["models"].setdefault(repo, {}).update(managed=True, last_used=at)
    storage.save(data)


def test_partial_download_resumes_and_counts_same_disk(storage, monkeypatch):
    partial = blob(storage, "Qwen/Qwen2.5-Coder-32B-Instruct", partial=True, blocks=4)
    repo = "Qwen/Qwen2.5-Coder-32B-Instruct"
    file = DownloadFile(repo, REVISION, "weight.safetensors", 6 * BLOCK, BLOB)
    free_space(monkeypatch, RESERVE + BLOCK)
    preview = storage.preview([file], set())
    assert preview["download_bytes"] == 2 * BLOCK
    assert preview["shortage_bytes"] == BLOCK
    result = storage.snapshot(set())
    assert len(result["volumes"]) == 1
    assert result["volumes"][0]["labels"] == ["Hugging Face", "ComfyUI"]
    assert result["models"][0]["status"] == "partial"
    assert result["models"][0]["hf_bytes"] == partial.stat().st_blocks * 512
    assert not result["automatic"]


def test_rejected_preflight_keeps_the_current_model_running(manager, monkeypatch):
    current = manager.catalog["vllm"][0]
    old = FakeContainer("vllm", manager.client.containers.events, "running")
    manager.client.containers.items["gpu-starter-vllm"] = old
    manager.update(project="vllm", model=current, phase="ready", message="The model service is responding.")
    repo = "Qwen/Qwen2.5-Coder-32B-Instruct"
    file = DownloadFile(repo, REVISION, "weight.safetensors", 20 * BLOCK, BLOB)
    monkeypatch.setattr(manager, "plan_download", lambda *args: (file,))
    free_space(monkeypatch, RESERVE + BLOCK)
    manager.submit("vllm", "qwen-coder")
    wait_finished(manager)
    assert old.status == "running"
    assert not manager.client.containers.events
    assert manager.state["phase"] == "ready"
    assert manager.state["model"] == current
    assert "Insufficient disk space" in manager.state["error"]


def test_automatic_eviction_uses_oldest_and_keeps_protected_files(storage, monkeypatch):
    oldest = blob(storage, "custom/old")
    newer = blob(storage, "custom/recent")
    pinned = blob(storage, "custom/pinned")
    active = blob(storage, "custom/active")
    partial = blob(storage, "custom/unfinished", partial=True)
    unknown = blob(storage, "custom/unverified")
    paths = [oldest, newer, pinned, active, partial, unknown]
    for repo, time in (("custom/pinned", 1), ("custom/active", 2), ("custom/unfinished", 3),
                       ("custom/old", 4), ("custom/recent", 5)):
        used(storage, repo, time)
    storage.set_pinned("custom/pinned", True)
    storage.set_automatic(True)
    free_space(monkeypatch, lambda: RESERVE + sum(BLOCK for path in paths if not path.exists()))
    file = DownloadFile("custom/new", REVISION, "weight.safetensors", BLOCK, BLOB)
    storage.make_room([file], {"custom/active"})
    assert not oldest.exists()
    assert all(path.exists() for path in paths[1:])
    event = storage.settings()["removed"][0]
    assert event["repo"] == "custom/old"
    assert event["automatic"] is True


def test_impossible_download_deletes_nothing_and_shared_links_are_not_counted(storage, monkeypatch, tmp_path):
    cached = blob(storage, "custom/old")
    held = tmp_path / "shared-outside-cache"
    held.hardlink_to(cached)
    used(storage, "custom/old", 1)
    storage.set_automatic(True)
    free_space(monkeypatch, RESERVE)
    assert not allocations([cached], reclaimable=True)
    file = DownloadFile("custom/new", REVISION, "weight.safetensors", BLOCK, BLOB)
    with pytest.raises(StorageError, match="Insufficient disk space"):
        storage.make_room([file], set())
    assert cached.exists()
    assert held.exists()
    assert not storage.settings()["removed"]


def test_insufficient_space_keeps_all_candidates(storage, monkeypatch):
    oldest = blob(storage, "custom/old")
    newer = blob(storage, "custom/newer")
    used(storage, "custom/old", 1)
    used(storage, "custom/newer", 2)
    storage.set_automatic(True)
    free_space(monkeypatch, RESERVE)
    file = DownloadFile("custom/new", REVISION, "weight.safetensors", 3 * BLOCK, BLOB)
    assert storage.preview([file], set())["remaining_bytes"] == BLOCK
    with pytest.raises(StorageError, match="Insufficient disk space"):
        storage.make_room([file], set())
    assert oldest.exists() and newer.exists()


def test_manual_removal_keeps_external_checkpoints_and_unrecognized_cache(storage, settings):
    repo = "Comfy-Org/Flux-1-Schnell"
    filename = "flux1-schnell-fp8.safetensors"
    source = blob(storage, repo)
    target = settings.comfy_dir / "checkpoints" / filename
    target.parent.mkdir(parents=True)
    target.write_bytes(b"x" * BLOCK)
    marker = target.with_suffix(target.suffix + ".revision")
    marker.write_text(f"{repo}@{REVISION}:{filename}")
    external = target.with_name("my-checkpoint.safetensors")
    external.write_bytes(b"untouched")
    unexpected = blob(storage, "other/unmanaged")
    (unexpected.parent.parent / "notes.txt").write_text("personally managed data")
    file = DownloadFile(repo, REVISION, filename, BLOCK, BLOB, "checkpoints/" + filename)
    assert not any(storage.requirements([file]).values())
    with pytest.raises(StorageError):
        storage.delete(repo, {repo})
    with pytest.raises(StorageError):
        storage.delete("other/unmanaged", set())
    storage.delete(repo, set())
    assert not source.exists() and not target.exists() and not marker.exists()
    assert external.read_bytes() == b"untouched" and unexpected.exists()


def test_legacy_partial_repo_can_be_removed_manually(storage):
    weight = blob(storage, "custom/legacy", partial=True)
    entry = storage.snapshot(set())["models"][0]
    assert entry["status"] == "partial" and entry["deletable"]
    with pytest.raises(StorageError):
        storage.delete("custom/legacy", set(), disks={weight.stat().st_dev})
    storage.delete("custom/legacy", set())
    assert not weight.exists()


def test_other_repository_snapshot_protects_linked_blob(storage):
    cached = blob(storage, "custom/old")
    used(storage, "custom/old", 1)
    other = storage.repository("custom/another") / "snapshots" / REVISION
    other.mkdir(parents=True)
    (other / "shared.safetensors").symlink_to(cached)
    with pytest.raises(StorageError):
        storage.delete("custom/old", set())
    assert cached.exists()


def test_distinct_mounts_count_download_and_copy_separately(storage, settings, monkeypatch):
    monkeypatch.setattr("launcher.storage.device", lambda path: 2 if Path(path).is_relative_to(settings.comfy_dir) else 1)
    file = DownloadFile("Comfy-Org/Flux-1-Schnell", REVISION, "weights", BLOCK, BLOB, "weights")
    assert storage.requirements([file]) == {1: BLOCK, 2: BLOCK}
    assert [disk["labels"] for disk in storage.snapshot(set())["volumes"]] == [["Hugging Face"], ["ComfyUI"]]


def test_automatic_deletion_keeps_model_copy_on_unaffected_mount(storage, settings, monkeypatch):
    repo = "Comfy-Org/Flux-1-Schnell"
    weight = blob(storage, repo)
    target = settings.comfy_dir / "checkpoints" / "flux1-schnell-fp8.safetensors"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"x" * BLOCK)
    marker = target.with_suffix(target.suffix + ".revision")
    marker.write_text(f"{repo}@{REVISION}:{target.name}")
    used(storage, repo, 1)
    monkeypatch.setattr("launcher.storage.device", lambda path: 2 if Path(path).is_relative_to(settings.comfy_dir) else 1)
    storage.delete(repo, set(), disks={1})
    assert not weight.exists()
    assert target.exists() and marker.exists()
    assert storage.settings()["models"][repo]["last_used"] == 1


def test_gated_download_is_checked_before_eviction_or_model_switch(manager, monkeypatch):
    repo = "black-forest-labs/FLUX.1-schnell"
    file = DownloadFile(repo, REVISION, "weight.safetensors", BLOCK, BLOB, gated=True)
    monkeypatch.setattr(manager, "plan_download", lambda *args: (file,))
    monkeypatch.setattr(manager.storage, "make_room", lambda *args: pytest.fail("Eviction before authorization"))

    def denied(*args, **kwargs):
        raise StorageError("No access to the model")

    monkeypatch.setattr("launcher.manager.get_hf_file_metadata", denied)
    manager.submit("omni", "flux-schnell")
    wait_finished(manager)
    assert "No access" in manager.state["error"]
    assert not manager.client.containers.events
