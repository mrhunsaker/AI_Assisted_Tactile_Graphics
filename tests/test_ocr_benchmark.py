import json

from app import ocr_benchmark
from app.ocr_benchmark import score_ocr_text


def test_ocr_text_score_normalizes_case_and_punctuation():
    score = score_ocr_text("North Ridge, 12", "north ridge 12")
    assert score["precision"] == 1.0
    assert score["recall"] == 1.0
    assert score["f1"] == 1.0


def test_ocr_text_score_reports_missing_and_extra_tokens():
    score = score_ocr_text("north ridge", "north peak")
    assert score["matched_tokens"] == 1
    assert score["precision"] == 0.5
    assert score["recall"] == 0.5


def test_versioned_manifest_benchmark_reports_edit_rates(tmp_path, monkeypatch):
    image = tmp_path / "fixture.png"
    image.write_bytes(b"synthetic test placeholder")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "dataset": "synthetic", "version": "1.0", "license": "CC0-1.0",
        "samples": [{"image": "fixture.png", "expected_text": ["north", "ridge"]}],
    }), encoding="utf-8")
    monkeypatch.setattr(ocr_benchmark, "run_paddle_ocr", lambda _path: {
        "status": "ok", "labels": [{"text": "north"}, {"text": "ridge"}],
    })
    result = ocr_benchmark.benchmark_manifest(manifest)
    assert result["dataset"] == {"dataset": "synthetic", "version": "1.0", "license": "CC0-1.0"}
    assert result["aggregate"]["mean_cer"] == 0.0
    assert result["aggregate"]["mean_wer"] == 0.0


def test_benchmark_rejects_paths_outside_manifest_directory(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps([{"image": "../outside.png", "expected_text": []}]), encoding="utf-8")
    try:
        ocr_benchmark.benchmark_manifest(manifest)
    except ValueError as exc:
        assert "beneath the manifest directory" in str(exc)
    else:
        raise AssertionError("External benchmark path was accepted.")
