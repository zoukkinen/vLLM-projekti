"""Discover immutable GPU Studio releases and stage verified launcher sources."""

import gzip
import hashlib
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath


MANIFEST_FILENAME = "release.json"
MANIFEST_ASSET = "gpu-starter-release.json"
ARCHIVE_ASSET = "gpu-starter.tar.gz"
COMPOSE_FILES = ("compose.yaml", "compose.cpu.yaml")
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", re.ASCII)
NUMBER = r"(?:0|[1-9][0-9]{0,8})"
VERSION = re.compile(rf"v({NUMBER})\.({NUMBER})\.({NUMBER})(?:-alpha\.({NUMBER}))?", re.ASCII)
MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_EXTRACTED_BYTES = 64 * 1024 * 1024
MAX_TAR_BYTES = MAX_EXTRACTED_BYTES + 16 * 1024 * 1024
MAX_MANIFEST_BYTES = 8 * 1024
MAX_MEMBERS = 4096
MAX_NOTES_CHARS = 6000
ALLOWED_ROOTS = {
    ".dockerignore", ".env.example", ".github", ".gitignore", "AGENTS.md", "README.md",
    "compose.yaml", "compose.cpu.yaml", "config", "containers", "docs", "install.sh",
    "package-lock.json", "package.json", "pytest.ini", "requirements-browser.txt",
    "requirements-dev.txt", "requirements.txt", "scripts", "src", "tests", MANIFEST_FILENAME,
}
REQUIRED_FILES = {
    MANIFEST_FILENAME, "config/models.json", "containers/launcher.Dockerfile",
    "requirements.txt", "src/launcher/web.py", "src/launcher/static/index.html",
    "src/launcher/static/app.js", "compose.yaml", "compose.cpu.yaml",
}


class ReleaseError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def valid_version(value, channel):
    match = VERSION.fullmatch(value) if isinstance(value, str) else None
    return bool(match and (channel == "alpha" or channel == "stable" and match[4] is None))


def version_key(value):
    match = VERSION.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ReleaseError("invalid_release_version")
    return (*map(int, match.groups()[:3]), match[4] is None, int(match[4] or 0))


