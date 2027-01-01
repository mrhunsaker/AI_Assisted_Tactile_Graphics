"""Opt-in SlimSAM point-prompted segmentation and editable SVG export.

The module deliberately imports Torch/Transformers only inside the conversion
entry point. Importing the web app or uploading an image never loads model code
or weights.
"""
from __future__ import annotations

import html
import math
import threading
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from app.torch_device import select_torch_device

MODEL_ID = "Zigeng/SlimSAM-uniform-77"
MODEL_REVISION = "79c09c1ce6b4ae51f00634ed171d9b8e888f6911"
PAGE_WIDTH_MM = 215.9
PAGE_HEIGHT_MM = 279.4
PAGE_MARGIN_MM = 10.0
_MODEL = None
_MODEL_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()

# Uncontracted English Grade 1 alphabet. Braille is emitted as vector dots, not
# font glyphs, so the result does not depend on a particular braille font.
_LETTER_DOTS = {
    "a": (1,), "b": (1, 2), "c": (1, 4), "d": (1, 4, 5),
    "e": (1, 5), "f": (1, 2, 4), "g": (1, 2, 4, 5),
    "h": (1, 2, 5), "i": (2, 4), "j": (2, 4, 5),
    "k": (1, 3), "l": (1, 2, 3), "m": (1, 3, 4),
    "n": (1, 3, 4, 5), "o": (1, 3, 5), "p": (1, 2, 3, 4),
    "q": (1, 2, 3, 4, 5), "r": (1, 2, 3, 5),
    "s": (2, 3, 4), "t": (2, 3, 4, 5), "u": (1, 3, 6),
    "v": (1, 2, 3, 6), "w": (2, 4, 5, 6),
    "x": (1, 3, 4, 6), "y": (1, 3, 4, 5, 6),
    "z": (1, 3, 5, 6),
}
_PUNCT_DOTS = {
    ".": (2, 5, 6), ",": (2,), ";": (2, 3), ":": (2, 5),
    "?": (2, 3, 6), "!": (2, 3, 5), "-": (3, 6),
    "'": (3,), "/": (3, 4), "(": (1, 2, 6), ")": (3, 4, 5),
}
_DOT_POSITIONS = {
    1: (0, 0), 2: (0, 1), 3: (0, 2),
    4: (1, 0), 5: (1, 1), 6: (1, 2),
}


def _load_model():
    """Load the compact checkpoint on first explicit conversion only."""
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            try:
                import torch
                from transformers import SamModel, SamProcessor
            except ImportError as exc:
                raise RuntimeError(
                    "SlimSAM is optional. Install it with "
                    "`uv sync --extra rocm --extra slimsam` (AMD ROCm) or `uv sync --extra cpu --extra slimsam` (CPU only) before using this button."
                ) from exc
            processor = SamProcessor.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
            model = SamModel.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
            device = select_torch_device(torch)
            model.to(device)
            model.eval()
            _MODEL = (torch, processor, model, device)
    return _MODEL


def _distance_to_box(x: float, y: float, box: dict[str, Any]) -> float:
    dx = max(box["x"] - x, 0, x - (box["x"] + box["width"]))
    dy = max(box["y"] - y, 0, y - (box["y"] + box["height"]))
    return math.hypot(dx, dy)


def _angle_difference(a: float, b: float) -> float:
    delta = abs(a - b) % (2 * math.pi)
    return 2 * math.pi - delta if delta > math.pi else delta


