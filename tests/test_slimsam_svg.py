"""Focused tests for the optional SlimSAM SVG renderer."""
import re

import pytest

from app.slimsam import (
    _braille_cells,
    _manual_prompt_regions,
    _mask_path,
    _mask_prompt_hits,
    _svg_from_masks,
)


def test_ueb_unicode_cells_preserve_capital_and_numeric_indicators():
    assert _braille_cells("⠠⠁⠼⠁") == [(6,), (1,), (3, 4, 5, 6), (1,)]


def test_empty_mask_produces_no_svg_path():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    assert _mask_path(np.zeros((24, 24), dtype=np.uint8), cv2, 1.0, 1.0) == ""


def test_mask_to_path_preserves_outer_boundary_and_hole():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    mask = np.zeros((40, 40), dtype=np.uint8)
    mask[3:37, 3:37] = 1
    mask[12:28, 12:28] = 0
    path = _mask_path(mask, cv2, 2.0, 2.0)
    assert path.count("M") >= 2
    assert path.endswith("Z")


def test_svg_has_physical_page_and_separate_editable_layers():
    pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from PIL import Image

    image = Image.new("RGB", (100, 50), "white")
    mask = np.zeros((50, 100), dtype=np.uint8)
    mask[10:40, 20:80] = 1
    labels = [{
        "text": "Cell wall",
        "ueb_unicode": "⠉⠑⠇⠇⠀⠺⠁⠇⠇",
        "x": 4,
        "y": 4,
        "width": 30,
        "height": 8,
        "leader": {"x1": 34, "y1": 8, "x2": 50, "y2": 20},
    }]
    svg = _svg_from_masks(image, labels, [mask])
    assert 'width="215.9mm"' in svg
    assert 'height="279.4mm"' in svg
    assert 'id="diagram-parts"' in svg
    assert 'id="leader-lines"' in svg
    assert 'id="braille-labels"' in svg
    assert 'id="braille-label-1"' in svg
    assert 'id="part-1"' in svg
    assert 'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"' in svg
    assert 'inkscape:label="07_UEB_Braille_Labels"' in svg
    assert '<circle id="braille-label-1-cell-' in svg
    assert 'r="0.720"' in svg
    assert "<text" not in svg
    assert "Cell wall</text>" not in svg
    from app.validator import validate_tactile_svg
    report = validate_tactile_svg(svg)
    assert not [issue for issue in report.issues if issue.severity == "error"]
    wide_svg = _svg_from_masks(
        image,
        labels,
        [mask],
        {
            "page_width_mm": 292.1,
            "page_height_mm": 279.4,
            "page_margin_mm": 10.0,
            "device_label": "Index Basic-D V5",
            "device_description": "500 DPI coordinate positioning.",
            "index_braille_size_mm": 2.5,
        },
    )
    assert 'width="292.1mm"' in wide_svg
    assert 'height="279.4mm"' in wide_svg
    assert "Index Basic-D V5" in wide_svg
    from app.svg_safety import validate_svg_safety
    validate_svg_safety(svg)



