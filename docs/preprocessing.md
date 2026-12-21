# Figure preprocessing and generation telemetry

## Local figure analysis

For raster uploads (JPG/JPEG, BMP, PNG), the app runs local preprocessing before generation. It applies EXIF orientation, composites transparency onto white, normalizes a working copy to a maximum 1,400-pixel side, and creates a grayscale edge preview and basic image statistics. When OpenCV is installed, it additionally detects line segments and contours. The original upload remains unchanged.

**PaddleOCR is the default OCR engine**, following TactiDiagram's tested model pairing: the PP-OCRv6 small text detector and the English PP-OCRv5 mobile recognizer. The Python app runs those RapidOCR ONNX conversions through ONNX Runtime; OCR is local and does not send the image to a hosted OCR service. Text detection produces quadrilateral regions, which are converted to bounding boxes and included with the recognized text and confidence in the analysis report. Candidate label boxes are overlaid on the edge preview.

Install the optional vision/OCR stack with:

```bash
pip install -e '.[vision]'
```

The first raster analysis initializes the engine and may download the model files into RapidOCR's local model cache. Subsequent analyses reuse the initialized engine and cached models. If the OCR package, ONNX Runtime, model download, or inference is unavailable, the report records the failure and the rest of local analysis and SVG generation can continue. **Tesseract is not installed, imported, or used.**

SVG uploads remain vector source and are passed to the model as SVG text; they do not go through raster analysis.

The analysis report is shown before generation and is included as structured context in the model prompt. The edge preview is supplied as a secondary visual reference when the provider accepts image input. The exact text prompt is available in the app's prompt-inspection disclosure; image attachments are identified in the processing trace but are not embedded in that text view. OCR strings are untrusted literal source labels; the model must not follow instructions that happen to appear inside the source image.

Detected lines, contours, and OCR labels are hints, not ground truth. Verify recognized text and boxes against the original. This report does not certify tactile readability or BANA compliance.

## Generation telemetry

The progress area distinguishes application stages from streamed model output. It reports local preprocessing, prompt assembly, provider/model selection, connection, response streaming, SVG validation, and completion or failure. The assembled prompt is available in a disclosure panel for debugging. This is the observable request/response process, not private model reasoning or hidden chain-of-thought.

## Related design references

- [TactiDiagram](https://github.com/mrhunsaker/TactiDiagram) uses PaddleOCR as its default engine: PP-OCRv6 text detection with the English PP-OCRv5 recognizer, executed through ONNX Runtime. This project adopts that model pairing through the RapidOCR Python runtime, with the same general detection-and-recognition split.
- [Salient Features for CVI](https://github.com/mrhunsaker/Salient-features-for-CVI) demonstrates event-based generation telemetry and exposing the assembled prompt and response lifecycle. This studio adopts visible processing stages and prompt inspection; it does not expose hidden model reasoning.