def _leader_anchors(labels: list[dict[str, Any]], image, cv2) -> list[dict[str, Any]]:
    """Use text-excluded thin strokes and TactiDiagram-style leader-tip anchors."""
    import numpy as np

    pixels = np.asarray(image, dtype=np.int16)
    border = np.concatenate((pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]), axis=0)
    background = np.median(border, axis=0)
    foreground = (np.max(np.abs(pixels - background), axis=2) > 24).astype("uint8")

    # Estimate solid drawing occupancy to avoid treating labels printed on the
    # figure itself as external callouts with leaders.
    solid = foreground * 255
    kernel_size = max(5, round(0.008 * math.hypot(image.width, image.height)) | 1)
    solid_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    solid = cv2.morphologyEx(solid, cv2.MORPH_OPEN, solid_kernel)
    solid = cv2.morphologyEx(solid, cv2.MORPH_CLOSE, solid_kernel)
    contours, _ = cv2.findContours(solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(solid, contours, -1, 255, thickness=-1)

    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)
    tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
    thin = cv2.max(blackhat, tophat)
    _, thin = cv2.threshold(thin, 40, 255, cv2.THRESH_BINARY)
    for label in labels:
        pad = 3
        x0, y0 = max(0, label["x"] - pad), max(0, label["y"] - pad)
        x1 = min(image.width - 1, label["x"] + label["width"] + pad)
        y1 = min(image.height - 1, label["y"] + label["height"] + pad)
        cv2.rectangle(thin, (x0, y0), (x1, y1), 0, -1)
        box = solid[
            max(0, label["y"]):min(image.height, label["y"] + label["height"]),
            max(0, label["x"]):min(image.width, label["x"] + label["width"]),
        ]
        label["inside"] = bool(box.size and np.count_nonzero(box) / box.size > 0.55)

    lines = cv2.HoughLinesP(thin, 1, math.pi / 180, 18, minLineLength=18, maxLineGap=7)
    segments = []
    if lines is not None:
        for line in lines:
            x1, y1, x2, y2 = (int(v) for v in line[0])
            segments.append((x1, y1, x2, y2, math.hypot(x2 - x1, y2 - y1)))

    candidates = []
    for li, label in enumerate(labels):
        if label["inside"]:
            continue
        h = max(1, label["height"])
        cx = label["x"] + label["width"] / 2
        cy = label["y"] + h / 2
        for si, (x1, y1, x2, y2, length) in enumerate(segments):
            for px, py, qx, qy in ((x1, y1, x2, y2), (x2, y2, x1, y1)):
                dp = _distance_to_box(px, py, label)
                dq = _distance_to_box(qx, qy, label)
                if dp > max(10, 1.3 * h) or dq < 1.5 * h:
                    continue
                away = _angle_difference(
                    math.atan2(qy - py, qx - px), math.atan2(py - cy, px - cx)
                )
                if away > math.pi / 2.6:
                    continue
                candidates.append((length - 4 * dp - 40 * away, li, si, px, py, qx, qy))

    candidates.sort(reverse=True)
    used_labels: set[int] = set()
    used_segments: set[int] = set()
    for _, li, si, px, py, qx, qy in candidates:
        if li in used_labels or si in used_segments:
            continue
        used_labels.add(li)
        used_segments.add(si)
        direction = math.atan2(qy - py, qx - px)
        tip_x, tip_y = qx, qy
        for _ in range(12):
            best = None
            for sj, (ax, ay, bx, by, _) in enumerate(segments):
                if sj in used_segments:
                    continue
                gap = math.hypot(ax - tip_x, ay - tip_y)
                if gap <= 14 and _angle_difference(
                    math.atan2(by - ay, bx - ax), direction
                ) <= 0.2:
                    extension = (bx - tip_x) * math.cos(direction) + (by - tip_y) * math.sin(direction)
                    if extension > 2 and (best is None or extension > best[0]):
                        best = (extension, sj, bx, by)
                gap = math.hypot(bx - tip_x, by - tip_y)
                if gap <= 14 and _angle_difference(
                    math.atan2(ay - by, ax - bx), direction
                ) <= 0.2:
                    extension = (ax - tip_x) * math.cos(direction) + (ay - tip_y) * math.sin(direction)
                    if extension > 2 and (best is None or extension > best[0]):
                        best = (extension, sj, ax, ay)
            if best is None:
                break
            _, sj, tip_x, tip_y = best
            used_segments.add(sj)
        labels[li]["leader"] = {"x1": px, "y1": py, "x2": tip_x, "y2": tip_y}

    for label in labels:
        h = max(1, label["height"])
        cx = label["x"] + label["width"] / 2
        cy = label["y"] + h / 2
        points = []
        if label.get("leader"):
            leader = label["leader"]
            dx, dy = leader["x2"] - leader["x1"], leader["y2"] - leader["y1"]
            distance = math.hypot(dx, dy) or 1
            nudge = max(3, 0.004 * math.hypot(image.width, image.height))
            proposed = (
                leader["x2"] + dx / distance * nudge,
                leader["y2"] + dy / distance * nudge,
            )
            candidates_xy = [proposed, (leader["x2"], leader["y2"])]
            for radius in range(1, 15):
                for angle in range(16):
                    theta = angle * math.pi / 8
                    candidates_xy.append((
                        leader["x2"] + radius * math.cos(theta),
                        leader["y2"] + radius * math.sin(theta),
                    ))
        else:
            candidates_xy = [
                (label["x"] - 0.5 * h, cy),
                (label["x"] + label["width"] + 0.5 * h, cy),
                (cx, label["y"] - 0.5 * h),
                (cx, label["y"] + label["height"] + 0.5 * h),
            ]
        for x, y in candidates_xy:
            ix, iy = round(x), round(y)
            if 0 <= ix < image.width and 0 <= iy < image.height and foreground[iy, ix]:
                points.append((float(ix), float(iy)))
                if label.get("leader"):
                    break
        label["prompt_points"] = points
    return labels


