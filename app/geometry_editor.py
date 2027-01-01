"""Safe, deterministic edits to identified SVG tactile geometry elements."""
from __future__ import annotations

import math
import re
from html import unescape
from typing import Any

from defusedxml import ElementTree as SafeET

EDITABLE_TAGS = {"circle", "ellipse", "line", "path", "polygon", "polyline", "rect"}
NUMERIC_ATTRIBUTES = {
    "circle": {"cx", "cy", "r"},
    "ellipse": {"cx", "cy", "rx", "ry"},
    "line": {"x1", "y1", "x2", "y2"},
    "rect": {"x", "y", "width", "height", "rx", "ry"},
    "path": set(),
    "polygon": set(),
    "polyline": set(),
}
STYLE_ATTRIBUTES = {"stroke-width", "opacity", "fill-opacity"}
COLOR_ATTRIBUTES = {"fill", "stroke"}
MAX_ABSOLUTE_GEOMETRY = 100_000.0
MAX_SCALE = 10.0
MIN_SCALE = 0.1


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _scan_start_tags(svg: str):
    """Yield source offsets and names for XML start tags, skipping comments/CDATA/PIs."""
    index = 0
    while index < len(svg):
        start = svg.find("<", index)
        if start < 0:
            return
        if svg.startswith("<!--", start):
            end = svg.find("-->", start + 4)
            if end < 0:
                return
            index = end + 3
            continue
        if svg.startswith("<![CDATA[", start):
            end = svg.find("]]>", start + 9)
            if end < 0:
                return
            index = end + 3
            continue
        if svg.startswith("<?", start):
            end = svg.find("?>", start + 2)
            if end < 0:
                return
            index = end + 2
            continue
        if svg.startswith("<!", start) or svg.startswith("</", start):
            quote = None
            end = start + 2
            while end < len(svg):
                char = svg[end]
                if quote:
                    if char == quote:
                        quote = None
                elif char in {"'", '"'}:
                    quote = char
                elif char == ">":
                    break
                end += 1
            index = end + 1
            continue
        quote = None
        end = start + 1
        while end < len(svg):
            char = svg[end]
            if quote:
                if char == quote:
                    quote = None
            elif char in {"'", '"'}:
                quote = char
            elif char == ">":
                break
            end += 1
        if end >= len(svg):
            return
        name_match = re.match(r"<([A-Za-z_][\w:.-]*)", svg[start:end + 1])
        if name_match:
            yield start, end + 1, name_match.group(1), svg[start:end + 1]
        index = end + 1


def _find_element(svg: str, element_id: str):
    """Return the unique parsed element and its raw source opening-tag span."""
    if not isinstance(element_id, str) or not element_id.strip():
        raise ValueError("Select an SVG element with a non-empty ID.")
    try:
        root = SafeET.fromstring(svg)
    except Exception as exc:
        raise ValueError(f"Cannot edit malformed SVG: {exc}") from exc
    matches = [element for element in root.iter() if element.get("id") == element_id]
    if len(matches) != 1:
        raise ValueError("The selected SVG element ID is missing or duplicated.")
    element = matches[0]
    tag = _local_tag(element.tag)
    if tag not in EDITABLE_TAGS or element not in set(_visible_geometry(root)):
        raise ValueError(f"SVG element <{tag}> is not visible editable tactile geometry.")
    span = None
    for start, end, raw_name, opening in _scan_start_tags(svg):
        id_match = re.search(r"""(?:\s)id\s*=\s*(["'])(.*?)\1""", opening, re.DOTALL)
        if id_match and unescape(id_match.group(2)) == element_id:
            span = (start, end, raw_name, opening)
            break
    if span is None:
        raise ValueError("Could not locate the selected element in the SVG source.")
    return element, tag, span


def _number(value: Any, name: str, *, minimum: float | None = None, maximum: float | None = None) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric.") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite.")
    if abs(result) > MAX_ABSOLUTE_GEOMETRY:
        raise ValueError(f"{name} exceeds the supported geometry range.")
    if minimum is not None and result < minimum:
        raise ValueError(f"{name} must be at least {minimum:g}.")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name} must be at most {maximum:g}.")
    return result


def _attribute_value(opening: str, name: str) -> str | None:
    match = re.search(rf"""(?:\s){re.escape(name)}\s*=\s*(["'])(.*?)\1""", opening, re.DOTALL)
    return unescape(match.group(2)) if match else None


def _visible_geometry(root):
    parents = {child: parent for parent in root.iter() for child in parent}
    excluded = {"defs", "clippath", "mask", "marker", "pattern", "symbol"}
    for element in root.iter():
        parent = parents.get(element)
        hidden_definition = False
        while parent is not None:
            if _local_tag(parent.tag) in excluded:
                hidden_definition = True
                break
            parent = parents.get(parent)
        if not hidden_definition and _local_tag(element.tag) in EDITABLE_TAGS:
            yield element


