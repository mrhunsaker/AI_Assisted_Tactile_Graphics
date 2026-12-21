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
    assert "Visual preview only. The SVG artwork is not described to screen readers." in source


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
    assert 'aria-label="Upload original image file"' in source
    assert 'const rootId = "c{uploader.id}";' in source
    assert 'input.setAttribute("aria-label", "Choose original image file")' in source
    assert 'ui.button("Choose image file", color="primary")' in source
    assert 'input.closest(".q-btn")' in source
    assert 'trigger.remove()' in source
    assert "return Boolean(input && triggers.length)" not in source
    assert "text_color=" not in source
    assert 'role="region" aria-label="SVG structural validation report"' in source