def _structural_line_mask(image, labels: list[dict[str, Any]], cv2):
    """Extract long horizontal/vertical drawing strokes, excluding OCR and leaders.

    This deliberately does not treat every edge as a tactile line. Morphological
    opening retains long axis/rule-like strokes; short text strokes and callout
    leaders are removed before the result is exported as an independent layer.
    """
    import numpy as np

    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
    _, dark = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    min_dim = min(image.width, image.height)
    length = max(12, round(min_dim * 0.04))
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (length, 1))
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, length))
    horizontal = cv2.morphologyEx(dark, cv2.MORPH_OPEN, horizontal_kernel)
    vertical = cv2.morphologyEx(dark, cv2.MORPH_OPEN, vertical_kernel)
    structural = cv2.bitwise_or(horizontal, vertical)

    excluded = np.zeros_like(structural)
    for label in labels:
        x0 = max(0, int(label["x"]) - 3)
        y0 = max(0, int(label["y"]) - 3)
        x1 = min(image.width, int(label["x"] + label["width"]) + 3)
        y1 = min(image.height, int(label["y"] + label["height"]) + 3)
        cv2.rectangle(excluded, (x0, y0), (x1, y1), 255, -1)
        leader = label.get("leader")
        if leader:
            p1 = (round(leader["x1"]), round(leader["y1"]))
            p2 = (round(leader["x2"]), round(leader["y2"]))
            cv2.line(excluded, p1, p2, 255, thickness=7)

    structural = cv2.bitwise_and(structural, cv2.bitwise_not(excluded))
    return structural > 0


def _exclude_label_and_leader_pixels(mask, label: dict[str, Any], cv2, padding: int = 3):
    """Remove OCR glyphs and callout leaders from one semantic part mask."""
    import numpy as np

    clean = np.asarray(mask, dtype=np.uint8).copy()
    height, width = clean.shape[:2]
    x0 = max(0, int(label["x"]) - padding)
    y0 = max(0, int(label["y"]) - padding)
    x1 = min(width, int(label["x"] + label["width"]) + padding)
    y1 = min(height, int(label["y"] + label["height"]) + padding)
    clean[y0:y1, x0:x1] = 0
    leader = label.get("leader")
    if leader:
        exclusion = np.zeros_like(clean)
        cv2.line(
            exclusion,
            (round(leader["x1"]), round(leader["y1"])),
            (round(leader["x2"]), round(leader["y2"])),
            1,
            thickness=7,
        )
        clean[exclusion > 0] = 0
    return clean.astype(bool)


def _mask_prompt_hits(mask, points, radius: int = 4) -> int:
    """Count positive prompt points contained by a mask, allowing small raster error."""
    height, width = mask.shape[:2]
    hits = 0
    for x, y in points:
        cx, cy = round(float(x)), round(float(y))
        x0, x1 = max(0, cx - radius), min(width, cx + radius + 1)
        y0, y1 = max(0, cy - radius), min(height, cy + radius + 1)
        if x0 < x1 and y0 < y1 and bool(mask[y0:y1, x0:x1].any()):
            hits += 1
    return hits


