"""Local, best-effort figure analysis used to inform SVG generation.

The original upload is never modified. Pillow provides a dependency-light baseline;
OpenCV and Tesseract add richer geometry/OCR when installed.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat

MAX_ANALYSIS_SIDE = 1400
MAX_ANALYSIS_PIXELS = 40_000_000


def group_ocr_words(data: dict[str, Any], *, min_confidence: float = 45) -> list[dict[str, Any]]:
    """Group Tesseract word boxes into text-line labels, as a semantic OCR hint."""
    groups: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
    texts = data.get("text", [])
    for index, raw_text in enumerate(texts):
        text = " ".join(str(raw_text).split())
        try:
            confidence = float(data["conf"][index])
        except (ValueError, TypeError, KeyError, IndexError):
            confidence = -1
        if not text or confidence < min_confidence:
            continue
        key = tuple(
            int(data.get(field, [0] * len(texts))[index])
            for field in ("block_num", "par_num", "line_num")
        )
        groups.setdefault(key, []).append({
            "text": text,
            "confidence": confidence,
            "x": int(data["left"][index]),
            "y": int(data["top"][index]),
            "width": int(data["width"][index]),
            "height": int(data["height"][index]),
        })

    labels = []
    for words in groups.values():
        words.sort(key=lambda word: word["x"])
        left = min(word["x"] for word in words)
        top = min(word["y"] for word in words)
        right = max(word["x"] + word["width"] for word in words)
        bottom = max(word["y"] + word["height"] for word in words)
        labels.append({
            "text": " ".join(word["text"] for word in words)[:240],
            "confidence": round(sum(word["confidence"] for word in words) / len(words), 1),
            "x": left, "y": top, "width": right - left, "height": bottom - top,
        })
    labels.sort(key=lambda label: (label["y"], label["x"]))
    return labels[:100]


def analyze_figure(source_path: Path, output_dir: Path) -> dict[str, Any]:
    """Analyze a raster locally and return JSON-safe findings plus artifact paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    if source_path.suffix.lower() == ".svg":
        return {
            "status": "skipped",
            "source_type": "svg",
            "message": "Vector source retained as text; raster computer-vision analysis is not run.",
            "normalized_path": None,
            "preview_path": None,
            "report": {"source_type": "svg", "analysis": "not_applicable"},
        }

    with Image.open(source_path) as opened:
        if opened.width * opened.height > MAX_ANALYSIS_PIXELS:
            raise ValueError(
                f"Image dimensions ({opened.width:,} × {opened.height:,}) exceed the "
                f"{MAX_ANALYSIS_PIXELS:,}-pixel local-analysis safety limit."
            )
        image = ImageOps.exif_transpose(opened).copy()
        original_size = image.size
        image.thumbnail((MAX_ANALYSIS_SIDE, MAX_ANALYSIS_SIDE), Image.Resampling.LANCZOS)
        if image.mode in ("RGBA", "LA") or "transparency" in image.info:
            rgba = image.convert("RGBA")
            background = Image.new("RGBA", rgba.size, "white")
            background.alpha_composite(rgba)
            normalized = background.convert("RGB")
        else:
            normalized = image.convert("RGB")

    normalized_path = output_dir / "analysis-normalized.png"
    preview_path = output_dir / "analysis-edges.png"
    normalized.save(normalized_path, format="PNG", optimize=True)
    gray = ImageOps.grayscale(normalized)
    edge_image = gray.filter(ImageFilter.FIND_EDGES)
    stats = ImageStat.Stat(gray)
    edge_histogram = edge_image.histogram()
    edge_pixels = sum(edge_histogram[48:])
    pixel_count = gray.width * gray.height

    report: dict[str, Any] = {
        "source_type": "raster",
        "original_dimensions": {"width": original_size[0], "height": original_size[1]},
        "analysis_dimensions": {"width": gray.width, "height": gray.height},
        "normalization": {
            "orientation_corrected": True,
            "alpha_composited_on": "white",
            "max_side": MAX_ANALYSIS_SIDE,
        },
        "image_statistics": {
            "grayscale_mean": round(stats.mean[0], 2),
            "grayscale_standard_deviation": round(stats.stddev[0], 2),
            "edge_pixel_fraction": round(edge_pixels / max(pixel_count, 1), 4),
        },
        "computer_vision": {"status": "pillow_baseline"},
        "ocr": {"status": "not_attempted", "labels": []},
        "limitations": [
            "Detected edges and regions are geometric hints, not semantic object boundaries.",
            "OCR labels may be incomplete or incorrect and must be checked against the original.",
            "This report is not a tactile-readability or BANA compliance assessment.",
        ],
    }

    # Optional OpenCV stage: line segments and large connected contours provide
    # geometric hints similar to the analysis stages in TactiDiagram.
    try:
        import cv2
        import numpy as np

        pixels = np.asarray(gray)
        edges = cv2.Canny(pixels, 60, 160)
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180, threshold=35,
            minLineLength=max(18, min(gray.size) // 80), maxLineGap=10,
        )
        contours, _ = cv2.findContours(
            cv2.threshold(pixels, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1],
            cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
        )
        contour_rows = []
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:80]:
            x, y, width, height = cv2.boundingRect(contour)
            area = float(cv2.contourArea(contour))
            if area >= max(12, pixel_count * 0.00002):
                contour_rows.append({
                    "x": int(x), "y": int(y), "width": int(width),
                    "height": int(height), "area": round(area, 1),
                })
        line_rows = []
        if lines is not None:
            for line in lines[:80]:
                x1, y1, x2, y2 = (int(value) for value in line[0])
                line_rows.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2})
        report["computer_vision"] = {
            "status": "opencv_available",
            "canny_edge_pixels": int(cv2.countNonZero(edges)),
            "line_segments": line_rows,
            "contours": contour_rows,
            "truncated": len(contours) > 80,
        }
        edge_image = Image.fromarray(edges)
    except ImportError:
        report["computer_vision"]["message"] = (
            "Install the optional vision extra to enable OpenCV line and contour analysis."
        )

    # OCR is deliberately deferred. The default path must never invoke Tesseract.
    report["ocr"] = {
        "status": "deferred_by_policy",
        "labels": [],
        "message": "OCR was not attempted. Use the explicit last-resort OCR action only if visual and geometric analysis are insufficient.",
    }

    # The preview is deliberately an analysis aid, not a replacement for the source.
    preview_image = edge_image.convert("RGB")
    draw = ImageDraw.Draw(preview_image)
    preview_image.save(preview_path, format="PNG", optimize=True)
    report_path = output_dir / "figure-analysis.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "status": "complete",
        "source_type": "raster",
        "normalized_path": normalized_path,
        "preview_path": preview_path,
        "report_path": report_path,
        "report": report,
    }


