from pathlib import Path

import pytest
from PIL import Image

from app.preprocess import analyze_figure, group_ocr_words


def test_raster_preprocessing_is_local_and_preserves_original(tmp_path: Path):
    source = tmp_path / "source.png"
    Image.new("RGB", (80, 40), "white").save(source)
    before = source.read_bytes()

    result = analyze_figure(source, tmp_path / "work")

    assert result["status"] == "complete"
    assert result["normalized_path"].is_file()
    assert result["preview_path"].is_file()
    assert result["report_path"].is_file()
    assert result["report"]["analysis_dimensions"] == {"width": 80, "height": 40}\n    assert result["report"]["ocr"]["status"] == "deferred_by_policy"
    assert source.read_bytes() == before


def test_svg_skips_raster_preprocessing(tmp_path: Path):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")

    result = analyze_figure(source, tmp_path / "work")

    assert result["status"] == "skipped"
    assert result["preview_path"] is None
    assert result["report"]["analysis"] == "not_applicable"


def test_excessive_pixel_dimensions_are_rejected(tmp_path: Path, monkeypatch):
    class FakeImage:
        width = 100_000
        height = 100_000
        def __enter__(self): return self
        def __exit__(self, *_): return False

    monkeypatch.setattr("app.preprocess.Image.open", lambda _: FakeImage())
    with pytest.raises(ValueError, match="safety limit"):
        analyze_figure(tmp_path / "large.png", tmp_path / "work")


def test_ocr_words_are_grouped_into_readable_lines():
    data = {
        "text": ["Left", "ventricle", "noise"],
        "conf": ["90", "80", "12"],
        "left": [30, 75, 4],
        "top": [40, 41, 4],
        "width": [40, 70, 5],
        "height": [12, 12, 4],
        "block_num": [1, 1, 1],
        "par_num": [1, 1, 1],
        "line_num": [1, 1, 2],
    }

    labels = group_ocr_words(data)

    assert len(labels) == 1
    assert labels[0]["text"] == "Left ventricle"
    assert labels[0]["x"] == 30
    assert labels[0]["width"] == 115


def test_ocr_fallback_is_a_separate_explicit_operation(tmp_path: Path, monkeypatch):
    import sys
    from app.preprocess import run_ocr_fallback

    source = tmp_path / "source.png"
    preview = tmp_path / "preview.png"
    Image.new("RGB", (80, 40), "white").save(source)
    Image.new("RGB", (80, 40), "black").save(preview)

    class FakeOutput:
        DICT = "dict"

    class FakeTesseract:
        Output = FakeOutput

        @staticmethod
        def image_to_data(*args, **kwargs):
            return {
                "text": ["Anatomy"], "conf": ["92"], "left": [5], "top": [6],
                "width": [30], "height": [8], "block_num": [1],
                "par_num": [1], "line_num": [1],
            }

    monkeypatch.setitem(sys.modules, "pytesseract", FakeTesseract)
    result = run_ocr_fallback(source, preview)
    assert result["status"] == "complete"
    assert result["labels"][0]["text"] == "Anatomy"