def _select_mask(torch, processor, model, device, image, embedding, points, point_labels=None, box=None):
    """Return the tightest near-best SlimSAM candidate within the area limits."""
    processor_args = {"images": image, "return_tensors": "pt"}
    if points:
        processor_args["input_points"] = [[points]]
        processor_args["input_labels"] = [[point_labels or [1] * len(points)]]
    if box is not None:
        processor_args["input_boxes"] = [[box]]
    prompt_inputs = processor(**processor_args)
    model_args = {"image_embeddings": embedding, "multimask_output": True}
    if points:
        model_args["input_points"] = prompt_inputs["input_points"].to(device)
        model_args["input_labels"] = prompt_inputs["input_labels"].to(device)
    if box is not None:
        model_args["input_boxes"] = prompt_inputs["input_boxes"].to(device)
    with torch.inference_mode():
        output = model(**model_args)
    masks = processor.post_process_masks(
        output.pred_masks.detach().cpu(),
        prompt_inputs["original_sizes"].cpu(),
        prompt_inputs["reshaped_input_sizes"].cpu(),
    )[0][0]
    scores = output.iou_scores.reshape(-1)
    candidates = []
    plane = image.width * image.height
    for index, mask in enumerate(masks):
        binary = mask.detach().cpu().numpy() > 0
        area = int(binary.sum())
        fraction = area / max(plane, 1)
        score = float(scores[index].detach().cpu())
        labels = point_labels or [1] * len(points)
        positive_points = [point for point, label in zip(points, labels) if label == 1]
        negative_points = [point for point, label in zip(points, labels) if label == 0]
        positive_hits = _mask_prompt_hits(binary, positive_points)
        negative_hits = _mask_prompt_hits(binary, negative_points)
        box_hit = True
        if box is not None:
            x1, y1, x2, y2 = (int(round(value)) for value in box)
            box_hit = bool(binary[max(0, y1):min(binary.shape[0], y2), max(0, x1):min(binary.shape[1], x2)].any())
        prompt_valid = (not positive_points or positive_hits > 0) and negative_hits == 0 and box_hit
        if 0.0008 <= fraction <= 0.45 and prompt_valid and (positive_points or box is not None):
            candidates.append((score, positive_hits, area, binary))
    if not candidates:
        return None, 0.0
    # Prefer model confidence first, then prompt consistency; use smaller area
    # only as a final tie-breaker rather than overriding a better-scored mask.
    best = max(candidates, key=lambda candidate: (candidate[0], candidate[1], -candidate[2]))
    return best[3], best[0]


def _braille_cells(text: str) -> list[tuple[int, ...] | None]:
    """Convert supported uncontracted English Grade 1 text or reject it explicitly."""
    cells: list[tuple[int, ...] | None] = []
    numeric = False
    for index, char in enumerate(text):
        if char.isspace():
            cells.append(None)
            numeric = False
        elif char in "0123456789":
            if not numeric:
                cells.append((3, 4, 5, 6))  # number sign
                numeric = True
            digit_index = 9 if char == "0" else int(char) - 1
            cells.append(_LETTER_DOTS["abcdefghij"[digit_index]])
        elif char.isalpha() and char.lower() in _LETTER_DOTS:
            numeric = False
            if char.isupper():
                cells.append((6,))  # capital indicator
            cells.append(_LETTER_DOTS[char.lower()])
        elif char in _PUNCT_DOTS:
            numeric = False
            cells.append(_PUNCT_DOTS[char])
        else:
            raise ValueError(
                f"Unsupported Braille character {char!r} at position {index + 1}; "
                "edit the OCR label or provide an approved transcription."
            )
    return cells


def _wrap_braille_text(text: str, max_cells: int) -> list[str]:
    """Wrap supported text into lines that fit the available physical cell count."""
    if max_cells < 1:
        raise ValueError("Braille label has no usable horizontal space on the page.")
    lines: list[str] = []
    current = ""
    for char in text.strip():
        candidate = current + char
        if current and len(_braille_cells(candidate)) > max_cells:
            lines.append(current.rstrip())
            current = char.lstrip()
        else:
            current = candidate
        if len(_braille_cells(current)) > max_cells:
            raise ValueError("A Braille character sequence cannot fit within the page width.")
    if current.strip():
        lines.append(current.rstrip())
    return lines


def _braille_svg(
    text: str,
    x_mm: float,
    y_mm: float,
    label_id: int,
    dot_pitch_mm: float = 2.5,
    dot_radius_mm: float = 0.72,
    cell_pitch_mm: float = 6.2,
    line_index: int = 0,
) -> str:
    """Render Braille cells as explicit, editable circles with physical dimensions.

    Coordinates are millimetres in the page viewBox. A cell advances by the
    configured cell pitch; dots use independent horizontal/vertical dot pitch.
    """
    if not all(math.isfinite(v) for v in (x_mm, y_mm, dot_pitch_mm, dot_radius_mm, cell_pitch_mm)):
        raise ValueError("Braille geometry must use finite millimetre values.")
    if dot_pitch_mm <= 0 or dot_radius_mm <= 0 or cell_pitch_mm <= dot_pitch_mm + 2 * dot_radius_mm:
        raise ValueError("Braille dot and cell dimensions are not physically consistent.")
    group_id = f"braille-label-{label_id}" if line_index == 0 else f"braille-label-{label_id}-line-{line_index + 1}"
    line_suffix = "" if line_index == 0 else f"-line-{line_index + 1}"
    circles = [
        f'<g id="{group_id}" data-braille-text="{html.escape(text, quote=True)}">'
    ]
    for cell_index, cell in enumerate(_braille_cells(text)):
        if cell is None:
            continue
        cell_x = x_mm + cell_index * cell_pitch_mm
        for dot in cell:
            column, row = _DOT_POSITIONS[dot]
            cx = cell_x + dot_radius_mm + column * dot_pitch_mm
            cy = y_mm + dot_radius_mm + row * dot_pitch_mm
            circles.append(
                f'<circle id="braille-label-{label_id}-cell-{cell_index}{line_suffix}-dot-{dot}" '
                f'cx="{cx:.3f}" cy="{cy:.3f}" r="{dot_radius_mm:.3f}"/>'
            )
    circles.append("</g>")
    return "".join(circles)


