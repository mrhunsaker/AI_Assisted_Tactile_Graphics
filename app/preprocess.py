"""Local, best-effort figure analysis used to inform SVG generation.

The original upload is never modified. Pillow provides the baseline, OpenCV adds
geometric analysis, and RapidOCR runs TactiDiagram's PaddleOCR model family locally.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat

MAX_ANALYSIS_SIDE = 1400
MAX_ANALYSIS_PIXELS = 40_000_000


_PADDLE_ENGINE = None
_PADDLE_ENGINE_LOCK = threading.Lock()


def _get_paddle_engine():
    """Create TactiDiagram-compatible PaddleOCR ONNX inference once per process."""
    global _PADDLE_ENGINE
    if _PADDLE_ENGINE is None:
        with _PADDLE_ENGINE_LOCK:
            if _PADDLE_ENGINE is None:
                from rapidocr import RapidOCR

                _PADDLE_ENGINE = RapidOCR(params={
                    "Global.text_score": 0.5,
                    "Global.use_det": True,
                    "Global.use_cls": False,
                    "Global.use_rec": True,
                    "Det.engine_type": "onnxruntime",
                    "Det.lang_type": "ch",
                    "Det.model_type": "small",
                    "Det.ocr_version": "PP-OCRv6",
                    "Det.limit_side_len": 736,
                    "Det.limit_type": "min",
                    "Det.thresh": 0.3,
                    "Det.box_thresh": 0.5,
                    "Det.unclip_ratio": 1.6,
                    "Rec.engine_type": "onnxruntime",
                    "Rec.lang_type": "en",
                    "Rec.model_type": "mobile",
                    "Rec.ocr_version": "PP-OCRv5",
                    "Rec.rec_img_shape": [3, 48, 320],
                    "Rec.rec_batch_num": 6,
                })
    return _PADDLE_ENGINE


def _paddle_labels(boxes, texts, scores) -> list[dict[str, Any]]:
    """Convert RapidOCR quadrilateral line detections to stable JSON label records."""
    labels = []
    if boxes is None or texts is None or scores is None:
        return labels
    for box, raw_text, raw_score in zip(boxes, texts, scores):
        text = " ".join(str(raw_text).split())
        if not text:
            continue
        points = [(float(point[0]), float(point[1])) for point in box]
        left = max(0, int(round(min(point[0] for point in points))))
        top = max(0, int(round(min(point[1] for point in points))))
        right = int(round(max(point[0] for point in points)))
        bottom = int(round(max(point[1] for point in points)))
        confidence = float(raw_score) * 100
        labels.append({
            "text": text[:240],
            "confidence": round(confidence, 1),
            "x": left, "y": top,
            "width": max(0, right - left), "height": max(0, bottom - top),
            "quad": [[round(x, 1), round(y, 1)] for x, y in points],
        })
    labels.sort(key=lambda label: (label["y"], label["x"]))
    return labels[:100]


def run_paddle_ocr(normalized_path: Path) -> dict[str, Any]:
    """Run the same PaddleOCR detector/English recognizer family used by TactiDiagram."""
    try:
        engine = _get_paddle_engine()
        result = engine(str(normalized_path))
        labels = _paddle_labels(
            getattr(result, "boxes", None),
            getattr(result, "txts", None),
            getattr(result, "scores", None),
        )
        return {
            "status": "complete" if labels else "no_text_detected",
            "engine": "PaddleOCR via RapidOCR ONNX Runtime",
            "detector": "PP-OCRv6_det_small",
            "recognizer": "en_PP-OCRv5_rec_mobile",
            "labels": labels,
            "truncated": len(labels) >= 100,
            "message": (
                "PaddleOCR labels detected; verify text and geometry against the original."
                if labels else "PaddleOCR ran successfully but detected no text labels."
            ),
        }
    except ImportError as exc:
        return {
            "status": "not_installed", "engine": "PaddleOCR",
            "labels": [],
            "message": f"Install the optional vision extra to enable PaddleOCR: {exc.name}.",
        }
    except Exception as exc:
        return {
            "status": "unavailable", "engine": "PaddleOCR",
            "labels": [],
            "message": f"PaddleOCR could not complete: {type(exc).__name__}: {exc}",
        }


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
        "ocr": {"status": "pending", "labels": []},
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

    # PaddleOCR is the default local OCR engine, matching TactiDiagram's
    # PP-OCRv6 detector + English PP-OCRv5 recognizer ONNX models.
    report["ocr"] = run_paddle_ocr(normalized_path)

    # The preview is deliberately an analysis aid, not a replacement for the source.
    preview_image = edge_image.convert("RGB")
    draw = ImageDraw.Draw(preview_image)
    for label in report["ocr"].get("labels", []):
        x, y = label["x"], label["y"]
        draw.rectangle(
            (x, y, x + label["width"], y + label["height"]),
            outline="#d20f39", width=2,
        )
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
