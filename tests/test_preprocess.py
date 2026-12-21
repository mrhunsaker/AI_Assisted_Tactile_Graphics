from pathlib import Path

import pytest
from PIL import Image

from app.preprocess import analyze_figure


def test_raster_preprocessing_is_local_and_preserves_original(tmp_path: Path):
    source = tmp_path / "source.png"
    Image.new("RGB", (80, 40), "white").save(source)
    before = source.read_bytes()

    result = analyze_figure(source, tmp_path / "work")

    assert result["status"] == "complete"
    assert result["normalized_path"].is_file()
    assert result["preview_path"].is_file()
    assert result["report_path"].is_file()
    assert result["report"]["analysis_dimensions"] == {"width": 80, "height": 40}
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
