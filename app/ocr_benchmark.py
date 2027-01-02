"""Evaluate PaddleOCR text recognition against a labelled image manifest."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from app.preprocess import run_paddle_ocr
from app.quality_metrics import character_error_rate, word_error_rate


def score_ocr_text(expected_text: str, predicted_text: str) -> dict[str, Any]:
    """Return word-set precision/recall/F1; punctuation and case are normalized."""
    def tokenize(value: str) -> set[str]:
        return set(re.findall(r"\w+", value.casefold(), flags=re.UNICODE))

    expected = tokenize(expected_text)
    predicted = tokenize(predicted_text)
    true_positive = len(expected & predicted)
    precision = true_positive / len(predicted) if predicted else 0.0
    recall = true_positive / len(expected) if expected else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "expected_tokens": len(expected),
        "predicted_tokens": len(predicted),
        "matched_tokens": true_positive,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def benchmark_manifest(manifest_path: Path) -> dict[str, Any]:
    """Run local PaddleOCR on every manifest image and aggregate word-set metrics."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    metadata = {}
    if isinstance(manifest, dict):
        metadata = {key: manifest.get(key) for key in ("dataset", "version", "license")}
        entries = manifest.get("samples")
    else:
        entries = manifest
    if not isinstance(entries, list):
        raise TypeError("Benchmark manifest must be a JSON array or an object with a samples array.")
    results = []
    totals = {"expected_tokens": 0, "predicted_tokens": 0, "matched_tokens": 0}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("image"), str):
            raise ValueError("Each benchmark sample must name an image path.")
        image_path = (manifest_path.parent / entry["image"]).resolve()
        if not image_path.is_relative_to(manifest_path.parent.resolve()) or not image_path.is_file():
            raise ValueError("Benchmark image path must exist beneath the manifest directory.")
        expected_labels = entry.get("expected_text", [])
        if not isinstance(expected_labels, list) or any(not isinstance(value, str) for value in expected_labels):
            raise ValueError("Benchmark expected_text must be an array of strings.")
        expected = " ".join(expected_labels)
        ocr = run_paddle_ocr(image_path)
        predicted = " ".join(label["text"] for label in ocr.get("labels", []))
        metrics = score_ocr_text(expected, predicted)
        metrics['cer'] = character_error_rate(expected, predicted)
        metrics['wer'] = word_error_rate(expected, predicted)
        for key in totals:
            totals[key] += metrics[key]
        results.append({"image": entry["image"], "ocr_status": ocr.get("status"), "metrics": metrics})
    precision = totals["matched_tokens"] / totals["predicted_tokens"] if totals["predicted_tokens"] else 0.0
    recall = totals["matched_tokens"] / totals["expected_tokens"] if totals["expected_tokens"] else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "dataset": metadata,
        "engine": "RapidOCR / ONNX Runtime (PP-OCRv6 detector + English PP-OCRv5 recognizer)",
        "metric": "case-insensitive token precision/recall/F1 plus per-fixture character and word error rates; no localization score",
        "aggregate": {**totals, "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4), "mean_cer": round(sum(sample["metrics"]["cer"] for sample in results) / len(results), 4) if results else 0.0, "mean_wer": round(sum(sample["metrics"]["wer"] for sample in results) / len(results), 4) if results else 0.0},
        "samples": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path, help="JSON array of image and expected_text records.")
    args = parser.parse_args()
    print(json.dumps(benchmark_manifest(args.manifest), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
