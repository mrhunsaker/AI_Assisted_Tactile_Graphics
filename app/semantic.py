"""Optional local Florence-2 dense-region captioning for human review.

The model is loaded lazily only after an explicit UI action. Results are
unverified suggestions and never become braille labels automatically.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PIL import Image

from app.torch_device import select_torch_device

MODEL_ID = "microsoft/Florence-2-base-ft"
MODEL_REVISION = "f6c1a25888ffc1d945ee8a1a77ac833c7303d46e"
TASK = "<DENSE_REGION_CAPTION>"
_MAX_REGIONS = 100

_MODEL = None
_PROCESSOR = None
_MODEL_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()


def _load_model():
    """Load Florence-2 once per process; importing this module loads no weights."""
    global _MODEL, _PROCESSOR
    if _MODEL is None or _PROCESSOR is None:
        with _MODEL_LOCK:
            if _MODEL is None or _PROCESSOR is None:
                from unittest.mock import patch

                import torch
                from transformers import AutoModelForCausalLM, AutoProcessor
                from transformers.dynamic_module_utils import get_imports

                def without_optional_flash_attention(filename):
                    imports = get_imports(filename)
                    if str(filename).endswith("modeling_florence2.py") and "flash_attn" in imports:
                        imports.remove("flash_attn")
                    return imports

                # Florence-2 model metadata has historically declared flash-attn as
                # mandatory even for CPU inference. Use PyTorch SDPA instead.
                with patch("transformers.dynamic_module_utils.get_imports", without_optional_flash_attention):
                    model = AutoModelForCausalLM.from_pretrained(
                        MODEL_ID,
                        revision=MODEL_REVISION,
                        trust_remote_code=True,
                        torch_dtype=torch.float32,
                        attn_implementation="sdpa",
                    )
                    processor = AutoProcessor.from_pretrained(
                        MODEL_ID, revision=MODEL_REVISION, trust_remote_code=True
                    )
                device = select_torch_device(torch)
                model.to(device)
                model.eval()
                _PROCESSOR, _MODEL = processor, model
    return _PROCESSOR, _MODEL


def _normalize_regions(payload: Any, width: int, height: int) -> list[dict[str, Any]]:
    """Convert Florence labels and boxes to bounded pixel-coordinate records."""
    if not isinstance(payload, dict):
        return []
    labels = payload.get("labels") or []
    boxes = payload.get("bboxes") or []
    regions = []
    for label, box in zip(labels, boxes):
        if len(regions) >= _MAX_REGIONS:
            break
        if label is None or not isinstance(box, (list, tuple)) or len(box) != 4:
            continue
        try:
            x1, y1, x2, y2 = (float(value) for value in box)
        except (TypeError, ValueError):
            continue
        x1, x2 = sorted((max(0.0, min(float(width), x1)), max(0.0, min(float(width), x2))))
        y1, y2 = sorted((max(0.0, min(float(height), y1)), max(0.0, min(float(height), y2))))
        if x2 <= x1 or y2 <= y1:
            continue
        description = " ".join(str(label).split())[:500]
        if not description:
            continue
        regions.append({
            "id": f"region-{len(regions) + 1}",
            "description": description,
            "bbox": {
                "x": round(x1, 1), "y": round(y1, 1),
                "width": round(x2 - x1, 1), "height": round(y2 - y1, 1),
            },
            "review_status": "unverified",
            "ocr_overlap_hints": [],
        })
    return regions


def _add_ocr_overlap_hints(regions: list[dict[str, Any]], labels: list[dict[str, Any]]) -> None:
    """Attach non-authoritative geometric overlaps; never infer semantic identity."""
    for region in regions:
        box = region["bbox"]
        rx1, ry1 = box["x"], box["y"]
        rx2, ry2 = rx1 + box["width"], ry1 + box["height"]
        for label in labels:
            try:
                lx1, ly1 = float(label["x"]), float(label["y"])
                lx2 = lx1 + float(label["width"])
                ly2 = ly1 + float(label["height"])
            except (KeyError, TypeError, ValueError):
                continue
            ix = max(0.0, min(rx2, lx2) - max(rx1, lx1))
            iy = max(0.0, min(ry2, ly2) - max(ry1, ly1))
            intersection = ix * iy
            label_area = max(0.0, lx2 - lx1) * max(0.0, ly2 - ly1)
            region_area = box["width"] * box["height"]
            center_inside = rx1 <= (lx1 + lx2) / 2 <= rx2 and ry1 <= (ly1 + ly2) / 2 <= ry2
            overlap = intersection / max(min(label_area, region_area), 1.0)
            if center_inside or overlap >= 0.15:
                region["ocr_overlap_hints"].append({
                    "text": str(label.get("text", ""))[:240],
                    "basis": "geometric overlap only; not a confirmed label-to-region relationship",
                })


def analyze_semantics(image_path: Path, ocr_labels: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run local Florence-2 dense-region captioning on the normalized raster."""
    try:
        processor, model = _load_model()
        import torch

        with Image.open(image_path) as opened:
            image = opened.convert("RGB")
        inputs = processor(text=TASK, images=image, return_tensors="pt")
        device = model.device
        with _INFERENCE_LOCK, torch.inference_mode():
            generated = model.generate(
                input_ids=inputs["input_ids"].to(device),
                pixel_values=inputs["pixel_values"].to(device),
                max_new_tokens=1024,
                num_beams=3,
                do_sample=False,
            )
        decoded = processor.batch_decode(generated, skip_special_tokens=False)[0]
        parsed = processor.post_process_generation(
            decoded, task=TASK, image_size=(image.width, image.height)
        )
        regions = _normalize_regions(parsed.get(TASK), image.width, image.height)
        _add_ocr_overlap_hints(regions, ocr_labels or [])
        return {
            "status": "complete" if regions else "no_regions_detected",
            "engine": "Florence-2 Base FT via Transformers",
            "model": MODEL_ID,
            "task": TASK,
            "image_dimensions": {"width": image.width, "height": image.height},
            "regions": regions,
            "review_required": True,
            "message": (
                "Region descriptions are unverified model suggestions. OCR overlap hints are geometric only."
                if regions else "Florence-2 completed but returned no usable region descriptions."
            ),
        }
    except ImportError as exc:
        return {
            "status": "not_installed", "engine": "Florence-2", "regions": [],
            "review_required": True,
            "message": f"Install the semantic extra and a PyTorch backend (`uv sync --extra semantic --extra rocm` for AMD ROCm or `uv sync --extra semantic --extra cpu` for CPU): {exc.name}.",
        }
    except Exception as exc:
        return {
            "status": "unavailable", "engine": "Florence-2", "regions": [],
            "review_required": True,
            "message": f"Local semantic analysis failed: {type(exc).__name__}: {exc}",
        }


def reset_model_for_tests() -> None:
    """Reset lazy globals for isolated tests."""
    global _MODEL, _PROCESSOR
    with _MODEL_LOCK:
        _MODEL = None
        _PROCESSOR = None
