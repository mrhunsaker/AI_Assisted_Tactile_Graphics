from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
STORE = (ROOT / "app" / "project_store.py").read_text(encoding="utf-8")


def test_project_controls_are_named_and_support_save_load_and_revision_restore():
    assert "Save project archive" in APP
    assert 'accept=".tactileproj,.zip" role="group" aria-label="Load tactile project archive"' in APP
    assert "Restore selected revision" in APP
    assert "project_revisions" in APP
    assert "new_revision(" in APP
    assert "to_thread(build_project_archive," in APP
    assert "to_thread(load_project_archive, raw)" in APP


def test_project_snapshot_includes_editable_state_settings_and_provenance():
    for field in (
        '"source_name"', '"reviewed_labels"', '"manual_prompts"',
        '"mask_labels"', '"mask_refs"', '"geometry_initial_asset"',
        '"geometry_history_assets"', '"svg_asset"', '"companion_asset"',
        '"companion_document_asset"', '"companion_metadata"', '"output_config"',
        '"analysis_report"', '"generation_provenance"', '"initial_instructions"', '"refinement_instructions"',
    ):
        assert field in APP
    assert '"provider": settings.provider' in APP
    assert '"model": settings.model' in APP


def test_project_restore_revalidates_source_and_svg_before_download():
    assert "validate_upload(raw, Path(source_name).suffix.lower())" in APP
    assert "validate_svg_safety(svg)" in APP
    assert "validate_tactile_svg(" in APP
    assert "can_download_svg(svg, state[\"svg_valid\"])" in APP
    assert "state[\"svg_valid\"] = report.valid" in APP


def test_project_archive_has_versioned_manifest_hashes_and_bounded_parsing():
    assert "FORMAT_NAME = \"tactile-graphics-project\"" in STORE
    assert "SCHEMA_VERSION = 1" in STORE
    assert "MAX_ARCHIVE_BYTES" in STORE
    assert "MAX_UNCOMPRESSED_BYTES" in STORE
    assert "MAX_MEMBER_BYTES" in STORE
    assert "hashlib.sha256" in STORE
    assert "archive.extractall" not in STORE
    assert "stat.S_IFMT" in STORE
    assert "stat.S_IFREG" in STORE
    assert "excessive compression ratio" in STORE
    assert "Unsupported project schema version" in STORE
