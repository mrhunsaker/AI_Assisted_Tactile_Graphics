"""Physical page and output-device profiles for tactile SVG generation."""
from __future__ import annotations

import math
import re

VIEWPLUS_BRAILLE_STANDARDS = [
    "American Library of Congress",
    "American National Library of the Blind",
    "Marburg Medium",
    "Japanese Micro Braille",
    "Korean Standard",
]

PAPER_SIZES = {
    "letter": {
        "label": 'US Letter / swell paper — 8.5 × 11 in',
        "width_mm": 215.9,
        "height_mm": 279.4,
        "margin_x_mm": 12.7,
        "margin_y_mm": 12.7,
    },
    "11_5x11": {
        "label": '11.5 × 11 in — embosser stock',
        "width_mm": 292.1,
        "height_mm": 279.4,
        "margin_x_mm": 15.875,
        "margin_y_mm": 12.7,
    },
}

DEVICE_PROFILES = {
    "swell": {
        "label": "Swell-form / microcapsule paper",
        "description": (
            "Default relief-paper workflow. Device-specific thermal response and "
            "feature spacing are not assumed; calibrate with the swell-paper machine."
        ),
        "coordinate_resolution_mm": None,
        "minimum_graphic_dot_spacing_mm": None,
        "braille_font_sizes_mm": [],
    },
    "viewplus_delta": {
        "label": "ViewPlus Delta",
        "description": (
            "TigerPlus graphics profile. Published tactile placement resolution is "
            "100 DPI (0.254 mm); published minimum graphic dot spacing is 1/17 in "
            "(about 1.494 mm). Braille spacing standard is selected in Tiger software."
        ),
        "coordinate_resolution_mm": 25.4 / 100,
        "minimum_graphic_dot_spacing_mm": 25.4 / 17,
        "braille_font_sizes_mm": [],
    },
    "index_basic_d_v5": {
        "label": "Index Basic-D V5",
        "description": (
            "Published positioning resolution is 500 DPI (0.0508 mm coordinate "
            "increments); this is not the physical diameter or safe spacing of raised "
            "dots. The device offers 2.2, 2.5, and 3.2 mm braille font sizes and "
            "adjustable line spacing in its driver/interface."
        ),
        "coordinate_resolution_mm": 25.4 / 500,
        "minimum_graphic_dot_spacing_mm": None,
        "braille_font_sizes_mm": [2.2, 2.5, 3.2],
    },
}


def build_output_config(
    paper_size: str = "letter",
    device_profile: str = "swell",
    index_braille_size_mm: float = 2.5,
    viewplus_braille_standard: str = "American Library of Congress",
    margin_x_mm: float | None = None,
    margin_y_mm: float | None = None,
    calibration_scale_x_pct: float = 100.0,
    calibration_scale_y_pct: float = 100.0,
    calibration_offset_x_mm: float = 0.0,
    calibration_offset_y_mm: float = 0.0,
    minimum_feature_spacing_mm: float | None = None,
    braille_dot_pitch_mm: float = 2.5,
    braille_dot_radius_mm: float = 0.72,
    braille_cell_pitch_mm: float = 6.2,
) -> dict:
    """Return a validated, JSON-friendly output configuration for generators."""
    if paper_size not in PAPER_SIZES:
        raise ValueError(f"Unsupported paper size: {paper_size}")
    if device_profile not in DEVICE_PROFILES:
        raise ValueError(f"Unsupported output device profile: {device_profile}")
    if viewplus_braille_standard not in VIEWPLUS_BRAILLE_STANDARDS:
        raise ValueError(f"Unsupported ViewPlus braille spacing standard: {viewplus_braille_standard}")
    paper = PAPER_SIZES[paper_size]
    device = DEVICE_PROFILES[device_profile]
    margin_x = paper["margin_x_mm"] if margin_x_mm is None else float(margin_x_mm)
    margin_y = paper["margin_y_mm"] if margin_y_mm is None else float(margin_y_mm)
    scale_x, scale_y = float(calibration_scale_x_pct), float(calibration_scale_y_pct)
    offset_x, offset_y = float(calibration_offset_x_mm), float(calibration_offset_y_mm)
    spacing = None if minimum_feature_spacing_mm is None else float(minimum_feature_spacing_mm)
    pitch, radius = float(braille_dot_pitch_mm), float(braille_dot_radius_mm)
    cell_pitch = float(braille_cell_pitch_mm)
    values = [margin_x, margin_y, scale_x, scale_y, offset_x, offset_y, pitch, radius, cell_pitch]
    if spacing is not None:
        values.append(spacing)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Calibration values must be finite numbers.")
    if not (0 <= margin_x < paper["width_mm"] / 2 and 0 <= margin_y < paper["height_mm"] / 2):
        raise ValueError("Page margins must be non-negative and less than half the page dimension.")
    if not (50 <= scale_x <= 150 and 50 <= scale_y <= 150):
        raise ValueError("Calibration scale must be between 50% and 150% on each axis.")
    if not (-25 <= offset_x <= 25 and -25 <= offset_y <= 25):
        raise ValueError("Calibration offsets must be between -25 mm and +25 mm.")
    if spacing is not None and not (0.5 <= spacing <= 20):
        raise ValueError("Minimum feature spacing must be between 0.5 and 20 mm.")
    if not (1.5 <= pitch <= 4.0 and 0.3 <= radius <= 1.5 and radius * 2 < pitch):
        raise ValueError("Braille dot pitch/radius is outside the supported physical range.")
    if not (pitch + 2 * radius < cell_pitch <= 12.0):
        raise ValueError("Braille cell pitch must exceed the dot pitch plus dot diameter and be at most 12 mm.")
    braille_sizes = device["braille_font_sizes_mm"]
    index_size = None
    if braille_sizes:
        try:
            index_size = float(index_braille_size_mm)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Index Basic-D V5 braille size must be one of {braille_sizes} mm."
            ) from exc
        if not math.isfinite(index_size) or index_size not in braille_sizes:
            raise ValueError(
                f"Index Basic-D V5 braille size must be one of {braille_sizes} mm."
            )
    return {
        "paper_size": paper_size,
        "paper_label": paper["label"],
        "page_width_mm": paper["width_mm"],
        "page_height_mm": paper["height_mm"],
        "page_margin_mm": max(margin_x, margin_y),
        "page_margin_x_mm": margin_x,
        "page_margin_y_mm": margin_y,
        "calibration_scale_x_pct": scale_x,
        "calibration_scale_y_pct": scale_y,
        "calibration_offset_x_mm": offset_x,
        "calibration_offset_y_mm": offset_y,
        "minimum_feature_spacing_mm": spacing,
        "braille_dot_pitch_mm": pitch,
        "braille_dot_radius_mm": radius,
        "braille_cell_pitch_mm": cell_pitch,
        "device_profile": device_profile,
        "device_label": device["label"],
        "device_description": device["description"],
        "coordinate_resolution_mm": device["coordinate_resolution_mm"],
        "minimum_graphic_dot_spacing_mm": device["minimum_graphic_dot_spacing_mm"],
        "index_braille_size_mm": index_size,
        "viewplus_braille_standard": viewplus_braille_standard if device_profile == "viewplus_delta" else None,
        "production_note": (
            "SVG dimensions describe the physical sheet. Driver settings, feed alignment, "
            "braille translation/spacing, dot height, and minimum clearances must be "
            "verified in the target device software and by a physical test output."
        ),
    }