def _mask_path(mask, cv2, scale_x: float, scale_y: float) -> str:
    """Trace binary mask contours, preserving holes as even-odd subpaths."""
    import numpy as np

    binary = (np.asarray(mask, dtype=np.uint8) * 255)
    if binary.ndim != 2 or not binary.any():
        return ""
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return ""
    commands = []
    hierarchy = hierarchy[0]
    for index, _contour in enumerate(contours):
        if hierarchy[index][3] != -1:
            continue
        for contour_index in [index, *[
            child for child, row in enumerate(hierarchy) if row[3] == index
        ]]:
            points = cv2.approxPolyDP(contours[contour_index], 1.0, True).reshape(-1, 2)
            if len(points) < 3 or abs(cv2.contourArea(contours[contour_index])) < 8:
                continue
            x0, y0 = points[0]
            commands.append(f"M{x0 * scale_x:.3f},{y0 * scale_y:.3f}")
            commands.extend(f"L{x * scale_x:.3f},{y * scale_y:.3f}" for x, y in points[1:])
            commands.append("Z")
    return " ".join(commands)


def _mask_bbox_mm(mask, scale: float, offset_x: float, offset_y: float, padding_mm: float = 2.0):
    """Return a padded mask bounding box in physical page coordinates."""
    import numpy as np

    if mask is None:
        return None
    ys, xs = np.nonzero(np.asarray(mask, dtype=bool))
    if not len(xs):
        return None
    return (
        offset_x + float(xs.min()) * scale - padding_mm,
        offset_y + float(ys.min()) * scale - padding_mm,
        offset_x + (float(xs.max()) + 1) * scale + padding_mm,
        offset_y + (float(ys.max()) + 1) * scale + padding_mm,
    )


