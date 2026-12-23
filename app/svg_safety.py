"""Reject active or externally referenced SVG content before preview/export."""
from __future__ import annotations

import re

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

ACTIVE_ELEMENTS = {"script", "foreignobject", "iframe", "object", "embed", "audio", "video", "animate", "animatecolor", "animatemotion", "animatetransform", "discard", "set"}


def _normalize_css(value: str) -> str:
    """Normalize CSS comments and escapes before checking resource syntax."""
    value = re.sub(r"/\*.*?\*/", "", value, flags=re.DOTALL)

    def decode_escape(match: re.Match[str]) -> str:
        codepoint = match.group(1)
        if codepoint:
            try:
                number = int(codepoint, 16)
                return chr(number) if 0 < number <= 0x10FFFF else "\ufffd"
            except ValueError:
                return "\ufffd"
        return match.group(2) or ""

    return re.sub(r"\\([0-9a-fA-F]{1,6})\s?|\\(.)", decode_escape, value).lower()


def _css_has_dynamic_geometry(value: str) -> bool:
    """Detect CSS transforms/animations that bypass static geometry validation."""
    normalized = _normalize_css(value)
    return bool(
        re.search(
            r"(?:^|[;{}])\s*(?:transform(?:-origin|-box)?|translate|rotate|scale|perspective|"
            r"offset-(?:path|distance|rotate|anchor|position)|motion-path|"
            r"animation(?:-[\w-]+)?|transition(?:-[\w-]+)?)\s*:",
            normalized,
        )
        or re.search(r"@(?:-[\w]+-)?keyframes\b", normalized)
    )


def _external_css_urls(value: str) -> bool:
    normalized = _normalize_css(value)
    for part in normalized.split("url(")[1:]:
        target = part.split(")", 1)[0].strip().strip("'\\\"")
        if not target.startswith("#"):
            return True
    return False


def validate_svg_safety(svg_text: str) -> None:
    """Raise ValueError when SVG contains active content or external resources."""
    # UTF-8 SVG uploads may legally begin with a BOM. The upload validator
    # accepts UTF-8-SIG, so normalize the same marker before XML safety parsing.
    svg_text = svg_text.removeprefix("\ufeff")
    # Processing instructions can attach external stylesheets before the SVG
    # root. ElementTree discards them, so reject them before parsing rather
    # than allowing an xml-stylesheet instruction to bypass URL checks.
    instruction_scan = re.sub(
        r"<!--.*?-->|<!\[CDATA\[.*?\]\]>",
        " ",
        svg_text,
        flags=re.DOTALL,
    )
    if re.search(r"<\?xml-stylesheet\b", instruction_scan, flags=re.IGNORECASE):
        raise ValueError("External XML stylesheets are not permitted in SVG.")
    if re.search(r"<\?(?!xml(?:\s|\?>))", instruction_scan, flags=re.IGNORECASE):
        raise ValueError("SVG processing instructions are not permitted.")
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
            if name == "base":
                raise ValueError("SVG xml:base references are not permitted.")
            if name == "style" and _css_has_dynamic_geometry(value):
                raise ValueError("CSS transforms and animations are not permitted in SVG.")
            if name.startswith("on"):
                raise ValueError(f"SVG event-handler attribute {raw_name!r} is not permitted.")
            if name in {"href", "src"} and normalized and not normalized.startswith("#"):
                raise ValueError("External SVG resource references are not permitted.")
            if "javascript:" in normalized or "data:text/html" in normalized:
                raise ValueError("Executable or HTML data URLs are not permitted.")
            if _external_css_urls(normalized):
                raise ValueError("External CSS url() references are not permitted in SVG.")
        if tag == "style" and element.text:
            style_text = _normalize_css(element.text)
            if "@import" in style_text:
                raise ValueError("External CSS imports are not permitted in SVG.")
            if _css_has_dynamic_geometry(style_text):
                raise ValueError("CSS transforms and animations are not permitted in SVG.")
            if _external_css_urls(style_text):
                raise ValueError("External CSS url() references are not permitted in SVG.")
