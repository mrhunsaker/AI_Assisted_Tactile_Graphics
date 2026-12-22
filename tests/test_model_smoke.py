"""Explicit opt-in smoke tests for the real local model checkpoints.

Run with TACTILE_RUN_MODEL_SMOKE=1 after installing both optional extras.
These tests download model code/weights and are intentionally excluded from CI.
"""
from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("TACTILE_RUN_MODEL_SMOKE") != "1",
    reason="Set TACTILE_RUN_MODEL_SMOKE=1 to download and run optional model checkpoints.",
)


def test_slimsAM_checkpoint_loads_and_runs_prompted_inference(tmp_path):
    import torch
    from PIL import Image, ImageDraw

    from app.slimsam import _load_model

    torch_module, processor, model, device = _load_model()
    image = Image.new("RGB", (256, 256), "white")
    ImageDraw.Draw(image).rectangle((72, 72, 184, 184), fill="black")
    prompt = processor(
        images=image,
        input_points=[[[128.0, 128.0]]],
        input_labels=[[[1]]],
        return_tensors="pt",
    )
    with torch_module.inference_mode():
        embedding = model.get_image_embeddings(prompt["pixel_values"].to(device))
        output = model(
            image_embeddings=embedding,
            input_points=prompt["input_points"].to(device),
            input_labels=prompt["input_labels"].to(device),
            multimask_output=True,
        )
    assert output.pred_masks is not None
    assert output.iou_scores is not None
    assert torch.isfinite(output.iou_scores).all()


def test_florence2_checkpoint_runs_local_region_captioning(tmp_path):
    from PIL import Image, ImageDraw

    from app.semantic import analyze_semantics

    source = tmp_path / "semantic-smoke.png"
    image = Image.new("RGB", (384, 256), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 30, 160, 220), outline="black", width=5)
    draw.ellipse((210, 55, 345, 190), outline="black", width=5)
    image.save(source)

    result = analyze_semantics(source)
    assert result["status"] in {"complete", "no_regions_detected"}, result.get("message")
    assert result["model"] == "microsoft/Florence-2-base-ft"
    assert result["review_required"] is True