def _svg_from_masks(
    image,
    labels: list[dict[str, Any]],
    masks: list[Any],
    output_config: dict[str, Any] | None = None,
) -> str:
    """Build a physically sized SVG with the seven editable Inkscape layers."""
    output_config = output_config or {}
    page_width = float(output_config.get("page_width_mm", PAGE_WIDTH_MM))
    page_height = float(output_config.get("page_height_mm", PAGE_HEIGHT_MM))
    page_margin_x = float(output_config.get("page_margin_x_mm", output_config.get("page_margin_mm", PAGE_MARGIN_MM)))
    page_margin_y = float(output_config.get("page_margin_y_mm", output_config.get("page_margin_mm", PAGE_MARGIN_MM)))
    device_label = str(output_config.get("device_label", "Swell-form / microcapsule paper"))
    device_description = str(output_config.get("device_description", "Generic swell-paper workflow."))
    index_braille_size = output_config.get("index_braille_size_mm")
    viewplus_braille_standard = output_config.get("viewplus_braille_standard")
    braille_dot_pitch = float(output_config.get("braille_dot_pitch_mm", 2.5))
    braille_dot_radius = float(output_config.get("braille_dot_radius_mm", 0.72))
    braille_cell_pitch = float(output_config.get("braille_cell_pitch_mm", 6.2))
    scale = min(
        (page_width - 2 * page_margin_x) / image.width,
        (page_height - 2 * page_margin_y) / image.height,
    )
    rendered_width = image.width * scale
    rendered_height = image.height * scale
    offset_x = (page_width - rendered_width) / 2
    offset_y = (page_height - rendered_height) / 2

    import cv2
    structural_mask = _structural_line_mask(image, labels, cv2)
    obstacle_boxes = [
        box for box in (
            _mask_bbox_mm(structural_mask, scale, offset_x, offset_y),
            *(_mask_bbox_mm(mask, scale, offset_x, offset_y) for mask in masks),
        )
        if box is not None
    ]
    for label in labels:
        obstacle_boxes.append((
            offset_x + float(label["x"]) * scale - 2,
            offset_y + float(label["y"]) * scale - 2,
            offset_x + float(label["x"] + label["width"]) * scale + 2,
            offset_y + float(label["y"] + label["height"]) * scale + 2,
        ))
        leader = label.get("leader")
        if leader:
            obstacle_boxes.append((
                offset_x + min(float(leader["x1"]), float(leader["x2"])) * scale - 2,
                offset_y + min(float(leader["y1"]), float(leader["y2"])) * scale - 2,
                offset_x + max(float(leader["x1"]), float(leader["x2"])) * scale + 2,
                offset_y + max(float(leader["y1"]), float(leader["y2"])) * scale + 2,
            ))

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (f'<svg xmlns="http://www.w3.org/2000/svg" '
         f'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
         f'xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
         f'width="{page_width}mm" height="{page_height}mm" '
         f'viewBox="0 0 {page_width} {page_height}">'),
        '<title>SlimSAM tactile diagram conversion draft</title>',
        (f'<desc>Output device: {html.escape(device_label)}. {html.escape(device_description)} '
         f'Paper: {page_width} by {page_height} mm. Index braille font selection: '
         f'{html.escape(str(index_braille_size))} mm where applicable. '
         f'ViewPlus Braille standard: {html.escape(str(viewplus_braille_standard))}. '
         'Point-prompted SlimSAM masks and independently extracted structural strokes. '
         'Braille is emitted as explicit vector dots; '
         'expanded print labels and transcription notes belong in the companion document. '
         'Verify UEB transcription, placement, and tactile dimensions before production.</desc>'),
        '<sodipodi:namedview id="namedview1" inkscape:document-units="mm" showgrid="true"/>',
        '<g id="layer-page-guides" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>',
        '<g id="layer-area-textures" inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>',
        '<g id="layer-primary-lines" inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes">',
        f'<g id="structural-lines" fill="none" stroke="#000" stroke-width="0.5" transform="translate({offset_x:.4f} {offset_y:.4f})">',
        f'<path id="structural-linework" d="{_mask_path(structural_mask, cv2, scale, scale)}"/>',
        '</g>',
        f'<g id="diagram-parts" transform="translate({offset_x:.4f} {offset_y:.4f})">',
    ]
    for index, (label, mask) in enumerate(zip(labels, masks), start=1):
        if mask is None:
            continue
        path = _mask_path(mask, cv2, scale, scale)
        if path:
            parts.append(
                f'<g id="part-{index}" data-label="{html.escape(label["text"], quote=True)}">'
                f'<path d="{path}" fill="none" stroke="#000" stroke-width="0.7" fill-rule="evenodd"/>'
                "</g>"
            )
    parts.extend([
        "</g></g>",
        '<g id="layer-lead-lines" inkscape:groupmode="layer" inkscape:label="04_Lead_Lines">',
        f'<g id="leader-lines" fill="none" stroke="#000" stroke-width="0.3" transform="translate({offset_x:.4f} {offset_y:.4f}) scale({scale:.6f})">',
    ])
    for index, label in enumerate(labels, start=1):
        leader = label.get("leader")
        if leader:
            parts.append(
                f'<path id="leader-{index}" d="M{leader["x1"]:.2f},{leader["y1"]:.2f} L{leader["x2"]:.2f},{leader["y2"]:.2f}"/>'
            )
    parts.extend([
        "</g></g>",
        '<g id="layer-point-symbols" inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>',
        '<g id="layer-key-legend" inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>',
        '<g id="layer-ueb-braille-labels" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">',
        '<g id="braille-labels" fill="#000" stroke="none">',
    ])
    occupied_braille: list[tuple[float, float, float, float]] = []
    for index, label in enumerate(labels, start=1):
        text = str(label.get("text", "")).strip()
        if not text:
            continue
        x_mm = max(page_margin_x, float(label["x"]) * scale + offset_x)
        y_mm = max(
            page_margin_y,
            (float(label["y"] + label["height"] + 18) * scale) + offset_y,
        )
        cell_right_extent = braille_dot_pitch + 2 * braille_dot_radius
        max_cells = math.floor(
            (page_width - page_margin_x - x_mm - cell_right_extent) / braille_cell_pitch
        ) + 1
        lines = _wrap_braille_text(text, max_cells)
        line_height = 2 * braille_dot_pitch + 2 * braille_dot_radius + 2.0
        for line_index, line in enumerate(lines):
            line_cells = len(_braille_cells(line))
            line_right = x_mm + max(0, line_cells - 1) * braille_cell_pitch + cell_right_extent
            line_bottom = y_mm + 2 * braille_dot_pitch + 2 * braille_dot_radius
            if line_right > page_width - page_margin_x + 1e-6:
                raise ValueError(f"Braille label {index} exceeds the right page margin after wrapping.")
            while any(
                not (line_right + 2 <= left or x_mm >= right + 2 or
                     line_bottom + 2 <= top or y_mm >= bottom + 2)
                for left, top, right, bottom in (*obstacle_boxes, *occupied_braille)
            ):
                y_mm += line_height
                line_bottom = y_mm + 2 * braille_dot_pitch + 2 * braille_dot_radius
            if y_mm < page_margin_y or line_bottom > page_height - page_margin_y:
                raise ValueError(
                    f"Braille label {index} cannot fit within the page without overlap; "
                    "shorten the label or adjust the page/layout."
                )
            occupied_braille.append((x_mm, y_mm, line_right, line_bottom))
            parts.append(_braille_svg(
                line, x_mm, y_mm, index,
                braille_dot_pitch, braille_dot_radius, braille_cell_pitch, line_index,
            ))
            y_mm += line_height
    parts.extend(["</g></g>", "</svg>"])
    return "".join(parts)


