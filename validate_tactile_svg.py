"""
Standalone & importable validator for BANA 2022 / NLS Spec 800 tactile SVG files.
Targets Python 3.12 and uses standard runtime-evaluated type annotations.
"""

import argparse
import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal
from xml.etree.ElementTree import Element

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

INKSCAPE_NS = "http://www.inkscape.org/namespaces/inkscape"
SODIPODI_NS = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
SVG_NS = "http://www.w3.org/2000/svg"

MM_PER_INCH = 25.4
MM_PER_PT = 25.4 / 72.0
MM_PER_PX_96 = 25.4 / 96.0

# UEB 6-dot Unicode Braille Patterns (U+2800..U+283F) + optional ASCII space
BRAILLE_ALLOWED_RE = re.compile(r"^[\u2800-\u283f\s]*$")
BRAILLE_TOKEN_RE = re.compile(r"[\u2800-\u283f]+")
LENGTH_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|in|pt|px)?\s*$", re.IGNORECASE)
TRANSFORM_ROTATE_RE = re.compile(r"rotate\s*\(", re.IGNORECASE)
TRANSFORM_SKEW_RE = re.compile(r"skew[xy]\s*\(", re.IGNORECASE)
TRANSFORM_MATRIX_RE = re.compile(
    r"matrix\s*\(\s*([^)]+)\s*\)", re.IGNORECASE
)

Severity = Literal["error", "warning", "info"]

@dataclass
class ValidationIssue:
    rule_id: str
    severity: Severity
    message: str
    element_id: str | None = None
    details: dict[str, Any] | None = None

@dataclass
class ValidationReport:
    valid: bool
    svg_name: str
    standards_version: str
    error_count: int
    warning_count: int
    issues: list[ValidationIssue]
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

def to_mm(value: str | None, default_unit: str = "mm") -> float | None:
    if value is None:
        return None
    m = LENGTH_RE.match(value)
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or default_unit).lower()
    if unit == "mm":
        return num
    if unit == "cm":
        return num * 10.0
    if unit == "in":
        return num * MM_PER_INCH
    if unit == "pt":
        return num * MM_PER_PT
    if unit == "px":
        return num * MM_PER_PX_96
    return num

