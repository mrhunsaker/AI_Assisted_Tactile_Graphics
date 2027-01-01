"""Regression tests for deterministic SlimSAM mask editing."""
import numpy as np
import pytest
from PIL import Image

from app.mask_editor import merge_masks, paint_mask, render_mask_preview, split_mask


def test_paint_and_erase_brush_interpolates_a_stroke():
    mask = np.zeros((30, 40), dtype=bool)
    painted = paint_mask(mask, [(5, 10), (25, 10)], 2, value=True)
    assert painted[10, 5]
    assert painted[10, 15]
    assert painted[10, 25]
    erased = paint_mask(painted, [(15, 10)], 2, value=False)
    assert not erased[10, 15]
    assert erased[10, 5]
    assert not mask.any()


@pytest.mark.parametrize("points,radius", [
    ([], 2),
    ([(40, 2)], 2),
    ([(2, 2)], 0),
    ([(float("nan"), 2)], 2),
])
def test_brush_rejects_invalid_input(points, radius):
    with pytest.raises(ValueError):
        paint_mask(np.zeros((10, 10), dtype=bool), points, radius, value=True)


def test_split_returns_connected_components_largest_first():
    mask = np.zeros((40, 50), dtype=bool)
    mask[2:12, 2:12] = True
    mask[20:25, 30:35] = True
    parts = split_mask(mask)
    assert len(parts) == 2
    assert int(parts[0].sum()) == 100
    assert int(parts[1].sum()) == 25
    assert np.array_equal(np.logical_or.reduce(parts), mask)


def test_split_rejects_single_component():
    mask = np.zeros((10, 10), dtype=bool)
    mask[2:5, 2:5] = True
    with pytest.raises(ValueError, match="two disconnected"):
        split_mask(mask)


def test_merge_unions_selected_masks_and_preserves_unselected():
    a = np.zeros((20, 20), dtype=bool)
    b = np.zeros((20, 20), dtype=bool)
    c = np.zeros((20, 20), dtype=bool)
    a[1:5, 1:5] = True
    b[10:15, 10:15] = True
    c[0, 19] = True
    merged = merge_masks([a, b, c], [0, 1])
    assert len(merged) == 2
    assert merged[0][1, 1] and merged[0][12, 12]
    assert merged[1][0, 19]


def test_merge_rejects_invalid_selection_and_shape_mismatch():
    a = np.zeros((10, 10), dtype=bool)
    with pytest.raises(ValueError):
        merge_masks([a, a], [0])
    with pytest.raises(ValueError):
        merge_masks([a, np.zeros((9, 10), dtype=bool)], [0, 1])


def test_preview_overlays_masks_without_mutating_source():
    source = Image.new("RGB", (20, 10), "white")
    mask = np.zeros((10, 20), dtype=bool)
    mask[2:8, 3:12] = True
    preview = render_mask_preview(source, [mask])
    assert preview.size == source.size
    assert preview.getpixel((5, 5)) != (255, 255, 255)
    assert preview.getpixel((18, 5)) == (255, 255, 255)
    assert source.getpixel((5, 5)) == (255, 255, 255)