def _manual_prompt_regions(prompts: list[dict[str, Any]], width: int, height: int) -> list[dict[str, Any]]:
    """Validate and group user-authored point/box prompts by semantic region."""
    regions: dict[str, dict[str, Any]] = {}
    for index, prompt in enumerate(prompts):
        if not isinstance(prompt, dict):
            raise ValueError(f"Manual prompt {index + 1} must be an object.")
        name = str(prompt.get("region", "")).strip()
        kind = str(prompt.get("kind", "")).strip().lower()
        if not name:
            raise ValueError(f"Manual prompt {index + 1} needs a region name.")
        region = regions.setdefault(name.casefold(), {
            "text": name, "confidence": 1.0, "x": 0, "y": 0, "width": 0, "height": 0,
            "prompt_points": [], "prompt_labels": [], "prompt_box": None,
        })
        if kind in {"positive", "negative"}:
            try:
                x, y = float(prompt["x"]), float(prompt["y"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Manual {kind} point for {name!r} needs numeric X/Y coordinates.") from exc
            if not math.isfinite(x) or not math.isfinite(y) or not (0 <= x < width and 0 <= y < height):
                raise ValueError(f"Manual {kind} point for {name!r} is outside the {width} × {height} source image.")
            region["prompt_points"].append((x, y))
            region["prompt_labels"].append(1 if kind == "positive" else 0)
        elif kind == "box":
            try:
                x1, y1, x2, y2 = (float(prompt[key]) for key in ("x1", "y1", "x2", "y2"))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Manual box for {name!r} needs numeric X1/Y1/X2/Y2 coordinates.") from exc
            if not all(math.isfinite(v) for v in (x1, y1, x2, y2)):
                raise ValueError(f"Manual box for {name!r} contains non-finite coordinates.")
            if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
                raise ValueError(f"Manual box for {name!r} must be ordered and inside the {width} × {height} source image.")
            if region["prompt_box"] is not None:
                raise ValueError(f"Region {name!r} already has a box prompt; use one box per region.")
            region["prompt_box"] = [x1, y1, x2, y2]
            region.update(x=x1, y=y1, width=x2 - x1, height=y2 - y1)
        else:
            raise ValueError(f"Manual prompt {index + 1} has unsupported kind {kind!r}.")
    for region in regions.values():
        if not region["prompt_points"] and region["prompt_box"] is None:
            raise ValueError(f"Region {region['text']!r} needs at least one positive point or a box.")
        if region["prompt_points"] and not any(region["prompt_labels"]) and region["prompt_box"] is None:
            raise ValueError(f"Region {region['text']!r} has negative points but no positive point or box.")
    return list(regions.values())


def generate_slimsam_svg(
    image_path: Path,
    analysis_report: dict[str, Any],
    reviewed_labels: list[dict[str, Any]] | None = None,
    output_config: dict[str, Any] | None = None,
    manual_prompts: list[dict[str, Any]] | None = None,
    return_details: bool = False,
) -> str | dict[str, Any]:
    """Run label-guided SlimSAM segmentation; called only by the opt-in UI button.

    When return_details is true, return the editable source-pixel masks and
    region metadata alongside the SVG. The default string return preserves the
    existing public API for callers that only need an SVG.
    """
    import cv2
    import numpy as np
    with Image.open(image_path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    if image.width * image.height > 40_000_000:
        raise ValueError("SlimSAM source exceeds the 40-megapixel safety limit.")

    labels = reviewed_labels if reviewed_labels is not None else analysis_report.get("ocr", {}).get("labels", [])
    labels = [
        {
            "text": str(item.get("text", "")).strip(),
            "confidence": float(item.get("confidence", 0)),
            "x": int(item.get("x", 0)),
            "y": int(item.get("y", 0)),
            "width": int(item.get("width", 0)),
            "height": int(item.get("height", 0)),
        }
        for item in labels
        if item.get("accepted", True) and str(item.get("text", "")).strip()
    ]
    labels = _leader_anchors(labels, image, cv2) if labels else []
    manual_regions = _manual_prompt_regions(manual_prompts or [], image.width, image.height)
    for region in manual_regions:
        existing = next((item for item in labels if item["text"].casefold() == region["text"].casefold()), None)
        if existing is None:
            labels.append(region)
        else:
            existing["prompt_points"].extend(region["prompt_points"])
            existing.setdefault("prompt_labels", [1] * (len(existing["prompt_points"]) - len(region["prompt_points"])))
            existing["prompt_labels"].extend(region["prompt_labels"])
            if region["prompt_box"] is not None:
                existing["prompt_box"] = region["prompt_box"]
    if not labels:
        raise ValueError("Add a reviewed OCR label or at least one manual region prompt before running SlimSAM.")

    labels_with_points = [label for label in labels if label.get("prompt_points") or label.get("prompt_box") is not None]
    if not labels_with_points:
        raise ValueError(
            "No reliable foreground prompt points were found. Review OCR/leader geometry; "
            "the conversion will not substitute OCR-box-centre prompts."
        )

    torch_module, processor, model, device = _load_model()

    foreground = np.asarray(image, dtype=np.int16)
    border = np.concatenate((foreground[0], foreground[-1], foreground[:, 0], foreground[:, -1]), axis=0)
    background = np.median(border, axis=0)
    foreground_mask = (np.max(np.abs(foreground - background), axis=2) > 24).astype(np.uint8)
    foreground_mask = cv2.dilate(
        foreground_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    )

    # A single cached model/processor/device is shared by all NiceGUI clients.
    # Serialize inference to avoid concurrent accelerator memory spikes and
    # non-reentrant model/processor calls across independent browser sessions.
    masks = []
    with _INFERENCE_LOCK:
        inputs = processor(images=image, return_tensors="pt")
        pixel_values = inputs["pixel_values"].to(device)
        with torch_module.inference_mode():
            embeddings = model.get_image_embeddings(pixel_values)
        for label in labels:
            points = label.get("prompt_points", [])
            point_labels = label.get("prompt_labels", [1] * len(points))
            box = label.get("prompt_box")
            if not points and box is None:
                masks.append(None)
                continue
            mask, _score = _select_mask(
                torch_module, processor, model, device, image, embeddings, points, point_labels, box
            )
            if mask is not None:
                mask = np.logical_and(mask, foreground_mask.astype(bool))
                mask = _exclude_label_and_leader_pixels(mask, label, cv2)
                if not mask.any():
                    mask = None
            masks.append(mask)

    if not any(mask is not None for mask in masks):
        raise ValueError("SlimSAM returned no usable part masks after area and foreground filtering.")
    svg = _svg_from_masks(image, labels, masks, output_config)
    if return_details:
        return {
            "svg": svg,
            "labels": [dict(label) for label in labels],
            "masks": [None if mask is None else np.asarray(mask, dtype=bool).copy() for mask in masks],
            "image_size": (image.width, image.height),
        }
    return svg


def render_slimsam_masks(
    image_path: Path,
    labels: list[dict[str, Any]],
    masks: list[Any],
    output_config: dict[str, Any] | None = None,
) -> str:
    """Rebuild an editable SVG from reviewed masks without rerunning inference."""
    import numpy as np

    with Image.open(image_path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    if len(labels) != len(masks):
        raise ValueError("Each SlimSAM region must have exactly one mask slot.")
    normalized = []
    for index, mask in enumerate(masks):
        if mask is None:
            normalized.append(None)
            continue
        binary = np.asarray(mask, dtype=bool)
        if binary.shape != (image.height, image.width):
            raise ValueError(f"Mask {index + 1} dimensions do not match the source image.")
        normalized.append(binary)
    if not any(mask is not None and mask.any() for mask in normalized):
        raise ValueError("At least one non-empty mask is required to render the SVG.")
    return _svg_from_masks(image, labels, normalized, output_config)
