# Quality evaluation

The repository includes a versioned synthetic OCR fixture set and deterministic scoring functions. The data contains no student records or identifiable source figures.

## Run the OCR benchmark

```bash
uv sync --extra vision
uv run python evaluation/generate_fixtures.py
uv run python -m app.ocr_benchmark --manifest evaluation/manifest.json
```

Generated PNG fixtures are written to `evaluation/generated/` and are not committed. The manifest is versioned and records the dataset version and CC0-1.0 license. OCR inference is local; this benchmark does not call the configured LLM provider.

## Implemented metrics

| Quality dimension | Metric | Interpretation / limitation |
|---|---|---|
| OCR text | Token precision, recall and F1; character error rate (CER); word error rate (WER) | Does not measure box localization, semantic correctness or tactile usefulness. |
| Segmentation | Pixel IoU and Dice | Requires same-sized, manually labelled reference masks. |
| Braille | Exact Unicode sequence match and cell accuracy | Expected sequence must be independently proofread; translation output is not its own ground truth. |
| SVG | Structural validity, error count and warning count | A clean validator report is not certification or proof of tactile usability. |
| Tactile usability | Human review rubric | Requires physical output and qualified tactile reviewers. |

## Human tactile-review protocol

Rate each criterion from 1 (unusable) to 5 (excellent): feature discrimination, spacing and clearance, label association, reading order, Braille readability, and overall interpretability. Record the fixture ID, device and swell-paper settings, and non-identifying reviewer role/code. Use two independent tactile reviewers where practical and report distributions and inter-rater agreement. Retain proofing notes locally and exclude student or other personal information.

## Reproducibility and release gates

Record dataset version, dependency-lock revision, OCR/model revision, hardware/backend, command and timestamp. Separate ordinary CPU checks from optional hardware/model smoke tests. Future CI gates should compare metric baselines with documented tolerances; do not make OCR, segmentation or SVG metric regressions block CI until the fixture set and baseline are stable. Never treat aggregate scores as proof of BANA compliance, UEB correctness, or accessibility.