def run_ocr_fallback(normalized_path: Path, preview_path: Path) -> dict[str, Any]:
    """Run Tesseract only after an explicit last-resort user request."""
    try:
        import pytesseract
        from pytesseract import Output
    except ImportError:
        return {
            "status": "not_installed", "labels": [],
            "message": "The Python Tesseract wrapper is not installed. OCR fallback was not run.",
        }
    try:
        with Image.open(normalized_path) as image:
            data = pytesseract.image_to_data(
                image.convert("L"), output_type=Output.DICT, config="--psm 11"
            )
        labels = group_ocr_words(data)
        result = {
            "status": "complete", "engine": "tesseract", "labels": labels,
            "truncated": len(labels) >= 100,
            "grouping": "Tesseract block/paragraph/line groups; word boxes merged into text-line labels",
            "message": "Last-resort OCR completed. Verify every candidate against the original.",
        }
        if preview_path.is_file():
            with Image.open(preview_path) as opened:
                preview = opened.convert("RGB")
            draw = ImageDraw.Draw(preview)
            for label in labels:
                x, y = label["x"], label["y"]
                draw.rectangle((x, y, x + label["width"], y + label["height"]), outline="#d20f39", width=2)
            preview.save(preview_path, format="PNG", optimize=True)
        return result
    except Exception as exc:
        return {
            "status": "unavailable", "labels": [],
            "message": f"OCR fallback failed: {type(exc).__name__}",
        }