def test_generate_slimsam_svg_runs_full_conversion_pipeline_with_mocked_checkpoint(
    tmp_path, monkeypatch
):
    """Exercise image loading, prompt routing, mask selection, and SVG assembly.

    The checkpoint is intentionally mocked so CI stays deterministic and does
    not download model weights. This validates integration between the app's
    preprocessing boundary and the renderer, not model accuracy.
    """
    from contextlib import nullcontext
    from types import SimpleNamespace

    pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from PIL import Image, ImageDraw

    from app import slimsam

    image_path = tmp_path / "diagram.png"
    source = Image.new("RGB", (120, 80), "white")
    drawing = ImageDraw.Draw(source)
    drawing.rectangle((18, 12, 59, 54), fill="black")
    drawing.rectangle((30, 25, 44, 39), fill="white")
    drawing.rectangle((90, 60, 104, 69), fill="black")
    source.save(image_path)

    class FakeTensor:
        def to(self, _device):
            return self

    class FakeProcessor:
        def __call__(self, **_kwargs):
            assert slimsam._INFERENCE_LOCK.locked()
            return {"pixel_values": FakeTensor()}

    class FakeModel:
        def get_image_embeddings(self, _pixels):
            assert slimsam._INFERENCE_LOCK.locked()
            return object()

    fake_torch = SimpleNamespace(inference_mode=nullcontext)
    monkeypatch.setattr(
        slimsam, "_load_model",
        lambda: (fake_torch, FakeProcessor(), FakeModel(), "cpu"),
    )

    def fake_anchors(labels, _image, _cv2):
        for label in labels:
            label["prompt_points"] = [(30.0, 30.0)]
        return labels

    mask = np.zeros((80, 120), dtype=np.uint8)
    mask[12:55, 18:60] = 1
    mask[25:40, 30:45] = 0  # preserve an interior hole
    mask[60:70, 90:105] = 1  # disconnected component
    monkeypatch.setattr(slimsam, "_leader_anchors", fake_anchors)
    def fake_select_mask(*_args):
        assert slimsam._INFERENCE_LOCK.locked()
        return mask.astype(bool), 0.93

    monkeypatch.setattr(slimsam, "_select_mask", fake_select_mask)

    svg = slimsam.generate_slimsam_svg(
        image_path,
        {"ocr": {"labels": []}},
        reviewed_labels=[{
            "text": "Cell wall",
            "ueb_unicode": "⠉⠑⠇⠇⠀⠺⠁⠇⠇",
            "x": 5, "y": 5, "width": 25, "height": 8,
        }],
    )

    assert 'id="diagram-parts"' in svg
    assert 'id="part-1"' in svg
    assert 'id="leader-lines"' in svg
    assert 'id="braille-label-1"' in svg
    assert '<circle id="braille-label-1-cell-' in svg
    assert "<text" not in svg
    from app.validator import validate_tactile_svg
    report = validate_tactile_svg(svg)
    assert not [issue for issue in report.issues if issue.severity == "error"]
    assert svg.count("M") >= 2
    from app.svg_safety import validate_svg_safety
    validate_svg_safety(svg)



def test_braille_svg_uses_configured_physical_dot_geometry():
    from app.slimsam import _braille_svg

    svg = _braille_svg("⠁", 10.0, 20.0, 3, dot_pitch_mm=2.34, dot_radius_mm=0.72)
    assert 'cx="10.720" cy="20.720" r="0.720"' in svg
    assert 'id="braille-label-3-cell-0-dot-1"' in svg
    assert svg.count("<circle ") == 1


def test_braille_svg_advances_cells_and_preserves_blank_spaces():
    from app.slimsam import _braille_svg

    svg = _braille_svg("⠁ ⠃", 0.0, 0.0, 1, cell_pitch_mm=6.2)
    assert 'cx="0.720"' in svg
    assert 'cx="13.120"' in svg
    assert 'cell-2-dot-1' in svg
    assert svg.count("<circle ") == 3


def test_braille_svg_rejects_inconsistent_physical_geometry():
    from app.slimsam import _braille_svg

    with pytest.raises(ValueError, match="physically consistent"):
        _braille_svg("a", 0, 0, 1, dot_pitch_mm=2.5, dot_radius_mm=1.5, cell_pitch_mm=5.0)



def test_structural_line_extraction_is_independent_and_excludes_ocr_and_leaders():
    cv2 = pytest.importorskip("cv2")
    pytest.importorskip("numpy")
    from PIL import Image, ImageDraw

    from app.slimsam import _structural_line_mask

    image = Image.new("RGB", (120, 100), "white")
    draw = ImageDraw.Draw(image)
    draw.line((8, 50, 112, 50), fill="black", width=2)
    draw.line((60, 8, 60, 92), fill="black", width=2)
    draw.line((12, 20, 105, 20), fill="black", width=2)
    labels = [{
        "text": "Axis",
        "x": 50, "y": 40, "width": 20, "height": 12,
        "leader": {"x1": 12, "y1": 20, "x2": 105, "y2": 20},
    }]

    structural = _structural_line_mask(image, labels, cv2)
    assert structural.shape == (100, 120)
    assert structural[50, 20]
    assert structural[50, 100]
    assert not structural[20, 60]
    assert not structural[50, 60]


