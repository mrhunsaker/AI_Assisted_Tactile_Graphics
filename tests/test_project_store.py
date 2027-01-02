from __future__ import annotations

import io
import json
import zipfile

import pytest

from app.project_store import (
    MAX_REVISIONS,
    ProjectArchiveError,
    build_project_archive,
    load_project_archive,
    new_revision,
)


def project(name: str = "diagram.png") -> dict:
    return {
        "state": {"source_name": name, "iteration": 2, "svg": "<svg/>"},
        "provenance": {"provider": "ollama", "model": "test-model"},
    }


def test_round_trip_preserves_project_assets_and_revision_history():
    current = project()
    assets = {"source.png": b"source bytes", "mask_000.png": b"mask bytes"}
    old = project()
    old["state"]["iteration"] = 1
    revision = new_revision(old, {"mask_000.png": b"older mask"}, label="Iteration 1")

    restored = load_project_archive(build_project_archive(current, assets, [revision]))

    assert restored["project"] == current
    assert restored["assets"] == assets
    assert len(restored["revisions"]) == 1
    assert restored["revisions"][0]["project"] == old
    assert restored["revisions"][0]["assets"] == {"mask_000.png": b"older mask"}
    assert restored["revisions"][0]["label"] == "Iteration 1"


def test_archive_rejects_empty_or_non_zip_input():
    with pytest.raises(ProjectArchiveError, match="empty"):
        load_project_archive(b"")
    with pytest.raises(ProjectArchiveError, match="valid ZIP"):
        load_project_archive(b"not a zip")


def test_archive_rejects_unsupported_schema_version():
    archive = build_project_archive(project(), {})
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        entries = {name: source.read(name) for name in source.namelist()}
    manifest = json.loads(entries["manifest.json"])
    manifest["schema_version"] = 999
    entries["manifest.json"] = json.dumps(manifest).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as target:
        for name, data in entries.items():
            target.writestr(name, data)
    with pytest.raises(ProjectArchiveError, match="Unsupported project schema"):
        load_project_archive(output.getvalue())


def test_archive_rejects_tampered_project_content():
    archive = build_project_archive(project(), {"source.png": b"original"})
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        entries = {name: source.read(name) for name in source.namelist()}
    entries["assets/source.png"] = b"tampered"
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as target:
        for name, data in entries.items():
            target.writestr(name, data)
    with pytest.raises(ProjectArchiveError, match="integrity check"):
        load_project_archive(output.getvalue())


@pytest.mark.parametrize("name", ["../escape.png", "/absolute.png", "nested/file.png", "C:drive.png", "bad\\name.png"])
def test_builder_rejects_asset_names_that_are_not_plain_filenames(name):
    with pytest.raises(ProjectArchiveError, match="simple filenames"):
        build_project_archive(project(), {name: b"unsafe"})


def test_builder_rejects_too_many_revisions():
    revisions = [new_revision(project(), {}, label=str(index)) for index in range(MAX_REVISIONS + 1)]
    with pytest.raises(ProjectArchiveError, match="at most"):
        build_project_archive(project(), {}, revisions)


def test_archive_rejects_unlisted_files():
    archive = build_project_archive(project(), {})
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        entries = {name: source.read(name) for name in source.namelist()}
    entries["unexpected.txt"] = b"not listed"
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as target:
        for name, data in entries.items():
            target.writestr(name, data)
    with pytest.raises(ProjectArchiveError, match="do not match the manifest"):
        load_project_archive(output.getvalue())


def test_builder_rejects_non_json_state_and_non_byte_assets():
    invalid = {"state": {"value": float("nan")}, "provenance": {}}
    with pytest.raises(ProjectArchiveError, match="not valid JSON"):
        build_project_archive(invalid, {})
    with pytest.raises(ProjectArchiveError, match="must contain bytes"):
        build_project_archive(project(), {"source.png": "not bytes"})


def test_loader_rejects_path_traversal_and_symlink_members():
    traversal = io.BytesIO()
    with zipfile.ZipFile(traversal, "w") as archive:
        archive.writestr("../escape.txt", b"escape")
        archive.writestr("manifest.json", b"{}")
        archive.writestr("project.json", b"{}")
    with pytest.raises(ProjectArchiveError, match="unsafe file path"):
        load_project_archive(traversal.getvalue())

    symlink = io.BytesIO()
    with zipfile.ZipFile(symlink, "w") as archive:
        link = zipfile.ZipInfo("assets/link")
        link.create_system = 3
        link.external_attr = (0o120777 << 16)
        archive.writestr(link, "target")
        archive.writestr("manifest.json", b"{}")
        archive.writestr("project.json", b"{}")
    with pytest.raises(ProjectArchiveError, match="links or special files"):
        load_project_archive(symlink.getvalue())


def test_loader_rejects_excessive_compression_ratio():
    archive_data = io.BytesIO()
    with zipfile.ZipFile(archive_data, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("assets/repeated.txt", b"A" * 1_000_000)
        archive.writestr("manifest.json", b"{}")
        archive.writestr("project.json", b"{}")
    with pytest.raises(ProjectArchiveError, match="excessive compression ratio"):
        load_project_archive(archive_data.getvalue())


def test_batch_page_metadata_and_assets_survive_project_archive_round_trip():
    current = {
        "state": {
            "source_name": "current.png",
            "batch_pages": [{
                "source_name": "atlas.tiff",
                "page_index": 1,
                "page_name": "atlas-page-002.png",
                "source_asset": "batch_source_000.png",
                "svg_asset": "batch_svg_000.svg",
                "settings": {"paper_size": "letter"},
                "svg_valid": True,
                "iteration": 3,
                "provenance": {"route": "llm"},
            }],
        },
        "provenance": {"application": "test"},
    }
    assets = {
        "batch_source_000.png": b"normalized page",
        "batch_svg_000.svg": b"<svg/>",
    }
    archive = build_project_archive(current, assets)
    restored, restored_assets, _ = load_project_archive(archive)
    page = restored["state"]["batch_pages"][0]
    assert page["page_index"] == 1
    assert page["settings"] == {"paper_size": "letter"}
    assert page["svg_valid"] is True
    assert page["iteration"] == 3
    assert restored_assets["batch_source_000.png"] == b"normalized page"
    assert restored_assets["batch_svg_000.svg"] == b"<svg/>"
