"""Deterministic source-pixel mask editing primitives for SlimSAM results."""
from __future__ import annotations

from typing import Any

from PIL import Image


def copy_masks(masks: list[Any]) -> list[Any]:
    """Return an independent snapshot, preserving absent masks."""
    import numpy as np

    return [None if mask is None else np.asarray(mask, dtype=bool).copy() for mask in masks]


def paint_mask(mask: Any, points: list[tuple[float, float]], radius: int, *, value: bool) -> Any:
    """Paint or erase circular brush strokes in source-image pixel coordinates."""
    import itertools

    import numpy as np

    result = np.asarray(mask, dtype=bool).copy()
    if result.ndim != 2:
        raise ValueError("A mask must be a two-dimensional raster.")
    if not isinstance(radius, int) or isinstance(radius, bool) or not 1 <= radius <= 256:
        raise ValueError("Brush radius must be an integer from 1 to 256 pixels.")
    height, width = result.shape
    if not points:
        raise ValueError("Add at least one brush point.")
    for point in points:
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            raise ValueError("Each brush point must contain X and Y coordinates.")
        x, y = float(point[0]), float(point[1])
        if not np.isfinite(x) or not np.isfinite(y) or not (0 <= x < width and 0 <= y < height):
            raise ValueError(f"Brush point must be inside the {width} × {height} source image.")
    # Interpolate between supplied points so a stroke does not become a dotted line.
    dense: list[tuple[float, float]] = []
    for start, end in itertools.pairwise(points):
        x0, y0 = float(start[0]), float(start[1])
        x1, y1 = float(end[0]), float(end[1])
        steps = max(1, int(np.ceil(np.hypot(x1 - x0, y1 - y0) / max(1, radius / 2))))
        dense.extend((x0 + (x1 - x0) * step / steps, y0 + (y1 - y0) * step / steps) for step in range(steps))
    dense.append((float(points[-1][0]), float(points[-1][1])))
    yy, xx = np.ogrid[:height, :width]
    for x, y in dense:
        disk = (xx - x) ** 2 + (yy - y) ** 2 <= radius ** 2
        result[disk] = bool(value)
    return result


def split_mask(mask: Any) -> list[Any]:
    """Split a mask into its 8-connected components, largest first."""
    import cv2
    import numpy as np

    binary = np.asarray(mask, dtype=np.uint8)
    if binary.ndim != 2:
        raise ValueError("A mask must be a two-dimensional raster.")
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    components = [
        labels == index for index in range(1, count)
        if int(stats[index, cv2.CC_STAT_AREA]) > 0
    ]
    components.sort(key=lambda item: int(item.sum()), reverse=True)
    if len(components) < 2:
        raise ValueError("Split requires at least two disconnected mask components.")
    return components


def merge_masks(masks: list[Any], indices: list[int]) -> list[Any]:
    """Union two or more existing masks into the first selected slot."""
    import numpy as np
    if len(indices) < 2 or len(set(indices)) != len(indices):
        raise ValueError("Select at least two distinct masks to merge.")
    if any(not isinstance(i, int) or isinstance(i, bool) or i < 0 or i >= len(masks) for i in indices):
        raise ValueError("A selected mask index is out of range.")
    selected = [masks[i] for i in indices]
    if any(mask is None for mask in selected):
        raise ValueError("Empty mask slots cannot be merged.")
    shapes = {np.asarray(mask).shape for mask in selected}
    if len(shapes) != 1 or len(next(iter(shapes))) != 2:
        raise ValueError("Masks must have identical two-dimensional source dimensions.")
    merged = np.logical_or.reduce([np.asarray(mask, dtype=bool) for mask in selected])
    first = min(indices)
    removed = set(indices) - {first}
    return [
        merged if index == first else mask
        for index, mask in enumerate(masks) if index not in removed
    ]


def render_mask_preview(image: Image.Image, masks: list[Any]) -> Image.Image:
    """Render a non-destructive overlay preview; source image remains unchanged."""
    base = image.convert("RGBA")
    import numpy as np

    pixels = np.zeros((base.height, base.width, 4), dtype=np.uint8)
    for index, mask in enumerate(masks):
        if mask is None:
            continue
        binary = np.asarray(mask, dtype=bool)
        if binary.shape != (base.height, base.width):
            raise ValueError("Mask dimensions do not match the source image.")
        # Alternate distinguishable, high-contrast preview tints by region.
        tint = ((30, 102, 245), (23, 146, 153), (136, 57, 239), (64, 160, 42))[index % 4]
        pixels[binary, :3] = tint
        pixels[binary, 3] = 105
    overlay = Image.fromarray(pixels, mode="RGBA")
    return Image.alpha_composite(base, overlay).convert("RGB")
