"""Versioned, integrity-checked project archives for tactile graphics sessions."""
from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import zipfile
import zlib
from datetime import UTC, datetime
from typing import Any

FORMAT_NAME = "tactile-graphics-project"
SCHEMA_VERSION = 1
MAX_ARCHIVE_BYTES = 100_000_000
MAX_UNCOMPRESSED_BYTES = 200_000_000
MAX_MEMBER_BYTES = 50_000_000
MAX_FILES = 10_000
MAX_REVISIONS = 20
MAX_JSON_BYTES = 5_000_000
_ASSET_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,100}$")


class ProjectArchiveError(ValueError):
    """Raised when a project archive is invalid, unsafe, or unsupported."""


def _json_bytes(value: Any) -> bytes:
    try:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProjectArchiveError(f"Project data is not valid JSON: {exc}") from exc


def _parse_json(raw: bytes, *, label: str) -> Any:
    if len(raw) > MAX_JSON_BYTES:
        raise ProjectArchiveError(f"{label} exceeds the JSON size limit.")

    def reject_constant(value: str):
        raise ProjectArchiveError(f"{label} contains a non-finite number: {value}.")

    try:
        return json.loads(raw.decode("utf-8"), parse_constant=reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProjectArchiveError(f"{label} is not valid UTF-8 JSON.") from exc


def _asset_path(name: str, *, prefix: str = "assets") -> str:
    if not isinstance(name, str) or not _ASSET_NAME.fullmatch(name):
        raise ProjectArchiveError("Project asset names must be simple filenames without paths.")
    return f"{prefix}/{name}"


def _normalize_assets(assets: Any, *, prefix: str) -> dict[str, bytes]:
    if not isinstance(assets, dict):
        raise ProjectArchiveError("Project assets must be a filename-to-bytes mapping.")
    result: dict[str, bytes] = {}
    for name, content in assets.items():
        path = _asset_path(name, prefix=prefix)
        if not isinstance(content, bytes):
            raise ProjectArchiveError(f"Project asset {name!r} must contain bytes.")
        if len(content) > MAX_MEMBER_BYTES:
            raise ProjectArchiveError(f"Project asset {name!r} exceeds the per-file size limit.")
        result[path] = content
    return result


def _validate_project(project: Any, *, label: str) -> dict[str, Any]:
    if not isinstance(project, dict):
        raise ProjectArchiveError(f"{label} must be a JSON object.")
    state = project.get("state")
    provenance = project.get("provenance", {})
    if not isinstance(state, dict) or not isinstance(provenance, dict):
        raise ProjectArchiveError(f"{label} must contain state and provenance objects.")
    return project


def _write_entry(archive: zipfile.ZipFile, name: str, content: bytes) -> None:
    info = zipfile.ZipInfo(name)
    suffix = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    already_compressed = suffix in {"png", "jpg", "jpeg", "bmp", "webp"}
    compressed_size = len(zlib.compress(content, level=6)) if content and not already_compressed else len(content)
    high_ratio = bool(content) and compressed_size > 0 and len(content) / compressed_size > 200
    info.compress_type = (
        zipfile.ZIP_STORED if already_compressed or high_ratio else zipfile.ZIP_DEFLATED
    )
    info.external_attr = (stat.S_IFREG | 0o600) << 16
    archive.writestr(info, content)


def build_project_archive(
    project: dict[str, Any],
    assets: dict[str, bytes],
    revisions: list[dict[str, Any]] | None = None,
) -> bytes:
    """Create a deterministic-layout ZIP with hashes for all project and revision files."""
    _validate_project(project, label="Project")
    files: dict[str, bytes] = {"project.json": _json_bytes(project)}
    files.update(_normalize_assets(assets, prefix="assets"))

    if revisions is None:
        revisions = []
    if not isinstance(revisions, list) or len(revisions) > MAX_REVISIONS:
        raise ProjectArchiveError(f"Project history may contain at most {MAX_REVISIONS} revisions.")

    revision_manifest = []
    for index, revision in enumerate(revisions, start=1):
        if not isinstance(revision, dict):
            raise ProjectArchiveError("Each project revision must be an object.")
        revision_project = _validate_project(revision.get("project"), label=f"Revision {index}")
        revision_assets = _normalize_assets(
            revision.get("assets", {}), prefix=f"revisions/{index:02d}/assets"
        )
        project_path = f"revisions/{index:02d}/project.json"
        files[project_path] = _json_bytes(revision_project)
        files.update(revision_assets)
        revision_manifest.append({
            "id": str(revision.get("id") or f"revision-{index:02d}")[:100],
            "label": str(revision.get("label") or f"Revision {index}")[:200],
            "created_at": str(revision.get("created_at") or "")[:64],
            "project_path": project_path,
            "asset_prefix": f"revisions/{index:02d}/assets/",
        })

    if len(files) + 1 > MAX_FILES:
        raise ProjectArchiveError(f"Project archive contains more than {MAX_FILES} files.")
    total = sum(len(content) for content in files.values())
    if total > MAX_UNCOMPRESSED_BYTES:
        raise ProjectArchiveError("Project archive exceeds the total uncompressed size limit.")

    manifest = {
        "format": FORMAT_NAME,
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(UTC).isoformat(),
        "files": {
            name: {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            for name, content in sorted(files.items())
        },
        "revisions": revision_manifest,
    }
    manifest_bytes = _json_bytes(manifest)
    if total + len(manifest_bytes) > MAX_UNCOMPRESSED_BYTES:
        raise ProjectArchiveError("Project archive exceeds the total uncompressed size limit.")
    files["manifest.json"] = manifest_bytes

    output = io.BytesIO()
    try:
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, content in sorted(files.items()):
                _write_entry(archive, name, content)
    except (OSError, zipfile.BadZipFile, RuntimeError, zlib.error) as exc:
        raise ProjectArchiveError(f"Could not create project archive: {exc}") from exc
    result = output.getvalue()
    if len(result) > MAX_ARCHIVE_BYTES:
        raise ProjectArchiveError("Compressed project archive exceeds the 100 MB limit.")
    return result


def load_project_archive(raw: bytes) -> dict[str, Any]:
    """Read and verify a project archive without extracting paths to the filesystem."""
    if not isinstance(raw, bytes) or not raw:
        raise ProjectArchiveError("The project file is empty.")
    if len(raw) > MAX_ARCHIVE_BYTES:
        raise ProjectArchiveError("Project archive exceeds the 100 MB upload limit.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw), "r")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ProjectArchiveError("The project file is not a valid ZIP archive.") from exc

    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_FILES:
            raise ProjectArchiveError(f"Project archive contains more than {MAX_FILES} files.")
        names = [item.filename for item in infos]
        if len(names) != len(set(names)):
            raise ProjectArchiveError("Project archive contains duplicate file paths.")
        total = 0
        for info in infos:
            path = info.filename
            if (
                not path or path.startswith(("/", "\\"))
                or "\\\\" in path or any(part in {"", ".", ".."} for part in path.split("/"))
                or ":" in path.split("/")[0]
            ):
                raise ProjectArchiveError("Project archive contains an unsafe file path.")
            mode = (info.external_attr >> 16) & 0xFFFF
            file_type = stat.S_IFMT(mode)
            if file_type not in {0, stat.S_IFREG}:
                raise ProjectArchiveError("Project archive may not contain links or special files.")
            if info.flag_bits & 0x1:
                raise ProjectArchiveError("Encrypted project archive entries are not supported.")
            if path == "manifest.json" and info.file_size > MAX_JSON_BYTES:
                raise ProjectArchiveError("Project manifest exceeds the JSON size limit.")
            if path.endswith("/project.json") or path == "project.json":
                if info.file_size > MAX_JSON_BYTES:
                    raise ProjectArchiveError("Project state JSON exceeds the size limit.")
            if info.file_size > MAX_MEMBER_BYTES and path != "manifest.json":
                raise ProjectArchiveError(f"Project archive member {path!r} exceeds the per-file limit.")
            if info.compress_size == 0 and info.file_size > 0:
                raise ProjectArchiveError("Project archive contains an invalid compression entry.")
            if info.compress_size and info.file_size / info.compress_size > 200:
                raise ProjectArchiveError("Project archive contains an excessive compression ratio.")
            total += info.file_size
        if total > MAX_UNCOMPRESSED_BYTES:
            raise ProjectArchiveError("Project archive exceeds the total uncompressed size limit.")
        if "manifest.json" not in names or "project.json" not in names:
            raise ProjectArchiveError("Project archive is missing its manifest or project state.")

        try:
            manifest = _parse_json(archive.read("manifest.json"), label="Project manifest")
        except (KeyError, zipfile.BadZipFile, RuntimeError, OSError, EOFError, NotImplementedError, zlib.error) as exc:
            raise ProjectArchiveError("Project manifest could not be read.") from exc
        if not isinstance(manifest, dict) or manifest.get("format") != FORMAT_NAME:
            raise ProjectArchiveError("This is not a Tactile Graphics Studio project archive.")
        if manifest.get("schema_version") != SCHEMA_VERSION:
            raise ProjectArchiveError(
                f"Unsupported project schema version: {manifest.get('schema_version')!r}."
            )
        expected = manifest.get("files")
        if not isinstance(expected, dict) or set(names) != set(expected) | {"manifest.json"}:
            raise ProjectArchiveError("Project archive contents do not match the manifest.")

        verified: dict[str, bytes] = {}
        for path, metadata in expected.items():
            if not isinstance(metadata, dict):
                raise ProjectArchiveError("Project manifest contains invalid file metadata.")
            if path == "manifest.json" or path not in names:
                raise ProjectArchiveError("Project manifest contains an invalid file reference.")
            if path != "project.json" and not (
                re.fullmatch(r"assets/[A-Za-z0-9][A-Za-z0-9._-]{0,100}", path)
                or re.fullmatch(r"revisions/\d{2}/project\.json", path)
                or re.fullmatch(r"revisions/\d{2}/assets/[A-Za-z0-9][A-Za-z0-9._-]{0,100}", path)
            ):
                raise ProjectArchiveError(f"Project archive contains an unsupported path: {path!r}.")
            try:
                content = archive.read(path)
            except (KeyError, zipfile.BadZipFile, RuntimeError, OSError, zlib.error) as exc:
                raise ProjectArchiveError(f"Could not read project file {path!r}.") from exc
            if len(content) != metadata.get("size") or hashlib.sha256(content).hexdigest() != metadata.get("sha256"):
                raise ProjectArchiveError(f"Project file {path!r} failed its integrity check.")
            verified[path] = content

        project = _validate_project(
            _parse_json(verified["project.json"], label="Project state"), label="Project"
        )
        assets = {
            path.removeprefix("assets/"): content
            for path, content in verified.items() if path.startswith("assets/")
        }
        revision_entries = manifest.get("revisions", [])
        if not isinstance(revision_entries, list) or len(revision_entries) > MAX_REVISIONS:
            raise ProjectArchiveError("Project revision manifest is invalid.")
        revisions = []
        referenced_revision_paths: set[str] = set()
        for index, item in enumerate(revision_entries, start=1):
            if not isinstance(item, dict):
                raise ProjectArchiveError("Project revision metadata is invalid.")
            project_path = item.get("project_path")
            prefix = item.get("asset_prefix")
            expected_project_path = f"revisions/{index:02d}/project.json"
            expected_prefix = f"revisions/{index:02d}/assets/"
            if (
                project_path != expected_project_path or prefix != expected_prefix
                or project_path not in verified
            ):
                raise ProjectArchiveError("Project revision references an unsafe or out-of-order path.")
            referenced_revision_paths.add(project_path)
            referenced_revision_paths.update(
                path for path in verified if path.startswith(prefix)
            )
            revision_assets = {
                path.removeprefix(prefix): content
                for path, content in verified.items() if path.startswith(prefix)
            }
            revisions.append({
                "id": str(item.get("id", "")),
                "label": str(item.get("label", "")),
                "created_at": str(item.get("created_at", "")),
                "project": _validate_project(
                    _parse_json(verified[project_path], label="Revision state"),
                    label="Revision",
                ),
                "assets": revision_assets,
            })
        actual_revision_paths = {path for path in verified if path.startswith("revisions/")}
        if actual_revision_paths != referenced_revision_paths:
            raise ProjectArchiveError("Project archive contains unreferenced revision files.")
        return {"project": project, "assets": assets, "revisions": revisions}


def new_revision(project: dict[str, Any], assets: dict[str, bytes], *, label: str) -> dict[str, Any]:
    """Build a timestamped revision snapshot."""
    now = datetime.now(UTC)
    return {
        "id": now.strftime("%Y%m%dT%H%M%S%fZ"),
        "label": str(label)[:200],
        "created_at": now.isoformat(),
        "project": project,
        "assets": assets,
    }
