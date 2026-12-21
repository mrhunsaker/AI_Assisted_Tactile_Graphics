# Figure preprocessing and generation telemetry

## Local figure analysis

For raster uploads (JPG/JPEG, BMP, PNG), the app runs local preprocessing before generation. It applies EXIF orientation, composites transparency onto white, normalizes a working copy to a maximum 1,400-pixel side, and creates a grayscale edge preview and basic image statistics. When OpenCV is installed, it additionally detects line segments and contours. The original upload remains unchanged.

**PaddleOCR is the default OCR engine**, following TactiDiagram's tested model pairing: the PP-OCRv6 small text detector and the English PP-OCRv5 mobile recognizer. The Python app runs those RapidOCR ONNX conversions through ONNX Runtime; OCR is local and does not send the image to a hosted OCR service. Text detection produces quadrilateral regions, which are converted to bounding boxes and included with recognized text and confidence in the analysis report. Candidate label boxes are overlaid on the edge preview.

Install the local computer-vision and OCR stack with:

```bash
pip install -e '.[vision]'
```

The first raster analysis initializes the engine and may download the model files into RapidOCR's local model cache. Subsequent analyses reuse the initialized engine and cached models. If the OCR package, ONNX Runtime, model download, or inference is unavailable, the report records the failure and the rest of local analysis and SVG generation can continue. **Tesseract is not installed, imported, or used.**

SVG uploads remain vector source and are passed to the model as SVG text; they do not go through raster analysis. Uploaded and generated SVGs are rejected if they contain script/foreign-content elements, event-handler attributes, executable URLs, or external resource references.

The analysis report is shown before generation and is included as structured context in the model prompt. The edge preview is supplied as a secondary visual reference when the provider accepts image input. Raster uploads are converted into a bounded, EXIF-corrected JPEG derivative (maximum 2,048-pixel side and 4 MB) for provider submission; the original remains unchanged on disk. Set LLM_SUPPORTS_VISION=false for a text-only model. The exact text prompt is available in the app's prompt-inspection disclosure; image attachments are identified in the processing trace but are not embedded in that text view. OCR strings are untrusted literal source labels; the model must not follow instructions that happen to appear inside the source image.

Detected lines, contours, and OCR labels are hints, not ground truth. Verify recognized text and boxes against the original. The interface allows each OCR candidate's text to be corrected and its inclusion toggled; only accepted, non-empty labels are sent as OCR context. This is a review gate, not automatic ground truth. This report does not certify tactile readability or BANA compliance.

## Generation telemetry

The progress area distinguishes application stages from streamed model output. It reports local preprocessing, prompt assembly, provider/model selection, connection, response streaming, SVG validation, and completion or failure. The assembled prompt is available in a disclosure panel for debugging. This is the observable request/response process, not private model reasoning or hidden chain-of-thought.

## Related design references

- [TactiDiagram](https://github.com/mrhunsaker/TactiDiagram) uses PaddleOCR as its default engine: PP-OCRv6 text detection with the English PP-OCRv5 recognizer, executed through ONNX Runtime. This project adopts that model pairing through the RapidOCR Python runtime.
- [Salient Features for CVI](https://github.com/mrhunsaker/Salient-features-for-CVI) demonstrates event-based generation telemetry and exposing the assembled prompt and response lifecycle. This studio adopts visible processing stages and prompt inspection; it does not expose hidden model reasoning.

## OCR review and companion worksheet

OCR candidates are presented for human correction and inclusion/exclusion before generation. The reviewed label list is explicitly marked in the model context. After a successful SVG generation, the app can export a companion transcription worksheet with the reviewed source labels, confidence estimates, source-image coordinates, and production checklist. The worksheet intentionally leaves UEB, Braille ASCII, and expanded text fields for a qualified transcriber; it is **not emboss-ready** and does not invent braille transcription. Geometry editing and automatic UEB/Braille ASCII generation remain future work.

## SVG active-content policy

The app parses SVG with defusedxml and rejects active elements (script, foreignObject, embedded browsing/media elements), event-handler attributes, executable URLs, and external resource references before accepting uploads or generated output. This is a conservative safety gate, not a full SVG sanitizer or guarantee against every renderer-specific issue.

## Reproducible OCR benchmark

Create a JSON manifest alongside a set of representative raster images:

```json
[
  {"image": "sample-01.png", "expected_text": ["North Ridge", "12 km"]},
  {"image": "sample-02.jpg", "expected_text": ["River", "West"]}
]
```

Run `python -m app.ocr_benchmark --manifest path/to/manifest.json` after installing the vision extra. The report includes per-image and aggregate case-insensitive word-set precision, recall, and F1. This is a lightweight text-recognition benchmark, not a localization metric; a representative labelled corpus and human verification are necessary before interpreting model quality.
