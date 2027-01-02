"""Validated, serializable editing operations for OCR and manual text labels."""
from __future__ import annotations

import math
from typing import Any


def validate_label(
    *,
    text: Any,
    x: Any,
    y: Any,
    width: Any,
    height: Any,
    image_width: int,
    image_height: int,
    confidence: Any = None,
    accepted: bool = True,
    region_id: Any = None,
    source: str = "manual",
) -> dict[str, Any]:
    """Validate one text label in normalized source-image pixel coordinates."""
    if image_width < 1 or image_height < 1:
        raise ValueError("Source image dimensions must be positive.")
    normalized_text = " ".join(str(text or "").split())
    if not normalized_text or len(normalized_text) > 500:
        raise ValueError("Label text must contain 1–500 non-whitespace characters.")
    try:
        coordinates = [float(value) for value in (x, y, width, height)]
    except (TypeError, ValueError) as exc:
        raise ValueError("Label coordinates must be numeric.") from exc
    if not all(math.isfinite(value) for value in coordinates):
        raise ValueError("Label coordinates must be finite numbers.")
    px, py, box_width, box_height = coordinates
    if not (0 <= px < image_width and 0 <= py < image_height):
        raise ValueError("Label origin must be inside the source image.")
    if box_width <= 0 or box_height <= 0:
        raise ValueError("Label bounding-box width and height must be positive.")
    if px + box_width > image_width or py + box_height > image_height:
        raise ValueError("Label bounding box must remain inside the source image.")
    if confidence is not None:
        try:
            confidence_value = float(confidence)
        except (TypeError, ValueError) as exc:
            raise ValueError("OCR confidence must be numeric.") from exc
        if not math.isfinite(confidence_value) or not 0 <= confidence_value <= 100:
            raise ValueError("OCR confidence must be between 0 and 100.")
    else:
        confidence_value = None
    region = str(region_id or "").strip() or None
    return {
        "text": normalized_text,
        "x": round(px, 2),
        "y": round(py, 2),
        "width": round(box_width, 2),
        "height": round(box_height, 2),
        "confidence": confidence_value,
        "accepted": bool(accepted),
        "region_id": region,
        "source": "manual" if source == "manual" else "ocr",
    }


def update_label(
    labels: list[dict[str, Any]],
    index: int,
    changes: dict[str, Any],
    *,
    image_width: int,
    image_height: int,
) -> list[dict[str, Any]]:
    """Return a validated copy with one label edited."""
    if not 0 <= index < len(labels):
        raise IndexError("Label index is out of range.")
    updated = dict(labels[index])
    updated.update(changes)
    validated = validate_label(
        **{key: updated.get(key) for key in ("text", "x", "y", "width", "height")},
        image_width=image_width,
        image_height=image_height,
        confidence=updated.get("confidence"),
        accepted=updated.get("accepted", True),
        region_id=updated.get("region_id"),
        source=updated.get("source", "ocr"),
    )
    validated = {**updated, **validated}
    if set(changes).intersection({"text", "accepted"}):
        for key in ("ueb_grade", "ueb_table", "ueb_unicode", "braille_ascii"):
            validated.pop(key, None)
    if set(changes).intersection({"x", "y", "width", "height"}):
        x, y = validated["x"], validated["y"]
        right, bottom = x + validated["width"], y + validated["height"]
        validated["quad"] = [[x, y], [right, y], [right, bottom], [x, bottom]]
    validated["id"] = updated.get("id", f"label-{index + 1}")
    return [*labels[:index], validated, *labels[index + 1 :]]


def add_label(
    labels: list[dict[str, Any]],
    label: dict[str, Any],
    *,
    image_width: int,
    image_height: int,
) -> list[dict[str, Any]]:
    """Append a validated manual label with a stable session-local identifier."""
    if len(labels) >= 200:
        raise ValueError("A maximum of 200 labels can be edited in one figure.")
    validated = validate_label(
        **{key: label.get(key) for key in ("text", "x", "y", "width", "height")},
        image_width=image_width,
        image_height=image_height,
        confidence=None,
        accepted=label.get("accepted", True),
        region_id=label.get("region_id"),
        source="manual",
    )
    existing_ids = {str(item.get("id", "")) for item in labels}
    suffix = 1
    while f"manual-{suffix}" in existing_ids:
        suffix += 1
    validated["id"] = f"manual-{suffix}"
    return [*labels, validated]


def remove_label(labels: list[dict[str, Any]], index: int) -> list[dict[str, Any]]:
    """Return a copy with the selected label removed."""
    if not 0 <= index < len(labels):
        raise IndexError("Label index is out of range.")
    return [*labels[:index], *labels[index + 1 :]]


def export_reviewed_labels(labels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return accepted, nonempty labels in the established generation payload shape."""
    return [
        {key: value for key, value in label.items() if key != "accepted"}
        for label in labels
        if label.get("accepted") and str(label.get("text", "")).strip()
    ]