def read_manifest(path, version):
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_MANIFEST_BYTES + 1)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise ValueError
        manifest = json.loads(raw)
        if (
            not isinstance(manifest, dict)
            or manifest.get("version") != version
            or not isinstance(manifest.get("commit"), str)
            or not re.fullmatch(r"[a-f0-9]{40}", manifest["commit"])
            or not isinstance(manifest.get("catalog_sha256"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", manifest["catalog_sha256"])
            or not isinstance(manifest.get("compose_sha256"), dict)
            or set(manifest["compose_sha256"]) != set(COMPOSE_FILES)
            or any(not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value)
                   for value in manifest["compose_sha256"].values())
            or type(manifest.get("protocol")) is not int
            or type(manifest.get("schema")) is not int
        ):
            raise ValueError
    except (OSError, ValueError, UnicodeError) as error:
        raise ReleaseError("invalid_release_manifest") from error
    if manifest["protocol"] != 1 or manifest["schema"] != 1:
        raise ReleaseError("incompatible_release")
    return manifest


def unpack_tar(archive, output):
    remaining = MAX_TAR_BYTES
    with gzip.open(archive, "rb") as source:
        while chunk := source.read(min(1024 * 1024, remaining + 1)):
            remaining -= len(chunk)
            if remaining < 0:
                raise ReleaseError("invalid_release_archive")
            output.write(chunk)
    output.seek(0)


def extract_archive(archive, directory):
    directory = Path(directory)
    try:
        if directory.is_symlink() or not directory.is_dir() or any(directory.iterdir()):
            raise ReleaseError("invalid_release_archive")
        with tempfile.TemporaryFile(dir=directory.parent) as tar:
            unpack_tar(archive, tar)
            with tarfile.open(fileobj=tar, mode="r:") as source:
                files = extract_members(source, directory)
    except (OSError, EOFError, tarfile.TarError) as error:
        raise ReleaseError("invalid_release_archive") from error
    if not REQUIRED_FILES.issubset(files):
        raise ReleaseError("invalid_release_archive")


def extract_members(source, directory):
    paths = set()
    files = set()
    extracted_size = 0
    for index, member in enumerate(source, start=1):
        name = PurePosixPath(member.name)
        if (
            index > MAX_MEMBERS
            or not name.parts
            or name.is_absolute()
            or "\\" in member.name
            or any(ord(char) < 32 for char in member.name)
            or name.parts[0] not in ALLOWED_ROOTS
            or ".." in name.parts
            or name in paths
            or not (member.isdir() or member.isfile())
            or getattr(member, "sparse", None) is not None
        ):
            raise ReleaseError("invalid_release_archive")
        paths.add(name)
        target = directory.joinpath(*name.parts)
        if member.isdir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        extracted_size += member.size
        if member.size < 0 or extracted_size > MAX_EXTRACTED_BYTES:
            raise ReleaseError("invalid_release_archive")
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.extractfile(member) as content, target.open("xb") as output:
            shutil.copyfileobj(content, output)
        files.add(str(name))
    return files


def command(arguments, *, timeout=25, code="release_service_unavailable"):
    try:
        return subprocess.run(arguments, check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise ReleaseError(code) from error


def remaining(deadline, ceiling):
    if deadline is None:
        return ceiling
    available = deadline - time.monotonic()
    if available <= 0:
        raise ReleaseError("release_service_unavailable")
    return min(ceiling, available)


class ReleaseSource:
    def __init__(self, repository, channel):
        if not isinstance(repository, str) or not REPOSITORY.fullmatch(repository):
            raise ReleaseError("invalid_release_repository")
        if channel not in ("stable", "alpha"):
            raise ReleaseError("invalid_release_channel")
        self.repository = repository
        self.channel = channel

    def _gh(self, *args, **kwargs):
        return command(["gh", "release", *args, "--repo", f"github.com/{self.repository}"], **kwargs)

    def _release_url(self, version):
        return f"https://github.com/{self.repository}/releases/tag/{version}"

    def _download(self, version, asset, target, maximum, *, deadline=None):
        url = f"https://github.com/{self.repository}/releases/download/{version}/{asset}"
        command(
            ["curl", "--disable", "--fail", "--silent", "--location", "--max-redirs", "4",
             "--proto", "=https", "--proto-redir", "=https", "--max-filesize", str(maximum),
             "--connect-timeout", "6", "--max-time", "24", "--output", str(target), url],
            timeout=remaining(deadline, 26),
            code="release_download_failed",
        )
        if target.stat().st_size > maximum:
            raise ReleaseError("release_download_failed")

    def _verify(self, version, asset=None, *, deadline=None):
        args = ("verify", version) if asset is None else ("verify-asset", version, str(asset))
        self._gh(*args, timeout=remaining(deadline, 25), code="release_verification_failed")

    @staticmethod
    def _json(raw):
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError) as error:
            raise ReleaseError("release_service_unavailable") from error

    def latest(self, installed_version, *, compose_sha256):
        installed = version_key(installed_version)
        deadline = time.monotonic() + 38
        entries = self._json(self._gh(
            "list", "--exclude-drafts", "--limit", "30",
            "--json", "tagName,isImmutable,isPrerelease", timeout=remaining(deadline, 25),
        ))
        if not isinstance(entries, list):
            raise ReleaseError("release_service_unavailable")
        candidates = [
            entry["tagName"] for entry in entries if isinstance(entry, dict)
            and entry.get("isImmutable") is True
            and valid_version(entry.get("tagName"), self.channel)
            and (self.channel == "alpha" or entry.get("isPrerelease") is False)
            and version_key(entry["tagName"]) > installed
        ]
        for version in sorted(set(candidates), key=version_key, reverse=True):
            info = self._json(self._gh("view", version, "--json", "body,assets", timeout=remaining(deadline, 25)))
            if not isinstance(info, dict) or not isinstance(info.get("assets"), list):
                raise ReleaseError("release_service_unavailable")
            names = {item.get("name") for item in info["assets"] if isinstance(item, dict)}
            if not {MANIFEST_ASSET, ARCHIVE_ASSET}.issubset(names):
                continue
            with tempfile.TemporaryDirectory() as work:
                manifest_path = Path(work) / MANIFEST_ASSET
                try:
                    self._verify(version, deadline=deadline)
                    self._download(version, MANIFEST_ASSET, manifest_path, MAX_MANIFEST_BYTES, deadline=deadline)
                    self._verify(version, manifest_path, deadline=deadline)
                    if read_manifest(manifest_path, version)["compose_sha256"] != compose_sha256:
                        continue
                except ReleaseError as error:
                    if error.code == "incompatible_release":
                        continue
                    raise
            notes = info.get("body")
            return {"version": version, "url": self._release_url(version),
                    "notes": notes[:MAX_NOTES_CHARS] if isinstance(notes, str) else ""}
        return None

    def stage(self, version, directory, progress=lambda phase: None):
        if not valid_version(version, self.channel):
            raise ReleaseError("invalid_release_version")
        # A separate stable channel must also reject GitHub prereleases with a stable-looking tag.
        info = self._json(self._gh("view", version, "--json", "isDraft,isImmutable,isPrerelease"))
        if (not isinstance(info, dict) or info.get("isDraft") is not False
                or info.get("isImmutable") is not True
                or self.channel == "stable" and info.get("isPrerelease") is not False):
            raise ReleaseError("release_verification_failed")
        directory = Path(directory)
        with tempfile.TemporaryDirectory(dir=directory.parent) as work:
            manifest_path = Path(work) / MANIFEST_ASSET
            archive_path = Path(work) / ARCHIVE_ASSET
            progress("verifying")
            self._verify(version)
            progress("downloading")
            self._download(version, MANIFEST_ASSET, manifest_path, MAX_MANIFEST_BYTES)
            progress("verifying")
            self._verify(version, manifest_path)
            manifest = read_manifest(manifest_path, version)
            progress("downloading")
            self._download(version, ARCHIVE_ASSET, archive_path, MAX_ARCHIVE_BYTES)
            progress("verifying")
            self._verify(version, archive_path)
            extract_archive(archive_path, directory)
        embedded = read_manifest(directory / MANIFEST_FILENAME, version)
        if manifest != embedded:
            raise ReleaseError("invalid_release_manifest")
        if hashlib.sha256((directory / "config/models.json").read_bytes()).hexdigest() != manifest["catalog_sha256"]:
            raise ReleaseError("invalid_release_manifest")
        if any(hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest
               for name, digest in manifest["compose_sha256"].items()):
            raise ReleaseError("invalid_release_manifest")
        return manifest
