from pathlib import Path

import pytest
from PIL import Image

from app.preprocess import _paddle_labels, analyze_figure


def test_raster_preprocessing_is_local_and_preserves_original(tmp_path: Path, monkeypatch):
    source = tmp_path / "source.png"
    Image.new("RGB", (80, 40), "white").save(source)
    before = source.read_bytes()
    monkeypatch.setattr(
        "app.preprocess.run_paddle_ocr",
        lambda _: {"status": "no_text_detected", "labels": []},
    )

    result = analyze_figure(source, tmp_path / "work")

    assert result["status"] == "complete"
    assert result["normalized_path"].is_file()
    assert result["preview_path"].is_file()
    assert result["report_path"].is_file()
    assert result["report"]["analysis_dimensions"] == {"width": 80, "height": 40}
    assert result["report"]["ocr"]["status"] == "no_text_detected"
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

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr("app.preprocess.Image.open", lambda _: FakeImage())
    with pytest.raises(ValueError, match="safety limit"):
        analyze_figure(tmp_path / "large.png", tmp_path / "work")


def test_paddleocr_quadrilaterals_become_sorted_line_labels():
    boxes = [
        [[20, 30], [70, 30], [70, 44], [20, 44]],
        [[4, 5], [30, 5], [30, 17], [4, 17]],
    ]
    labels = _paddle_labels(boxes, ["Second label", "First label"], [0.91, 0.88])

    assert [item["text"] for item in labels] == ["First label", "Second label"]
    assert labels[0]["confidence"] == 88.0
    assert labels[0]["x"] == 4
    assert labels[0]["width"] == 26
    assert len(labels[0]["quad"]) == 4


def test_paddleocr_empty_result_is_valid():
    assert _paddle_labels(None, None, None) == []


def test_default_paddle_engine_matches_tactidiagram_model_pairing(monkeypatch):
    import sys
    from types import SimpleNamespace

    from app import preprocess

    captured = {}

    def fake_rapid_ocr(params):
        captured.update(params)
        return object()

    monkeypatch.setitem(sys.modules, "rapidocr", SimpleNamespace(RapidOCR=fake_rapid_ocr))
    monkeypatch.setattr(preprocess, "_PADDLE_ENGINE", None)
    try:
        preprocess._get_paddle_engine()
    finally:
        monkeypatch.setattr(preprocess, "_PADDLE_ENGINE", None)

    assert captured["Det.ocr_version"] == "PP-OCRv6"
    assert captured["Det.model_type"] == "small"
    assert captured["Rec.ocr_version"] == "PP-OCRv5"
    assert captured["Rec.lang_type"] == "en"
    assert captured["Rec.model_type"] == "mobile"
    assert captured["Global.use_cls"] is False


def test_opencv_runtime_failure_does_not_skip_ocr(tmp_path: Path, monkeypatch):
    import sys
    from types import SimpleNamespace

    source = tmp_path / "opencv-failure.png"
    Image.new("RGB", (80, 40), "white").save(source)
    ocr_called = []
    monkeypatch.setitem(sys.modules, "cv2", SimpleNamespace(Canny=lambda *_: (_ for _ in ()).throw(RuntimeError("cv failure"))))
    monkeypatch.setattr(
        "app.preprocess.run_paddle_ocr",
        lambda _: (ocr_called.append(True) or {"status": "no_text_detected", "labels": []}),
    )

    result = analyze_figure(source, tmp_path / "work-opencv-failure")

    assert ocr_called == [True]
    assert result["report"]["computer_vision"]["status"] == "unavailable"
    assert "cv failure" in result["report"]["computer_vision"]["message"]
    assert result["preview_path"].is_file()

def test_malformed_ocr_detection_does_not_discard_valid_labels():
    boxes = [
        [[1, 2], [float("nan"), 2], [5, 8], [1, 8]],
        [[10, 10], [30, 10], [30, 20], [10, 20]],
        [[1, 1], [2, 2]],
    ]
    labels = _paddle_labels(boxes, ["bad coordinate", "valid label", "bad shape"], [0.9, 0.95, 0.8])
    assert [item["text"] for item in labels] == ["valid label"]
    assert labels[0]["confidence"] == 95.0


def test_invalid_ocr_confidence_is_skipped_without_affecting_other_detections():
    boxes = [
        [[1, 1], [8, 1], [8, 8], [1, 8]],
        [[10, 10], [30, 10], [30, 20], [10, 20]],
    ]
    labels = _paddle_labels(boxes, ["invalid score", "valid score"], [float("inf"), 0.75])
    assert [item["text"] for item in labels] == ["valid score"]


def test_shared_paddleocr_inference_is_serialized_across_threads(tmp_path, monkeypatch):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace

    from app import preprocess

    state = {"active": 0, "maximum": 0}
    guard = threading.Lock()

    class FakeEngine:
        def __call__(self, _path):
            with guard:
                state["active"] += 1
                state["maximum"] = max(state["maximum"], state["active"])
            time.sleep(0.02)
            with guard:
                state["active"] -= 1
            return SimpleNamespace(boxes=None, txts=None, scores=None)

    monkeypatch.setattr(preprocess, "_get_paddle_engine", lambda: FakeEngine())
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: preprocess.run_paddle_ocr(tmp_path / "unused.png"), range(8)))

    assert state["maximum"] == 1