def test_part_mask_excludes_ocr_box_and_leader_stroke():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from app.slimsam import _exclude_label_and_leader_pixels

    mask = np.ones((80, 120), dtype=bool)
    label = {
        "x": 40, "y": 30, "width": 20, "height": 12,
        "leader": {"x1": 10, "y1": 10, "x2": 100, "y2": 10},
    }
    clean = _exclude_label_and_leader_pixels(mask, label, cv2)

    assert not clean[35, 45]
    assert not clean[10, 50]
    assert clean[60, 60]


def test_svg_exports_independent_structural_line_layer():
    pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (100, 80), "white")
    ImageDraw.Draw(image).line((8, 40, 92, 40), fill="black", width=2)
    mask = np.zeros((80, 100), dtype=np.uint8)
    mask[20:60, 20:80] = 1
    svg = _svg_from_masks(image, [], [mask])

    assert 'id="structural-lines"' in svg
    assert 'id="structural-linework"' in svg
    assert 'inkscape:label="03_Primary_Lines_And_Axes"' in svg


def test_unsupported_braille_characters_are_reported_instead_of_silently_dropped():
    with pytest.raises(ValueError, match="Expected Unicode Braille"):
        _braille_cells("Cell ☃")


def test_long_braille_labels_wrap_within_physical_page():
    pytest.importorskip("cv2")
    pytest.importorskip("numpy")
    from PIL import Image

    image = Image.new("RGB", (100, 50), "white")
    labels = [{"text": "source", "ueb_unicode": "⠁" * 6 + "⠀" + "⠁" * 6, "x": 4, "y": 4, "width": 30, "height": 8}]
    svg = _svg_from_masks(
        image, labels, [None],
        {"page_width_mm": 70, "page_height_mm": 100, "page_margin_mm": 5},
    )

    assert 'id="braille-label-1-line-2"' in svg
    assert svg.count('data-braille-text=') > 1


def test_braille_layout_fails_instead_of_exporting_off_page():
    pytest.importorskip("cv2")
    pytest.importorskip("numpy")
    from PIL import Image

    image = Image.new("RGB", (100, 50), "white")
    labels = [{"text": "source", "ueb_unicode": "⠁" * 1000, "x": 4, "y": 4, "width": 30, "height": 8}]
    with pytest.raises(ValueError, match="cannot fit within the page"):
        _svg_from_masks(
            image, labels, [None],
            {"page_width_mm": 70, "page_height_mm": 100, "page_margin_mm": 5},
        )


def test_mask_prompt_hits_counts_only_points_inside_or_near_mask():
    np = pytest.importorskip("numpy")
    mask = np.zeros((30, 30), dtype=bool)
    mask[8:13, 8:13] = True

    assert _mask_prompt_hits(mask, [(10, 10), (11, 11), (25, 25)]) == 2

def test_braille_placement_avoids_component_mask_bounds():
    pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    from PIL import Image

    image = Image.new("RGB", (100, 50), "white")
    mask = np.zeros((50, 100), dtype=np.uint8)
    mask[25:45, 10:90] = 1
    labels = [{"text": "a", "ueb_unicode": "⠁", "x": 4, "y": 4, "width": 30, "height": 8}]
    svg = _svg_from_masks(
        image, labels, [mask],
        {"page_width_mm": 70, "page_height_mm": 100, "page_margin_mm": 5},
    )

    match = re.search(r'<circle[^>]+cy="([0-9.]+)"', svg)
    assert match is not None
    assert 65 < float(match.group(1)) < 95

def test_non_braille_unicode_is_rejected_in_vector_renderer():
    with pytest.raises(ValueError, match="Expected Unicode Braille"):
        _braille_cells("x²")


