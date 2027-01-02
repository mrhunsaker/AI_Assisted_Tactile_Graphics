from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app" / "main.py"


def test_workspace_has_skip_link_and_main_landmark():
    source = APP.read_text(encoding="utf-8")
    assert "Skip to main content" in source
    assert 'ui.element("section")' in source
    assert 'id="main-content" tabindex="-1"' in source


def test_workflow_feedback_uses_distinct_live_regions():
    source = APP.read_text(encoding="utf-8")
    assert 'role="status" aria-live="polite" aria-atomic="true"' in source
    assert 'role="alert" aria-live="assertive" aria-atomic="true"' in source
    assert "def announce(message: str)" in source
    assert "def report_error(message: str)" in source


def test_progress_log_does_not_announce_every_streamed_update():
    source = APP.read_text(encoding="utf-8")
    assert 'role="log" aria-live="off"' in source


def test_preview_regions_explain_visual_only_content():
    source = APP.read_text(encoding="utf-8")
    assert "Visual preview only. The image content itself is not described to screen readers." in source
    assert "The SVG preview is visual-only. Use the accessible HTML companion document for the long description and reading order." in source


def test_focus_and_reduced_motion_styles_are_present():
    source = APP.read_text(encoding="utf-8")
    assert ":focus-visible" in source
    assert "prefers-reduced-motion:reduce" in source


def test_responsive_workspace_can_wrap():
    source = APP.read_text(encoding="utf-8")
    assert '"w-full items-start gap-4"' in source
    assert "no-wrap" not in source


def test_uploader_has_programmatic_name_and_validation_report_region():
    source = APP.read_text(encoding="utf-8")
    assert 'role="group" aria-label="Upload original image file"' in source
    assert 'ui.button("Choose image file", color="primary")' in source
    assert ".q-uploader__header{display:none!important}" in source
    assert 'Choose original image file' not in source
    assert "text_color=" not in source
    assert 'role="region" aria-label="SVG structural validation report"' in source


def test_accessible_companion_document_controls_are_named_and_status_is_live():
    source = APP.read_text(encoding="utf-8")
    for field in (
        "Companion document title",
        "Overview",
        "Long description",
        "Reading order (one step per line)",
        "Key and legend entries",
        "Tactile conventions",
    ):
        assert field in source
    assert 'role="status" aria-live="polite" aria-atomic="true"' in source
    assert "Download accessible companion document (HTML)" in source


def test_project_controls_have_accessible_names_and_revision_status():
    source = APP.read_text(encoding="utf-8")
    assert "Persistent project and revision history" in source
    assert "Save project archive" in source
    assert 'role="group" aria-label="Load tactile project archive"' in source
    assert "Restore selected revision" in source
    assert 'role="status" aria-live="polite" aria-atomic="true"' in source
