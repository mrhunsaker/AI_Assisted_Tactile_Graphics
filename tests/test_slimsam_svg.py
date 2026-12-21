"""Focused tests for the optional SlimSAM SVG renderer."""
import pytest

from app.slimsam import _braille_cells, _mask_path, _svg_from_masks


def test_uncontracted_braille_cells_handle_capitals_and_digits():
    assert _braille_cells("A1") == [(6,), (1,), (3, 4, 5, 6), (1,)]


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
    assert 'id="print-labels"' in svg
    assert 'id="braille-labels"' in svg
    assert 'id="braille-label-1"' in svg
    assert 'id="part-1"' in svg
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
