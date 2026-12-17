import hashlib
import io
import json
from pathlib import Path
import tarfile

import pytest

from scripts import update_release as releases


VERSION = "v0.1.0-alpha.10"
REPOSITORY = "zoukkinen/vLLM-projekti"


def make_archive(path, members):
    with tarfile.open(path, "w:gz") as archive:
        for name, value in members.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(value)
            archive.addfile(entry, io.BytesIO(value))


@pytest.fixture
def assets(tmp_path):
    catalog = b"{}"
    manifest = {
        "version": VERSION,
        "commit": "a" * 40,
        "schema": 1,
        "protocol": 1,
        "catalog_sha256": hashlib.sha256(catalog).hexdigest(),
        "compose_sha256": {name: hashlib.sha256(b"content").hexdigest() for name in releases.COMPOSE_FILES},
    }
    manifest_path = tmp_path / releases.MANIFEST_ASSET
    archive_path = tmp_path / releases.ARCHIVE_ASSET
    manifest_path.write_text(json.dumps(manifest))
    members = {name: b"content" for name in releases.REQUIRED_FILES}
    members["config/models.json"] = catalog
    members[releases.MANIFEST_FILENAME] = manifest_path.read_bytes()
    make_archive(archive_path, members)
    return manifest, {manifest_path.name: manifest_path, archive_path.name: archive_path}


def mock_stage(monkeypatch, source, paths, *, fail_verification=False):
    commands = []

    def gh(*args, **kwargs):
        commands.append(args)
        if args[0] == "view":
            return b'{"isDraft":false,"isImmutable":true,"isPrerelease":true}'
        if args[0] == "verify-asset" and fail_verification:
            raise releases.ReleaseError("release_verification_failed")

    def download(version, asset, target, maximum, **kwargs):
        assert version == VERSION
        target.write_bytes(paths[asset].read_bytes())

    monkeypatch.setattr(source, "_gh", gh)
    monkeypatch.setattr(source, "_download", download)
    return commands


def test_prerelease_order_and_channel():
    assert releases.valid_version(VERSION, "alpha")
    assert not releases.valid_version(VERSION, "stable")
    assert releases.valid_version("v0.1.0", "stable")
    assert not releases.valid_version("main", "alpha")
    assert not releases.valid_version("v0.01.0-alpha.1", "alpha")
    assert releases.version_key("v0.1.0-alpha.9") < releases.version_key(VERSION)
    assert releases.version_key(VERSION) < releases.version_key("v0.1.0")


def test_staging_verifies_both_assets_and_reads_matched_version(monkeypatch, tmp_path, assets):
    manifest, paths = assets
    source = releases.ReleaseSource(REPOSITORY, "alpha")
    commands = mock_stage(monkeypatch, source, paths)
    stages = []
    stage = tmp_path / "stage"
    stage.mkdir()
    assert source.stage(VERSION, stage, stages.append) == manifest
    assert [(entry[0], entry[1]) for entry in commands] == [
        ("view", VERSION), ("verify", VERSION),
        ("verify-asset", VERSION), ("verify-asset", VERSION),
    ]
    assert [Path(entry[2]).name for entry in commands if entry[0] == "verify-asset"] == [
        releases.MANIFEST_ASSET, releases.ARCHIVE_ASSET,
    ]
    assert stages == ["verifying", "downloading", "verifying", "downloading", "verifying"]


def test_failed_signature_leaves_staging_empty(monkeypatch, tmp_path, assets):
    _, paths = assets
    source = releases.ReleaseSource(REPOSITORY, "alpha")
    mock_stage(monkeypatch, source, paths, fail_verification=True)
    stage = tmp_path / "stage"
    stage.mkdir()
    with pytest.raises(releases.ReleaseError, match="release_verification_failed"):
        source.stage(VERSION, stage)
    assert list(stage.iterdir()) == []


def test_archive_rejects_non_source_members(tmp_path):
    archive = tmp_path / "bad.tar.gz"
    make_archive(archive, {"config/../private.txt": b"data"})
    destination = tmp_path / "stage"
    destination.mkdir()
    with pytest.raises(releases.ReleaseError, match="invalid_release_archive"):
        releases.extract_archive(archive, destination)
    assert list(destination.iterdir()) == []


def test_archive_rejects_excessive_expansion_before_parsing(tmp_path, monkeypatch):
    archive = tmp_path / "large.tar.gz"
    make_archive(archive, {"README.md": b"data" * 2048})
    destination = tmp_path / "stage"
    destination.mkdir()
    monkeypatch.setattr(releases, "MAX_TAR_BYTES", 4096)
    with pytest.raises(releases.ReleaseError, match="invalid_release_archive"):
        releases.extract_archive(archive, destination)
    assert list(destination.iterdir()) == []


def test_staging_rejects_manifest_mismatch(monkeypatch, tmp_path, assets):
    manifest, paths = assets
    manifest["commit"] = "b" * 40
    paths[releases.MANIFEST_ASSET].write_text(json.dumps(manifest))
    source = releases.ReleaseSource(REPOSITORY, "alpha")
    mock_stage(monkeypatch, source, paths)
    stage = tmp_path / "stage"
    stage.mkdir()
    with pytest.raises(releases.ReleaseError, match="invalid_release_manifest"):
        source.stage(VERSION, stage)


def test_latest_skips_unavailable_manual_releases(monkeypatch, assets):
    manifest, paths = assets
    source = releases.ReleaseSource(REPOSITORY, "alpha")
    mock_stage(monkeypatch, source, paths)

    def gh(*args, **kwargs):
        if args[0] == "list":
            response = [
                {"tagName": "v0.2.0", "isImmutable": False, "isPrerelease": False},
                {"tagName": "v0.1.0", "isImmutable": True, "isPrerelease": False},
                {"tagName": VERSION, "isImmutable": True, "isPrerelease": True},
            ]
        elif args[0] == "view":
            response = {
                "body": "Release notes",
                "assets": [{"name": name} for name in paths] if args[1] == VERSION else [],
            }
        else:
            assert args[1] == VERSION
            return b""
        return json.dumps(response).encode()

    monkeypatch.setattr(source, "_gh", gh)
    assert source.latest("v0.1.0-alpha.9", compose_sha256=manifest["compose_sha256"]) == {
        "version": VERSION,
        "url": f"https://github.com/{REPOSITORY}/releases/tag/{VERSION}",
        "notes": "Release notes",
    }
    assert source.latest("v0.1.0-alpha.9", compose_sha256={}) is None
