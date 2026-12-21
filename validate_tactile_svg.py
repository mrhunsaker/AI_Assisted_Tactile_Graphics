#!/usr/bin/env python3
"""
Standalone & importable validator for BANA 2022 / NLS Spec 800 tactile SVG files.
Targets Python 3.14+ (uses native lazy annotations, no __future__ import needed).
"""

from dataclasses import asdict, dataclass
import argparse
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, Literal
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
    """Read xmlns declarations on the root <svg> element directly from XML text."""
    svg_start = re.search(r"<svg\b[^>]*>", xml_text, re.DOTALL | re.IGNORECASE)
    if not svg_start:
        return {}
    header = svg_start.group(0)
    return dict(re.findall(r'xmlns:([A-Za-z0-9_-]+)\s*=\s*["\']([^"\']+)["\']', header))

def has_rotation_or_skew(transform: str | None) -> bool:
    if not transform:
        return False
    if TRANSFORM_ROTATE_RE.search(transform) or TRANSFORM_SKEW_RE.search(transform):
        return True
    for m in TRANSFORM_MATRIX_RE.finditer(transform):
        parts = [float(p) for p in re.split(r"[\s,]+", m.group(1).strip()) if p]
        if len(parts) == 6:
            _, b, c, _, _, _ = parts
            if abs(b) > 1e-6 or abs(c) > 1e-6:
                return True
    return False

def approx_bbox(elem: ET.Element, default_unit: str) -> tuple[float, float, float, float] | None:
    """Compute a conservative axis-aligned bounding box (minx, miny, maxx, maxy) in mm."""
    tag = local_tag(elem.tag)
    if tag == "rect":
        x = to_mm(elem.get("x", "0"), default_unit) or 0.0
        y = to_mm(elem.get("y", "0"), default_unit) or 0.0
        w = to_mm(elem.get("width", "0"), default_unit) or 0.0
        h = to_mm(elem.get("height", "0"), default_unit) or 0.0
        return (x, y, x + w, y + h)
    if tag == "circle":
        cx = to_mm(elem.get("cx", "0"), default_unit) or 0.0
        cy = to_mm(elem.get("cy", "0"), default_unit) or 0.0
        r = to_mm(elem.get("r", "0"), default_unit) or 0.0
        return (cx - r, cy - r, cx + r, cy + r)
    if tag == "line":
        x1 = to_mm(elem.get("x1", "0"), default_unit) or 0.0
        y1 = to_mm(elem.get("y1", "0"), default_unit) or 0.0
        x2 = to_mm(elem.get("x2", "0"), default_unit) or 0.0
        y2 = to_mm(elem.get("y2", "0"), default_unit) or 0.0
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    if tag == "text":
        x = to_mm(elem.get("x", "0"), default_unit) or 0.0
        y = to_mm(elem.get("y", "0"), default_unit) or 0.0
        text = "".join(elem.itertext()).strip()
        cell_pitch_mm = 6.223  # NLS Spec 800 nominal cell-to-cell spacing
        line_pitch_mm = 10.16  # NLS Spec 800 nominal line-to-line spacing
        w = max(len(text), 1) * cell_pitch_mm
        return (x, y - line_pitch_mm * 0.7, x + w, y + line_pitch_mm * 0.3)
    return None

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
) -> ValidationReport:
    """Validate an SVG string against BANA 2022 tactile graphics rules VR-01..VR-08."""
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
    w_match = LENGTH_RE.match(width_attr)
    default_unit = (w_match.group(2) if w_match and w_match.group(2) else "mm").lower()

    # VR-02: All layers editable in Inkscape
    top_groups = [el for el in root if local_tag(el.tag) == "g"]
    layer_labels: dict[str, ET.Element] = {}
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
            layer_labels[label] = g
        if locked == "true":
            issues.append(ValidationIssue("VR-02", "error", "Layer is locked (sodipodi:insensitive='true').", element_id=gid))

    # VR-03 & VR-04: Zero print text, UEB Unicode only, horizontal labels only
    braille_tokens_found: set[str] = set()
    for elem in root.iter():
        tag = local_tag(elem.tag)
        eid = elem.get("id")
        if tag == "textPath":
            issues.append(ValidationIssue("VR-04", "error", "<textPath> is forbidden; UEB labels must be horizontal.", element_id=eid))
        if tag in {"text", "tspan"}:
            # Check direct text node and tail only on <text> / <tspan>
            txt = elem.text or ""
            if txt.strip():
                if not BRAILLE_ALLOWED_RE.match(txt):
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
    if label_layer is not None:
        for el in label_layer.iter():
            if local_tag(el.tag) == "text":
                bb = approx_bbox(el, default_unit)
                if bb:
                    label_boxes.append((el.get("id"), bb))

    for l_name in ("03_Primary_Lines_And_Axes", "04_Lead_Lines", "05_Point_Symbols"):
        layer = layer_labels.get(l_name)
        if layer is None:
            continue
        for el in layer.iter():
            bb = approx_bbox(el, default_unit)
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