def ensure_editable_ids(svg: str) -> str:
    """Assign stable IDs to visible geometry that does not already have one."""
    try:
        root = SafeET.fromstring(svg)
    except Exception as exc:
        raise ValueError(f"Cannot prepare malformed SVG for editing: {exc}") from exc
    existing = {element.get("id") for element in root.iter() if element.get("id")}
    parsed = list(root.iter())
    raw_tags = list(_scan_start_tags(svg))
    if len(parsed) != len(raw_tags):
        raise ValueError("Cannot safely map SVG geometry to source markup for editing.")
    parents = {child: parent for parent in root.iter() for child in parent}
    excluded = {"defs", "clippath", "mask", "marker", "pattern", "symbol"}
    replacements = []
    counter = 1
    for element, (start, end, _, opening) in zip(parsed, raw_tags):
        if _local_tag(element.tag) not in EDITABLE_TAGS or element.get("id"):
            continue
        parent = parents.get(element)
        hidden_definition = False
        while parent is not None:
            if _local_tag(parent.tag) in excluded:
                hidden_definition = True
                break
            parent = parents.get(parent)
        if hidden_definition:
            continue
        while f"tactile-geometry-{counter:04d}" in existing:
            counter += 1
        element_id = f"tactile-geometry-{counter:04d}"
        existing.add(element_id)
        counter += 1
        updated = (
            opening[:-2] + f' id="{element_id}"/>'
            if re.search(r"/\s*>$", opening)
            else opening[:-1] + f' id="{element_id}">'
        )
        replacements.append((start, end, updated))
    for start, end, updated in reversed(replacements):
        svg = svg[:start] + updated + svg[end:]
    return svg


def inspect_editable_elements(svg: str) -> list[dict[str, Any]]:
    """List uniquely identified visible geometry in document order."""
    try:
        root = SafeET.fromstring(svg)
    except Exception as exc:
        raise ValueError(f"Cannot inspect malformed SVG: {exc}") from exc
    ids: dict[str, int] = {}
    for element in root.iter():
        element_id = element.get("id")
        if element_id:
            ids[element_id] = ids.get(element_id, 0) + 1
    elements = []
    for element in _visible_geometry(root):
        element_id = element.get("id")
        tag = _local_tag(element.tag)
        if element_id and ids[element_id] == 1:
            attributes = sorted(NUMERIC_ATTRIBUTES[tag] | STYLE_ATTRIBUTES | COLOR_ATTRIBUTES)
            values = {name: element.get(name) for name in attributes if element.get(name) is not None}
            elements.append({
                "id": element_id,
                "tag": tag,
                "label": f"{element_id} · <{tag}>",
                "attributes": attributes,
                "values": values,
            })
    return elements


def _append_attribute(opening: str, name: str, value: str) -> str:
    if re.search(r"/\s*>$", opening):
        return re.sub(r"/\s*>$", f' {name}="{value}"/>', opening)
    return opening[:-1] + f' {name}="{value}">'


def edit_svg_element(svg: str, element_id: str, changes: dict[str, Any]) -> str:
    """Apply validated attribute, translation, or scale edits without reserializing XML."""
    if not isinstance(changes, dict) or not changes:
        raise ValueError("Provide at least one geometry or style change.")
    _, tag, (start, end, _, opening) = _find_element(svg, element_id)
    allowed_numeric = NUMERIC_ATTRIBUTES[tag] | STYLE_ATTRIBUTES
    allowed = allowed_numeric | COLOR_ATTRIBUTES | {"translate_x", "translate_y", "scale_x", "scale_y"}
    unknown = set(changes) - allowed
    if unknown:
        raise ValueError(f"Unsupported edit properties: {', '.join(sorted(unknown))}.")
    updates: dict[str, str] = {}
    for name, raw in changes.items():
        if name in allowed_numeric:
            if name in {"width", "height", "r", "rx", "ry", "stroke-width"}:
                value = _number(raw, name, minimum=0.01, maximum=MAX_ABSOLUTE_GEOMETRY)
            elif name in {"opacity", "fill-opacity"}:
                value = _number(raw, name, minimum=0, maximum=1)
            else:
                value = _number(raw, name)
            updates[name] = f"{value:.4f}".rstrip("0").rstrip(".")
        elif name in COLOR_ATTRIBUTES:
            color = str(raw).strip().lower()
            if color != "none" and not re.fullmatch(r"#(?:[0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})", color):
                raise ValueError(f"{name} must be 'none' or a 3/4/6/8-digit hexadecimal color.")
            updates[name] = color
    opening_updated = opening
    for name, value in updates.items():
        pattern = re.compile(rf"""(\s{re.escape(name)}\s*=\s*)(["'])(.*?)\2""", re.DOTALL)
        if pattern.search(opening_updated):
            opening_updated = pattern.sub(
                lambda match, replacement=value: f'{match.group(1)}"{replacement}"',
                opening_updated,
                count=1,
            )
        else:
            opening_updated = _append_attribute(opening_updated, name, value)
    transform_keys = {"translate_x", "translate_y", "scale_x", "scale_y"}
    if transform_keys.intersection(changes):
        dx = _number(changes.get("translate_x", 0), "Horizontal placement")
        dy = _number(changes.get("translate_y", 0), "Vertical placement")
        sx = _number(changes.get("scale_x", 1), "Horizontal scale", minimum=MIN_SCALE, maximum=MAX_SCALE)
        sy = _number(changes.get("scale_y", 1), "Vertical scale", minimum=MIN_SCALE, maximum=MAX_SCALE)
        transform = _attribute_value(opening_updated, "transform") or ""
        operation = f"translate({dx:.4f} {dy:.4f}) scale({sx:.6f} {sy:.6f})"
        combined = f"{operation} {transform}".strip()
        pattern = re.compile(r"""(\stransform\s*=\s*)(["'])(.*?)\2""", re.DOTALL)
        if pattern.search(opening_updated):
            opening_updated = pattern.sub(lambda match: f'{match.group(1)}"{combined}"', opening_updated, count=1)
        else:
            opening_updated = _append_attribute(opening_updated, "transform", combined)
    if opening_updated == opening:
        raise ValueError("The edit did not change any SVG attributes.")
    return svg[:start] + opening_updated + svg[end:]