def test_slimsAM_model_loader_selects_cpu_and_caches_checkpoint(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace

    from app import slimsam

    calls = {"processor": 0, "model": 0, "eval": 0}

    class FakeModel:
        def to(self, device):
            assert device == "cpu"
            return self

        def eval(self):
            calls["eval"] += 1

    class FakeProcessor:
        pass

    class FakeSamModel:
        @staticmethod
        def from_pretrained(model_id, *, revision):
            assert model_id == slimsam.MODEL_ID
            assert revision == slimsam.MODEL_REVISION
            calls["model"] += 1
            return FakeModel()

    class FakeSamProcessor:
        @staticmethod
        def from_pretrained(model_id, *, revision):
            assert model_id == slimsam.MODEL_ID
            assert revision == slimsam.MODEL_REVISION
            calls["processor"] += 1
            return FakeProcessor()

    torch = ModuleType("torch")
    torch.cuda = SimpleNamespace(is_available=lambda: False)
    torch.backends = SimpleNamespace(mps=SimpleNamespace(is_available=lambda: False))
    torch.device = lambda name: name
    transformers = ModuleType("transformers")
    transformers.SamModel = FakeSamModel
    transformers.SamProcessor = FakeSamProcessor
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setattr(slimsam, "_MODEL", None)

    first = slimsam._load_model()
    second = slimsam._load_model()

    assert first is second
    assert first[3] == "cpu"
    assert calls == {"processor": 1, "model": 1, "eval": 1}


def test_manual_prompts_group_points_and_box_by_region():
    from app.slimsam import _manual_prompt_regions

    regions = _manual_prompt_regions([
        {"kind": "positive", "region": "Lake", "x": 10, "y": 12},
        {"kind": "negative", "region": "Lake", "x": 40, "y": 42},
        {"kind": "box", "region": "Building", "x1": 2, "y1": 3, "x2": 30, "y2": 40},
    ], 100, 80)

    assert len(regions) == 2
    assert regions[0]["prompt_points"] == [(10.0, 12.0), (40.0, 42.0)]
    assert regions[0]["prompt_labels"] == [1, 0]
    assert regions[1]["prompt_box"] == [2.0, 3.0, 30.0, 40.0]
    assert regions[1]["width"] == 28.0


def test_manual_prompt_rejects_out_of_bounds_points():
    with pytest.raises(ValueError, match="outside"):
        _manual_prompt_regions([{"kind": "positive", "region": "Lake", "x": 100, "y": 2}], 100, 80)


def test_manual_prompt_rejects_negative_only_region():
    with pytest.raises(ValueError, match="negative points"):
        _manual_prompt_regions([{"kind": "negative", "region": "Lake", "x": 10, "y": 12}], 100, 80)


def test_manual_prompt_rejects_invalid_box():
    with pytest.raises(ValueError, match="ordered"):
        _manual_prompt_regions([{"kind": "box", "region": "Lake", "x1": 30, "y1": 30, "x2": 10, "y2": 40}], 100, 80)


def test_slimsAM_does_not_invent_braille_for_untranslated_labels():
    pytest.importorskip("cv2")
    pytest.importorskip("numpy")
    from PIL import Image

    image = Image.new("RGB", (100, 50), "white")
    labels = [{"text": "untranslated source", "x": 4, "y": 4, "width": 30, "height": 8}]
    svg = _svg_from_masks(image, labels, [None])
    assert 'id="braille-labels"' in svg
    assert 'id="braille-label-1"' not in svg
    assert '<circle id="braille-label-' not in svg


def test_eight_dot_unicode_braille_is_rejected_for_six_dot_literary_output():
    with pytest.raises(ValueError, match="Only six-dot"):
        _braille_cells("⣿")


def test_braille_word_wrapping_does_not_split_or_lead_with_blank_cells():
    from app.slimsam import _wrap_braille_text

    assert _wrap_braille_text("⠁⠀⠃", max_cells=1) == ["⠁", "⠃"]