def local_tag(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag

def extract_root_namespaces(xml_text: str) -> dict[str, str]:
    """Read namespace declarations from the actual root start tag, not comments."""
    searchable = re.sub(
        r"<!--.*?-->|<\?.*?\?>",
        lambda match: " " * len(match.group(0)),
        xml_text,
        flags=re.DOTALL,
    )
    root_match = re.search(r"<svg\b", searchable, re.IGNORECASE)
    if root_match is None:
        return {}
    quote = None
    root_end = None
    for index in range(root_match.end(), len(xml_text)):
        char = xml_text[index]
        if quote:
            if char == quote:
                quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == ">":
            root_end = index + 1
            break
    if root_end is None:
        return {}
    header = xml_text[root_match.start():root_end]
    return dict(re.findall(r"""xmlns:([A-Za-z0-9_-]+)\s*=\s*["']([^"']+)["']""", header))

def has_rotation_or_skew(transform: str | None) -> bool:
    if not transform:
        return False
    if TRANSFORM_ROTATE_RE.search(transform) or TRANSFORM_SKEW_RE.search(transform):
        return True
    for m in TRANSFORM_MATRIX_RE.finditer(transform):
        try:
            parts = [float(p) for p in re.split(r"[\s,]+", m.group(1).strip()) if p]
        except ValueError:
            return True
        if len(parts) != 6 or not all(math.isfinite(value) for value in parts):
            return True
        _, b, c, _, _, _ = parts
        if abs(b) > 1e-6 or abs(c) > 1e-6:
            return True
    return False

def _path_coord(px: float, py: float, relative: bool, a: float, b: float) -> tuple[float, float]:
    """Resolve one absolute or relative SVG path coordinate pair."""
    return (px + a, py + b) if relative else (a, b)


def _sample_path_points(data: str) -> list[tuple[float, float]]:
    """Flatten SVG path commands into points for conservative geometry checks.

    Bezier segments are sampled; elliptical arcs use a conservative radius
    envelope around their endpoints. Unsupported or malformed path data
    returns an empty list rather than claiming a trustworthy bounding box.
    """
    token_pattern = re.compile(
        r"[AaCcHhLlMmQqSsTtVvZz]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?"
    )
    tokens = token_pattern.findall(data)
    if re.sub(token_pattern, "", data).strip(" ,\t\r\n"):
        return []
    points: list[tuple[float, float]] = []
    i = 0
    command: str | None = None
    x = y = 0.0
    start_x = start_y = 0.0
    last_cubic: tuple[float, float] | None = None
    last_quad: tuple[float, float] | None = None
    arity = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7}

    def number() -> float:
        nonlocal i
        if i >= len(tokens) or re.fullmatch(r"[A-Za-z]", tokens[i]):
            raise ValueError("missing path parameter")
        value = float(tokens[i])
        i += 1
        if not math.isfinite(value):
            raise ValueError("non-finite path coordinate")
        return value

    def add(px: float, py: float) -> None:
        points.append((px, py))

    try:
        while i < len(tokens):
            if re.fullmatch(r"[A-Za-z]", tokens[i]):
                command = tokens[i]
                i += 1
            if command is None:
                raise ValueError("path must begin with a command")
            upper = command.upper()
            relative = command.islower()
            if not points and upper != "M":
                raise ValueError("path must begin with moveto")
            if upper == "Z":
                x, y = start_x, start_y
                add(x, y)
                last_cubic = last_quad = None
                command = None
                continue
            if upper not in arity:
                raise ValueError("unsupported path command")
            values = [number() for _ in range(arity[upper])]
            px, py = x, y
            if upper == "M" or upper == "L":
                x, y = _path_coord(px, py, relative, values[0], values[1])
                add(x, y)
                if upper == "M":
                    start_x, start_y = x, y
                    command = "l" if relative else "L"
                last_cubic = last_quad = None
            elif upper == "H":
                x = px + values[0] if relative else values[0]
                add(x, y)
                last_cubic = last_quad = None
            elif upper == "V":
                y = py + values[0] if relative else values[0]
                add(x, y)
                last_cubic = last_quad = None
            elif upper in {"C", "S"}:
                if upper == "C":
                    c1 = _path_coord(px, py, relative, values[0], values[1])
                    c2 = _path_coord(px, py, relative, values[2], values[3])
                    end = _path_coord(px, py, relative, values[4], values[5])
                else:
                    c1 = (2 * px - last_cubic[0], 2 * py - last_cubic[1]) if last_cubic else (px, py)
                    c2 = _path_coord(px, py, relative, values[0], values[1])
                    end = _path_coord(px, py, relative, values[2], values[3])
                add(*c1)
                add(*c2)
                add(*end)
                for step in range(1, 17):
                    t = step / 16
                    u = 1 - t
                    add(u**3*px + 3*u*u*t*c1[0] + 3*u*t*t*c2[0] + t**3*end[0],
                        u**3*py + 3*u*u*t*c1[1] + 3*u*t*t*c2[1] + t**3*end[1])
                x, y = end
                last_cubic, last_quad = c2, None
            elif upper in {"Q", "T"}:
                if upper == "Q":
                    control = _path_coord(px, py, relative, values[0], values[1])
                    end = _path_coord(px, py, relative, values[2], values[3])
                else:
                    control = (2 * px - last_quad[0], 2 * py - last_quad[1]) if last_quad else (px, py)
                    end = _path_coord(px, py, relative, values[0], values[1])
                add(*control)
                add(*end)
                for step in range(1, 17):
                    t = step / 16
                    u = 1 - t
                    add(u*u*px + 2*u*t*control[0] + t*t*end[0],
                        u*u*py + 2*u*t*control[1] + t*t*end[1])
                x, y = end
                last_quad, last_cubic = control, None
            elif upper == "A":
                if values[0] < 0 or values[1] < 0 or values[3] not in (0, 1) or values[4] not in (0, 1):
                    raise ValueError("invalid arc radii or flags")
                rx, ry = values[0], values[1]
                end = _path_coord(px, py, relative, values[5], values[6])
                # The rotated ellipse is contained by this endpoint envelope.
                radius = 2.0 * max(rx, ry)
                add(px-radius, py-radius)
                add(px+radius, py+radius)
                add(end[0]-radius, end[1]-radius)
                add(end[0]+radius, end[1]+radius)
                x, y = end
                last_cubic = last_quad = None
            if upper not in {"C", "S"}:
                last_cubic = None
            if upper not in {"Q", "T"}:
                last_quad = None
    except (ValueError, IndexError, OverflowError):
        return []
    return points


