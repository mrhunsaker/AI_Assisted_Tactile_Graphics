from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app" / "main.py"


def test_generation_trace_is_a_live_region_and_prompt_is_inspectable():
    source = APP.read_text(encoding="utf-8")
    assert 'role="log" aria-live="polite"' in source
    assert 'aria-label="Generation progress and streamed model response"' in source
    assert "Inspect the exact prompt sent to the provider" in source
    assert 'readonly aria-label="Exact assembled prompt sent to the model"' in source


def test_analysis_findings_have_a_status_region_and_upload_name():
    source = APP.read_text(encoding="utf-8")
    assert 'role="status" aria-live="polite"' in source
    assert 'aria-label="Upload original image file"' in source
    assert 'setAttribute("aria-label", "Choose original image file")' in source



def test_previews_and_validation_are_named_regions():
    source = APP.read_text(encoding="utf-8")
    assert 'aria-label="Original source image preview"' in source
    assert 'aria-label="Local figure analysis findings"' in source
    assert 'aria-label="Generated SVG preview"' in source
    assert 'aria-label="SVG structural validation report"' in source



def test_generation_waits_for_preprocessing_and_prevents_duplicate_requests():
    source = APP.read_text(encoding="utf-8")
    assert 'if state["busy"] or state["preprocessing"]:' in source
    assert 'preprocessing=True' in source
    assert 'state["preprocessing"] = False' in source
    assert 'generate_button.disable()' in source
