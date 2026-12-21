""""Reject active or externally referenced SVG content before preview/export."""
from __future__ import annotations

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

ACTIVE_ELEMENTS = {"script", "foreignObject", "iframe", "object", "embed", "audio", "video"}


def validate_svg_safety(svg_text: str) -> None:
    """Raise ValueError when SVG contains active content or external resources."""
    try:
        root = ElementTree.fromstring(svg_text)
    except (ElementTree.ParseError, DefusedXmlException) as exc:
        raise ValueError(f"Invalid or unsafe SVG XML: {exc}") from exc
    if root.tag.split("}")[-1] != "svg":
        raise ValueError("SVG document root must be <svg>.")
    for element in root.iter():
        tag = element.tag.split("}")[-1].lower()
        if tag in ACTIVE_ELEMENTS:
            raise ValueError(f"Active SVG element <{tag}> is not permitted.")
        for raw_name, value in element.attrib.items():
            name = raw_name.split("}")[-1].lower()
            normalized = value.strip().lower()
            if name.startswith("on"):
                raise ValueError(f"SVG event-handler attribute {raw_name!r} is not permitted.")
            if name in {"href", "src"} and normalized and not normalized.startswith("#"):
                raise ValueError("External SVG resource references are not permitted.")
            if "javascript:" in normalized or "data:text/html" in normalized:
                raise ValueError("Executable or HTML data URLs are not permitted.")
            if "url(" in normalized and "url(#" not in normalized.replace(" ", ""):
                raise ValueError("External CSS url() references are not permitted.")