def approx_bbox(elem: Element, default_unit: str) -> tuple[float, float, float, float] | None:
    """Compute a conservative axis-aligned bounding box in mm.

    Supports common primitive geometry plus paths and point-list shapes. Curves
    are flattened for bounds; SVG transforms and CSS styles are not evaluated.
    """
    tag = local_tag(elem.tag)
    bbox: tuple[float, float, float, float] | None = None
    if tag == "rect":
        x = to_mm(elem.get("x", "0"), default_unit) or 0.0
        y = to_mm(elem.get("y", "0"), default_unit) or 0.0
        w = to_mm(elem.get("width", "0"), default_unit) or 0.0
        h = to_mm(elem.get("height", "0"), default_unit) or 0.0
        bbox = (x, y, x + w, y + h)
    elif tag == "circle":
        cx = to_mm(elem.get("cx", "0"), default_unit) or 0.0
        cy = to_mm(elem.get("cy", "0"), default_unit) or 0.0
        r = to_mm(elem.get("r", "0"), default_unit) or 0.0
        bbox = (cx - r, cy - r, cx + r, cy + r)
    elif tag == "ellipse":
        cx = to_mm(elem.get("cx", "0"), default_unit) or 0.0
        cy = to_mm(elem.get("cy", "0"), default_unit) or 0.0
        rx = to_mm(elem.get("rx", "0"), default_unit) or 0.0
        ry = to_mm(elem.get("ry", "0"), default_unit) or 0.0
        bbox = (cx - rx, cy - ry, cx + rx, cy + ry)
    elif tag == "line":
        x1 = to_mm(elem.get("x1", "0"), default_unit) or 0.0
        y1 = to_mm(elem.get("y1", "0"), default_unit) or 0.0
        x2 = to_mm(elem.get("x2", "0"), default_unit) or 0.0
        y2 = to_mm(elem.get("y2", "0"), default_unit) or 0.0
        bbox = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    elif tag in {"polyline", "polygon"}:
        nums = [float(v) for v in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?", elem.get("points", ""))]
        if len(nums) >= 4 and len(nums) % 2 == 0 and all(math.isfinite(v) for v in nums):
            xs, ys = nums[0::2], nums[1::2]
            unit = to_mm("1", default_unit) or 1.0
            bbox = (min(xs) * unit, min(ys) * unit, max(xs) * unit, max(ys) * unit)
    elif tag == "path":
        points = _sample_path_points(elem.get("d", ""))
        if points:
            xs, ys = zip(*points)
            unit = to_mm("1", default_unit) or 1.0
            bbox = (min(xs) * unit, min(ys) * unit, max(xs) * unit, max(ys) * unit)
    elif tag == "text":
        x = to_mm(elem.get("x", "0"), default_unit)
        y = to_mm(elem.get("y", "0"), default_unit)
        if x is not None and y is not None:
            text = "".join(elem.itertext()).strip()
            cell_pitch_mm = 6.223
            line_pitch_mm = 10.16
            w = max(len(text), 1) * cell_pitch_mm
            bbox = (x, y - line_pitch_mm * 0.7, x + w, y + line_pitch_mm * 0.3)
    elif tag == "image":
        x = to_mm(elem.get("x", "0"), default_unit)
        y = to_mm(elem.get("y", "0"), default_unit)
        width = to_mm(elem.get("width"), default_unit)
        height = to_mm(elem.get("height"), default_unit)
        if x is not None and y is not None and width is not None and height is not None and width >= 0 and height >= 0:
            bbox = (x, y, x + width, y + height)

    if bbox is None:
        return None
    # Include half the explicit stroke width so line geometry is not treated
    # as dimensionless when checking label-to-line clearance.
    stroke = to_mm(elem.get("stroke-width"), default_unit)
    if stroke is None:
        stroke = 0.0
    pad = max(stroke, 0.0) / 2.0
    return (bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad)

def _parse_svg_transform(value: str) -> list[tuple[str, list[float]]] | None:
    """Parse supported affine SVG transforms; return None for unknown syntax."""
    operations: list[tuple[str, list[float]]] = []
    matches = list(re.finditer(r"([A-Za-z]+)\s*\(([^)]*)\)", value))
    remainder = re.sub(r"[A-Za-z]+\s*\([^)]*\)", "", value).strip(" ,\t\r\n")
    if remainder:
        return None
    for match in matches:
        name = match.group(1).lower()
        try:
            args = [float(v) for v in re.split(r"[\s,]+", match.group(2).strip()) if v]
        except ValueError:
            return None
        expected = {"matrix": (6,), "translate": (1, 2), "scale": (1, 2), "rotate": (1, 3)}.get(name)
        if expected is None or len(args) not in expected or not all(math.isfinite(v) for v in args):
            return None
        operations.append((name, args))
    return operations if operations or not value.strip() else None


def _apply_svg_transforms(
    bbox: tuple[float, float, float, float],
    ancestors: list[Element],
    default_unit: str,
    *,
    skip_element: Element | None = None,
) -> tuple[float, float, float, float] | None:
    """Apply affine transforms; optionally leave the outer SVG transform for post-viewBox mapping."""
    points = [(bbox[0], bbox[1]), (bbox[0], bbox[3]), (bbox[2], bbox[1]), (bbox[2], bbox[3])]
    unit_mm = to_mm("1", default_unit) or 1.0
    for ancestor in ancestors:
        if ancestor is skip_element:
            continue
        raw = ancestor.get("transform")
        if not raw:
            continue
        operations = _parse_svg_transform(raw)
        if operations is None:
            return None
        for name, args in reversed(operations):
            if name == "matrix":
                a, b, c, d, e, f = args
                points = [(a*x+c*y+e*unit_mm, b*x+d*y+f*unit_mm) for x, y in points]
            elif name == "translate":
                dx, dy = args[0], args[1] if len(args) == 2 else 0.0
                points = [(x+dx*unit_mm, y+dy*unit_mm) for x, y in points]
            elif name == "scale":
                sx, sy = args[0], args[1] if len(args) == 2 else args[0]
                points = [(x*sx, y*sy) for x, y in points]
            elif name == "rotate":
                angle = math.radians(args[0])
                cx, cy = (args[1], args[2]) if len(args) == 3 else (0.0, 0.0)
                cx *= unit_mm
                cy *= unit_mm
                co, si = math.cos(angle), math.sin(angle)
                points = [
                    (cx+co*(x-cx)-si*(y-cy), cy+si*(x-cx)+co*(y-cy))
                    for x, y in points
                ]
    xs, ys = zip(*points)
    return (min(xs), min(ys), max(xs), max(ys))

def _viewbox_mapping(
    viewbox: list[float] | None,
    page_width_mm: float,
    page_height_mm: float,
    preserve_aspect_ratio: str = "xMidYMid meet",
) -> tuple[float, float, float, float] | None:
    """Return x/y scale and offsets from viewBox user units to physical mm."""
    if viewbox is None:
        return 1.0, 1.0, 0.0, 0.0
    if len(viewbox) != 4 or not all(math.isfinite(value) for value in viewbox) or viewbox[2] <= 0 or viewbox[3] <= 0:
        return None
    parts = preserve_aspect_ratio.split()
    if parts and parts[0].lower() == "defer":
        parts = parts[1:]
    alignment = parts[0] if parts else "xMidYMid"
    mode = parts[1].lower() if len(parts) > 1 else "meet"
    if alignment == "none":
        if len(parts) > 1:
            return None
        sx, sy = page_width_mm / viewbox[2], page_height_mm / viewbox[3]
        return sx, sy, -viewbox[0] * sx, -viewbox[1] * sy
    if alignment not in {
        "xMinYMin", "xMidYMin", "xMaxYMin",
        "xMinYMid", "xMidYMid", "xMaxYMid",
        "xMinYMax", "xMidYMax", "xMaxYMax",
    } or mode not in {"meet", "slice"} or len(parts) > 2:
        return None
    scale = (
        min(page_width_mm / viewbox[2], page_height_mm / viewbox[3])
        if mode == "meet"
        else max(page_width_mm / viewbox[2], page_height_mm / viewbox[3])
    )
    extra_x = page_width_mm - viewbox[2] * scale
    extra_y = page_height_mm - viewbox[3] * scale
    x_factor = {"Min": 0.0, "Mid": 0.5, "Max": 1.0}[alignment[1:4]]
    y_factor = {"Min": 0.0, "Mid": 0.5, "Max": 1.0}[alignment[5:8]]
    return scale, scale, extra_x * x_factor - viewbox[0] * scale, extra_y * y_factor - viewbox[1] * scale


def _ancestor_chain(element: Element | None, parent_map: dict[Element, Element]):
    while element is not None:
        yield element
        element = parent_map.get(element)


def bbox_gap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)

