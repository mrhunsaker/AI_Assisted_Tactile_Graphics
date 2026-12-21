"""Physical page and output-device profiles for tactile SVG generation."""
from __future__ import annotations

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
    braille_sizes = device["braille_font_sizes_mm"]
    if braille_sizes and float(index_braille_size_mm) not in braille_sizes:
        raise ValueError(
            f"Index Basic-D V5 braille size must be one of {braille_sizes} mm."
        )
    return {
        "paper_size": paper_size,
        "paper_label": paper["label"],
        "page_width_mm": paper["width_mm"],
        "page_height_mm": paper["height_mm"],
        "page_margin_mm": max(paper["margin_x_mm"], paper["margin_y_mm"]),
        "page_margin_x_mm": paper["margin_x_mm"],
        "page_margin_y_mm": paper["margin_y_mm"],
        "device_profile": device_profile,
        "device_label": device["label"],
        "device_description": device["description"],
        "coordinate_resolution_mm": device["coordinate_resolution_mm"],
        "minimum_graphic_dot_spacing_mm": device["minimum_graphic_dot_spacing_mm"],
        "index_braille_size_mm": float(index_braille_size_mm) if device_profile == "index_basic_d_v5" else None,
        "viewplus_braille_standard": viewplus_braille_standard if device_profile == "viewplus_delta" else None,
        "production_note": (
            "SVG dimensions describe the physical sheet. Driver settings, feed alignment, "
            "braille translation/spacing, dot height, and minimum clearances must be "
            "verified in the target device software and by a physical test output."
        ),
    }
