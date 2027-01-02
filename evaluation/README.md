# Quality evaluation dataset

This is a versioned, redistributable baseline for repeatable quality checks. Dataset `synthetic-tactile-ocr` v1.0.0 is CC0-1.0 and contains only synthetic, non-student content. Images are generated deterministically by `generate_fixtures.py`; generated PNGs are intentionally not committed.

## Run OCR benchmark

```bash
uv sync --extra vision
uv run python evaluation/generate_fixtures.py
uv run python -m app.ocr_benchmark --manifest evaluation/manifest.json
```

The benchmark reports aggregate token precision/recall/F1 plus character and word error rates. It requires the optional local RapidOCR/ONNX dependencies and does not send images to an LLM provider. The first RapidOCR model initialization may download model assets; it runs OCR locally after installation.

## Metrics and interpretation

- **OCR:** token precision/recall/F1, character error rate (CER), and word error rate (WER). Text scores do not measure bounding-box localization or semantic correctness.
- **Segmentation:** pixel intersection-over-union (IoU) and Dice score against a manually curated binary reference mask. Ground-truth masks must match the prediction dimensions.
- **Braille:** exact Unicode cell-sequence match and cell accuracy against a qualified, independently proofread expected sequence. Do not score a machine translation against itself.
- **SVG:** structural validation status, error count, and warning count from the existing validator. A clean structural report is not tactile usability or BANA certification.
- **Tactile usability:** human evaluation rubric is required; it is not inferred from OCR, segmentation, or SVG metrics.

## Human tactile-review rubric

Record reviewer ID as a non-identifying role/code, figure fixture ID, device and swell-paper settings, and ratings from 1 (unusable) to 5 (excellent) for: feature discrimination, spacing/clearance, label association, reading order, Braille readability, and overall interpretability. Include free-text observations only when they contain no student or other personal information. Use at least two independent tactile reviewers where practical, report per-criterion distributions and inter-rater agreement, and retain physical proofing notes locally.

Do not place student records, identifiable student work, or FERPA-protected material in this dataset, issue reports, CI artifacts, or public benchmark outputs. Use synthetic or appropriately licensed public fixtures only.

## Reproducibility

Record the dataset version, Python and dependency lock revisions, OCR model version, hardware/backend, command, and timestamp with every published report. Keep hardware/model-dependent results separate from ordinary CPU CI. Do not interpret a benchmark score as proof of standards compliance or accessibility.