def validate_tactile_svg(
    svg_text: str,
    *,
    svg_name: str = "input.svg",
    companion_text: str | None = None,
    standards: dict[str, Any] | None = None,
    output_config: dict[str, Any] | None = None,
) -> ValidationReport:
    """Validate an SVG string against BANA 2022 tactile graphics rules VR-01..VR-09."""
    issues: list[ValidationIssue] = []
    version = (standards or {}).get("skill_metadata", {}).get("version", "1.0.0")

    # Thresholds (with defaults matching generate-tactile-graphics-standards.json)
    min_clearance_mm = 3.175
    min_primary_line_mm = 12.7
    min_lead_line_mm = 19.05
    min_point_diam_mm = 6.35
    min_area_mm2 = 161.29
    max_variety = 5

    if standards:
        geom = standards.get("spacing_and_component_geometry", {})
        min_clearance_mm = geom.get("clearances", {}).get("min_label_to_any_element_buffer", {}).get("mm_exact", min_clearance_mm)
        min_primary_line_mm = geom.get("lines", {}).get("min_primary_line_length", {}).get("mm_exact", min_primary_line_mm)
        min_lead_line_mm = geom.get("lines", {}).get("lead_lines", {}).get("min_length_mm", min_lead_line_mm)
        min_point_diam_mm = geom.get("point_symbols", {}).get("min_diameter", {}).get("mm_exact", min_point_diam_mm)
        min_area_mm2 = geom.get("area_textures", {}).get("min_area_mm2_exact", min_area_mm2)
        max_variety = geom.get("lines", {}).get("max_distinct_line_styles_per_graphic", max_variety)

    # VR-10: Enforce the selected physical output profile when supplied.
    expected_page = None
    page_margins = (0.0, 0.0)
    if output_config is not None:
        try:
            expected_width = float(output_config["page_width_mm"])
            expected_height = float(output_config["page_height_mm"])
            margin_x = float(output_config.get("page_margin_x_mm", output_config.get("page_margin_mm", 0.0)))
            margin_y = float(output_config.get("page_margin_y_mm", output_config.get("page_margin_mm", 0.0)))
            if not all(math.isfinite(v) for v in (expected_width, expected_height, margin_x, margin_y)):
                raise ValueError
            if expected_width <= 0 or expected_height <= 0 or margin_x < 0 or margin_y < 0:
                raise ValueError
            if margin_x * 2 >= expected_width or margin_y * 2 >= expected_height:
                raise ValueError
            expected_page = (expected_width, expected_height)
            page_margins = (margin_x, margin_y)
        except (KeyError, TypeError, ValueError, OverflowError):
            issues.append(ValidationIssue(
                "VR-10", "error", "Selected output profile has invalid physical page or margin values."
            ))

    # VR-01: Well-formed XML + required Inkscape/Sodipodi namespaces
    try:
        root = ET.fromstring(svg_text)
    except (ET.ParseError, DefusedXmlException) as exc:
        issues.append(ValidationIssue("VR-01", "error", f"Invalid XML: {exc}"))
        return ValidationReport(
            valid=False,
            svg_name=svg_name,
            standards_version=version,
            error_count=1,
            warning_count=0,
            issues=issues,
            metrics={},
        )

    if local_tag(root.tag) != "svg":
        issues.append(ValidationIssue("VR-01", "error", f"Root element must be <svg>, got <{local_tag(root.tag)}>."))

    namespaces = extract_root_namespaces(svg_text)
    if namespaces.get("inkscape") != INKSCAPE_NS:
        issues.append(ValidationIssue("VR-01", "error", f"Missing or invalid xmlns:inkscape declaration (expected {INKSCAPE_NS})."))
    if namespaces.get("sodipodi") != SODIPODI_NS:
        issues.append(ValidationIssue("VR-01", "error", f"Missing or invalid xmlns:sodipodi declaration (expected {SODIPODI_NS})."))

    width_attr = root.get("width", "")
    height_attr = root.get("height", "")
    viewbox_raw = root.get("viewBox") or root.get("viewbox")
    # Unitless geometry is expressed in viewBox user units when a viewBox is
    # present, and in CSS px otherwise. Physical root dimensions use CSS px
    # as their unitless default regardless of the geometry coordinate system.
    default_unit = "mm" if viewbox_raw else "px"
    page_width_mm = to_mm(width_attr, "px")
    page_height_mm = to_mm(height_attr, "px")
    if page_width_mm is None or page_height_mm is None or page_width_mm <= 0 or page_height_mm <= 0:
        issues.append(ValidationIssue(
            "VR-09", "error", "SVG must declare positive physical width and height to validate page bounds."
        ))
    else:
        if expected_page is not None and (
            abs(page_width_mm - expected_page[0]) > 0.1 or abs(page_height_mm - expected_page[1]) > 0.1
        ):
            issues.append(ValidationIssue(
                "VR-10", "error",
                "SVG physical page dimensions do not match the selected output profile.",
                details={"svg_page_mm": [round(page_width_mm, 3), round(page_height_mm, 3)],
                         "expected_page_mm": [expected_page[0], expected_page[1]]},
            ))
        try:
            vb = [float(v) for v in re.split(r"[\s,]+", viewbox_raw.strip()) if v] if viewbox_raw else None
        except ValueError:
            vb = [float("nan")]
        if vb and (len(vb) != 4 or vb[2] <= 0 or vb[3] <= 0):
            issues.append(ValidationIssue("VR-09", "error", "SVG viewBox is malformed; physical page bounds cannot be verified."))
        else:
            mapping = _viewbox_mapping(
                vb,
                page_width_mm,
                page_height_mm,
                root.get("preserveAspectRatio", "xMidYMid meet"),
            )
            if mapping is None:
                issues.append(ValidationIssue(
                    "VR-09", "error",
                    "SVG preserveAspectRatio or viewBox mapping is unsupported; physical page bounds cannot be verified.",
                ))
                mapping = (1.0, 1.0, 0.0, 0.0)
            scale_x, scale_y, offset_x, offset_y = mapping
            parent_map = {child: parent for parent in root.iter() for child in parent}
            excluded = {"defs", "clipPath", "mask", "marker", "pattern", "symbol"}
            drawable = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "image", "use"}
            for nested_svg in root.iter():
                if nested_svg is root or local_tag(nested_svg.tag) != "svg":
                    continue
                parent = parent_map.get(nested_svg)
                if any(
                    local_tag(ancestor.tag) in excluded
                    for ancestor in _ancestor_chain(parent, parent_map)
                ):
                    continue
                issues.append(ValidationIssue(
                    "VR-09", "error",
                    "Nested SVG viewports are unsupported by static page-bound validation.",
                    element_id=nested_svg.get("id"),
                ))
            for element in root.iter():
                if local_tag(element.tag) not in drawable:
                    continue
                ancestors = [element]
                parent = parent_map.get(element)
                excluded_parent = False
                while parent is not None:
                    if local_tag(parent.tag) in excluded:
                        excluded_parent = True
                        break
                    ancestors.append(parent)
                    parent = parent_map.get(parent)
                if excluded_parent:
                    continue
                # Page-guide layer is explicitly nonprinting and must not be
                # constrained by the printable content margin.
                if any(
                    ancestor.get(f"{{{INKSCAPE_NS}}}label") == "01_Page_Guides_NonPrinting"
                    for ancestor in ancestors
                ):
                    continue
                bbox = approx_bbox(element, default_unit)
                if bbox is None:
                    tag_name = local_tag(element.tag)
                    if (tag_name == "path" and element.get("d", "").strip()) or tag_name in {"image", "use"}:
                        message = (
                            "Malformed or unsupported SVG path data prevents reliable page-bound validation."
                            if tag_name == "path"
                            else f"Unsupported or malformed <{tag_name}> geometry prevents reliable page-bound validation."
                        )
                        issues.append(ValidationIssue(
                            "VR-09", "error", message, element_id=element.get("id")
                        ))
                    continue
                transformed = _apply_svg_transforms(bbox, ancestors, default_unit, skip_element=root)
                if transformed is None:
                    issues.append(ValidationIssue(
                        "VR-09", "error",
                        "Unsupported or malformed SVG transform prevents reliable page-bound validation.",
                        element_id=element.get("id"),
                    ))
                    continue
                transformed = tuple(
                    value * (scale_x if i % 2 == 0 else scale_y)
                    + (offset_x if i % 2 == 0 else offset_y)
                    for i, value in enumerate(transformed)
                )
                transformed = _apply_svg_transforms(transformed, [root], "px")
                if transformed is None:
                    issues.append(ValidationIssue(
                        "VR-09", "error",
                        "Unsupported or malformed outer SVG transform prevents reliable page-bound validation.",
                        element_id=element.get("id"),
                    ))
                    continue
                if expected_page is not None and (
                    transformed[0] < page_margins[0] - 0.01
                    or transformed[1] < page_margins[1] - 0.01
                    or transformed[2] > page_width_mm - page_margins[0] + 0.01
                    or transformed[3] > page_height_mm - page_margins[1] + 0.01
                ):
                    issues.append(ValidationIssue(
                        "VR-10", "error",
                        "Rendered element intrudes into the configured non-printing page margin.",
                        element_id=element.get("id"),
                        details={"bbox_mm": [round(v, 3) for v in transformed],
                                 "margins_mm": [page_margins[0], page_margins[1]]},
                    ))
                if (
                    transformed[0] < -0.01 or transformed[1] < -0.01
                    or transformed[2] > page_width_mm + 0.01
                    or transformed[3] > page_height_mm + 0.01
                ):
                    issues.append(ValidationIssue(
                        "VR-09", "error",
                        "Rendered element extends beyond the physical SVG page bounds.",
                        element_id=element.get("id"),
                        details={"bbox_mm": [round(v, 3) for v in transformed],
                                 "page_mm": [page_width_mm, page_height_mm]},
                    ))

    # VR-02: All layers editable in Inkscape
    top_groups = [el for el in root if local_tag(el.tag) == "g"]
    layer_labels: dict[str, Element] = {}
    for g in top_groups:
        gid = g.get("id")
        groupmode = g.get(f"{{{INKSCAPE_NS}}}groupmode")
        label = g.get(f"{{{INKSCAPE_NS}}}label")
        locked = g.get(f"{{{SODIPODI_NS}}}insensitive")
        if groupmode != "layer":
            issues.append(ValidationIssue("VR-02", "error", "Top-level <g> missing inkscape:groupmode='layer'.", element_id=gid))
        if not label:
            issues.append(ValidationIssue("VR-02", "error", "Top-level layer <g> missing inkscape:label.", element_id=gid))
        else:
            if label in layer_labels:
                issues.append(ValidationIssue(
                    "VR-02", "error", f"Duplicate Inkscape layer label: {label}.", element_id=gid
                ))
            else:
                layer_labels[label] = g
        if locked == "true":
            issues.append(ValidationIssue("VR-02", "error", "Layer is locked (sodipodi:insensitive='true').", element_id=gid))

    # Required editable layers and globally unique element identifiers.
    required_layers = ["01_Page_Guides_NonPrinting","02_Area_Textures","03_Primary_Lines_And_Axes","04_Lead_Lines","05_Point_Symbols","06_Key_Legend_Samples","07_UEB_Braille_Labels"]
    for required_label in required_layers:
        if required_label not in layer_labels:
            issues.append(ValidationIssue(
                "VR-02", "error", f"Required editable layer is missing: {required_label}."
            ))
    seen_ids: set[str] = set()
    for element in root.iter():
        element_id = element.get("id")
        if not element_id:
            continue
        if element_id in seen_ids:
            issues.append(ValidationIssue(
                "VR-02", "error", f"Duplicate SVG element id: {element_id}.", element_id=element_id
            ))
        else:
            seen_ids.add(element_id)

    # VR-03 & VR-04: Zero print text, UEB Unicode only, horizontal labels only.
    # Validate the complete rendered text subtree once per <text>, so nested
    # <tspan>, <a>, and mixed-content tail text cannot bypass the print-text rule.
    braille_tokens_found: set[str] = set()
    for elem in root.iter():
        tag = local_tag(elem.tag)
        eid = elem.get("id")
        if tag == "textPath":
            issues.append(ValidationIssue("VR-04", "error", "<textPath> is forbidden; UEB labels must be horizontal.", element_id=eid))
        if tag in {"text", "tspan"}:
            txt = "".join(elem.itertext()) if tag == "text" else (elem.text or "")
            if txt.strip():
                if not BRAILLE_ALLOWED_RE.fullmatch(txt):
                    bad_chars = sorted({c for c in txt if not re.match(r"[\u2800-\u283f\s]", c)})
                    issues.append(
                        ValidationIssue(
                            "VR-03",
                            "error",
                            f"Non-UEB/print characters detected in <{tag}>: {''.join(bad_chars)!r}",
                            element_id=eid,
                            details={"text_preview": txt[:40], "invalid_chars": bad_chars},
                        )
                    )
                for tok in BRAILLE_TOKEN_RE.findall(txt):
                    braille_tokens_found.add(tok)
            if has_rotation_or_skew(elem.get("transform")):
                issues.append(
                    ValidationIssue("VR-04", "error", f"Rotated or skewed transform on <{tag}> is forbidden.", element_id=eid)
                )

    # Check layer-level rotation on UEB label layer
    label_layer = layer_labels.get("07_UEB_Braille_Labels")
    if label_layer is not None and has_rotation_or_skew(label_layer.get("transform")):
        issues.append(ValidationIssue("VR-04", "error", "UEB Braille label layer must not be rotated or skewed.", element_id=label_layer.get("id")))

    # VR-05: Minimum 3.175 mm (1/8 in) clearance between labels/points and unrelated strokes
    label_boxes: list[tuple[str | None, tuple[float, float, float, float]]] = []
    obstacle_boxes: list[tuple[str | None, tuple[float, float, float, float]]] = []
    parent_map = {child: parent for parent in root.iter() for child in parent}
    non_rendered_containers = {"defs", "clipPath", "mask", "marker", "pattern", "symbol"}

    def inside_non_rendered_container(element: Element) -> bool:
        parent = parent_map.get(element)
        while parent is not None:
            if local_tag(parent.tag) in non_rendered_containers:
                return True
            parent = parent_map.get(parent)
        return False

    clearance_mapping = (
        _viewbox_mapping(
            vb, page_width_mm, page_height_mm,
            root.get("preserveAspectRatio", "xMidYMid meet"),
        )
        if page_width_mm is not None and page_height_mm is not None
        else None
    ) or (1.0, 1.0, 0.0, 0.0)
    clearance_scale_x, clearance_scale_y = clearance_mapping[:2]

    def transformed_bbox(element: Element) -> tuple[float, float, float, float] | None:
        bbox = approx_bbox(element, default_unit)
        if bbox is None:
            return None
        ancestors = [element]
        parent = parent_map.get(element)
        while parent is not None:
            ancestors.append(parent)
            parent = parent_map.get(parent)
        transformed = _apply_svg_transforms(bbox, ancestors, default_unit, skip_element=root)
        if transformed is None:
            return None
        mapped = tuple(
            value * (clearance_scale_x if index % 2 == 0 else clearance_scale_y)
            for index, value in enumerate(transformed)
        )
        return _apply_svg_transforms(mapped, [root], "px")

    if label_layer is not None:
        for el in label_layer.iter():
            if inside_non_rendered_container(el):
                continue
            if local_tag(el.tag) == "text":
                bb = transformed_bbox(el)
                if bb:
                    label_boxes.append((el.get("id"), bb))
            elif local_tag(el.tag) == "circle":
                # The dedicated Braille layer can contain editable vector dots
                # instead of <text>; treat every circle there as label geometry.
                label_parent = parent_map.get(el)
                label_id = el.get("id")
                while label_parent is not None and label_parent is not label_layer:
                    if label_parent.get("data-braille-text") is not None or (
                        label_id is None and label_parent.get("id") is not None
                    ):
                        label_id = label_parent.get("id")
                    label_parent = parent_map.get(label_parent)
                bb = transformed_bbox(el)
                if bb:
                    label_boxes.append((label_id, bb))

    for l_name in ("02_Area_Textures", "03_Primary_Lines_And_Axes", "04_Lead_Lines", "05_Point_Symbols", "06_Key_Legend_Samples"):
        layer = layer_labels.get(l_name)
        if layer is None:
            continue
        for el in layer.iter():
            if inside_non_rendered_container(el):
                continue
            bb = transformed_bbox(el)
            if bb:
                obstacle_boxes.append((el.get("id"), bb))

    for lid, lb in label_boxes:
        for oid, ob in obstacle_boxes:
            gap = bbox_gap(lb, ob)
            if gap < min_clearance_mm:
                issues.append(
                    ValidationIssue(
                        "VR-05",
                        "error",
                        f"Clearance {gap:.2f} mm is below minimum {min_clearance_mm:.3f} mm (1/8 in).",
                        element_id=lid,
                        details={"against_element_id": oid, "gap_mm": round(gap, 3)},
                    )
                )

    # VR-06: Component variety caps (<= 5 textures, line styles, point symbols)
    textures_used: set[str] = set()
    line_styles_used: set[str] = set()
    point_symbols_used: set[str] = set()

    if (tex_layer := layer_labels.get("02_Area_Textures")) is not None:
        for el in tex_layer.iter():
            # Match the Node validator: only rendered area-shape elements
            # contribute to texture variety, not group/text metadata fills.
            if local_tag(el.tag) not in {"rect", "path", "polygon", "circle"}:
                continue
            fill = el.get("fill")
            if fill and fill != "none":
                textures_used.add(fill)

    if (line_layer := layer_labels.get("03_Primary_Lines_And_Axes")) is not None:
        for el in line_layer.iter():
            if local_tag(el.tag) in {"line", "path", "polyline", "polygon", "rect"}:
                dash = el.get("stroke-dasharray") or "solid"
                sw = el.get("stroke-width") or "default"
                line_styles_used.add(f"{dash}|{sw}")

    if (pt_layer := layer_labels.get("05_Point_Symbols")) is not None:
        for el in pt_layer.iter():
            tag = local_tag(el.tag)
            if tag in {"circle", "rect", "polygon", "path"}:
                point_symbols_used.add(f"{tag}|{el.get('fill', 'none')}")

    if len(textures_used) > max_variety:
        issues.append(ValidationIssue("VR-06", "error", f"Too many area textures: {len(textures_used)} (max {max_variety})."))
    if len(line_styles_used) > max_variety:
        issues.append(ValidationIssue("VR-06", "error", f"Too many line styles: {len(line_styles_used)} (max {max_variety})."))
    if len(point_symbols_used) > max_variety:
        issues.append(ValidationIssue("VR-06", "error", f"Too many point symbol types: {len(point_symbols_used)} (max {max_variety})."))

    # VR-07: Minimum element dimensions (warnings)
    if line_layer is not None:
        for el in line_layer.iter():
            if local_tag(el.tag) == "line":
                x1, y1 = to_mm(el.get("x1"), default_unit) or 0.0, to_mm(el.get("y1"), default_unit) or 0.0
                x2, y2 = to_mm(el.get("x2"), default_unit) or 0.0, to_mm(el.get("y2"), default_unit) or 0.0
                length = math.hypot(x2 - x1, y2 - y1)
                if length < min_primary_line_mm:
                    issues.append(
                        ValidationIssue("VR-07", "warning", f"Primary line length {length:.2f} mm < {min_primary_line_mm} mm.", element_id=el.get("id"))
                    )

    if (lead_layer := layer_labels.get("04_Lead_Lines")) is not None:
        for el in lead_layer.iter():
            if local_tag(el.tag) == "line":
                x1, y1 = to_mm(el.get("x1"), default_unit) or 0.0, to_mm(el.get("y1"), default_unit) or 0.0
                x2, y2 = to_mm(el.get("x2"), default_unit) or 0.0, to_mm(el.get("y2"), default_unit) or 0.0
                length = math.hypot(x2 - x1, y2 - y1)
                if length < min_lead_line_mm:
                    issues.append(
                        ValidationIssue("VR-07", "warning", f"Lead line length {length:.2f} mm < {min_lead_line_mm} mm.", element_id=el.get("id"))
                    )

    if pt_layer is not None:
        for el in pt_layer.iter():
            if local_tag(el.tag) == "circle":
                r = to_mm(el.get("r"), default_unit) or 0.0
                if (2.0 * r) < min_point_diam_mm:
                    issues.append(
                        ValidationIssue("VR-07", "warning", f"Point symbol diameter {2.0 * r:.2f} mm < {min_point_diam_mm} mm.", element_id=el.get("id"))
                    )

    if tex_layer is not None:
        for el in tex_layer.iter():
            if local_tag(el.tag) == "rect":
                w = to_mm(el.get("width"), default_unit) or 0.0
                h = to_mm(el.get("height"), default_unit) or 0.0
                if (w * h) < min_area_mm2:
                    issues.append(
                        ValidationIssue("VR-07", "warning", f"Textured area {w * h:.1f} mm² < {min_area_mm2} mm² (0.25 sq in).", element_id=el.get("id"))
                    )

    # VR-08: Companion embossing document key completeness parity
    if companion_text is not None:
        for token in sorted(braille_tokens_found):
            if token not in companion_text:
                issues.append(
                    ValidationIssue(
                        "VR-08",
                        "error",
                        f"UEB abbreviation token {token!r} missing from companion embossing document.",
                    )
                )
    elif braille_tokens_found:
        issues.append(
            ValidationIssue(
                "VR-08",
                "warning",
                "No companion embossing document supplied; skipped key-parity check.",
            )
        )

    errors = sum(1 for i in issues if i.severity == "error")
    warnings = sum(1 for i in issues if i.severity == "warning")
    return ValidationReport(
        valid=(errors == 0),
        svg_name=svg_name,
        standards_version=version,
        error_count=errors,
        warning_count=warnings,
        issues=issues,
        metrics={
            "layers_found": len(layer_labels),
            "ueb_tokens_found": len(braille_tokens_found),
            "textures_count": len(textures_used),
            "line_styles_count": len(line_styles_used),
            "point_symbols_count": len(point_symbols_used),
        },
    )

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an SVG tactile graphic against BANA 2022 standards.")
    parser.add_argument("svg", type=Path, help="Path to the SVG file to validate.")
    parser.add_argument("--companion", type=Path, default=None, help="Optional path to companion embossing document.")
    parser.add_argument("--standards", type=Path, default=None, help="Optional path to generate-tactile-graphics-standards.json.")
    parser.add_argument("--json", action="store_true", help="Output report as JSON.")
    args = parser.parse_args(argv)

    svg_text = args.svg.read_text(encoding="utf-8")
    companion_text = args.companion.read_text(encoding="utf-8") if args.companion else None
    standards = json.loads(args.standards.read_text(encoding="utf-8")) if args.standards else None

    report = validate_tactile_svg(
        svg_text,
        svg_name=args.svg.name,
        companion_text=companion_text,
        standards=standards,
    )

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    else:
        status = "PASS" if report.valid else "FAIL"
        print(f"[{status}] {report.svg_name} — {report.error_count} error(s), {report.warning_count} warning(s)")
        for issue in report.issues:
            loc = f" (#{issue.element_id})" if issue.element_id else ""
            print(f"  - [{issue.severity.upper()}] {issue.rule_id}{loc}: {issue.message}")

    return 0 if report.valid else 1

if __name__ == "__main__":
    raise SystemExit(main())