def apply_output_calibration(svg: str, output_config: dict) -> str:
    """Apply one document-level calibration transform to every SVG child.

    A transform on the root <svg> applies uniformly to layer groups and to
    drawable elements authored directly under the root. Keeping calibration
    at this level avoids silently leaving ungrouped artwork uncalibrated and
    avoids modifying the transforms already present on individual layers.
    """
    sx = float(output_config.get("calibration_scale_x_pct", 100.0)) / 100.0
    sy = float(output_config.get("calibration_scale_y_pct", 100.0)) / 100.0
    dx = float(output_config.get("calibration_offset_x_mm", 0.0))
    dy = float(output_config.get("calibration_offset_y_mm", 0.0))
    if not all(math.isfinite(value) for value in (sx, sy, dx, dy)):
        raise ValueError("Calibration transform values must be finite numbers.")
    if not (0.5 <= sx <= 1.5 and 0.5 <= sy <= 1.5):
        raise ValueError("Calibration scale must be between 50% and 150% on each axis.")
    if not (-25 <= dx <= 25 and -25 <= dy <= 25):
        raise ValueError("Calibration offsets must be between -25 mm and +25 mm.")
    if (sx, sy, dx, dy) == (1.0, 1.0, 0.0, 0.0):
        return svg

    # Ignore comments and processing instructions when locating the actual
    # root start tag; source comments may contain literal "<svg" text.
    searchable = re.sub(
        r"<!--.*?-->|<\?.*?\?>",
        lambda match: " " * len(match.group(0)),
        svg,
        flags=re.DOTALL,
    )
    root_match = re.search(r"<svg\b", searchable, flags=re.IGNORECASE)
    closing = re.search(r"</svg\s*>\s*$", searchable, flags=re.IGNORECASE)
    if root_match is None:
        raise ValueError("Cannot apply calibration: malformed SVG root element.")
    root_start = root_match.start()
    quote = None
    root_end = None
    for index in range(root_match.end(), len(svg)):
        char = svg[index]
        if quote:
            if char == quote:
                quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == ">":
            root_end = index + 1
            break
    if root_end is None:
        raise ValueError("Cannot apply calibration: malformed SVG root element.")
    opening = svg[root_start:root_end]
    self_closing = re.search(r"/\s*>$", opening)
    if self_closing is None and (closing is None or closing.start() <= root_end):
        raise ValueError("Cannot apply calibration: malformed SVG root element.")


    # The transform on the outermost <svg> is conceptually outside its
    # viewBox transform and uses the initial CSS-pixel coordinate system.
    # Convert user-entered physical millimetres to CSS px (96 px per inch).
    # Applying the transform at the root then calibrates every descendant once.
    dx_px = dx * 96.0 / 25.4
    dy_px = dy * 96.0 / 25.4
    transform = f"translate({dx_px:.4f} {dy_px:.4f}) scale({sx:.6f} {sy:.6f})"
    existing = re.search(r'\stransform\s*=\s*"([^"]*)"', opening)
    if existing is None:
        existing = re.search(r"\stransform\s*=\s*'([^']*)'", opening)
    if existing:
        combined = f"{transform} {existing.group(1)}"
        opening = opening[:existing.start(1)] + combined + opening[existing.end(1):]
    elif self_closing is not None:
        opening = opening[:self_closing.start()] + f' transform="{transform}"' + opening[self_closing.start():]
    else:
        opening = opening[:-1] + f' transform="{transform}">'
    return svg[:root_start] + opening + svg[root_end:]
