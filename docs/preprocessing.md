# Figure preprocessing and generation telemetry

## Local figure analysis

For raster uploads (JPG/JPEG, BMP, PNG), the app runs a local preprocessing pass before generation. It applies EXIF orientation, composites transparency onto white, normalizes a working copy to a maximum 1,400-pixel side, and creates a grayscale edge preview and basic image statistics. The original upload remains unchanged.

Optional computer-vision and OCR stages can add line segments, contours, and candidate text boxes:

```bash
pip install -e '.[vision]'
```

The optional vision extra installs OpenCV and the Python Tesseract wrapper. The Tesseract executable must also be installed separately and available on PATH. If either optional tool is unavailable, the baseline Pillow analysis still runs and the report records which stages were skipped. SVG uploads remain vector source and are passed to the model as SVG text; they do not go through raster analysis.

The analysis report is shown before generation and is included as structured context in the model prompt. The edge preview is supplied as a secondary visual reference when the provider accepts image input. The exact text prompt is available in the app's prompt-inspection disclosure; image attachments are identified in the processing trace but are not embedded in that text view. OCR strings are explicitly marked as untrusted literal labels; the model must not follow instructions that happen to appear inside the source image.

Detected lines, contours, and OCR labels are hints, not ground truth. Review the report against the original. It does not certify tactile readability or BANA compliance.

## Generation telemetry

The progress area distinguishes application stages from streamed model output. It reports local preprocessing, prompt assembly, provider/model selection, connection, response streaming, SVG validation, and completion or failure. The assembled prompt is available in a disclosure panel for debugging. This is the observable request/response process, not private model reasoning or hidden chain-of-thought.


## Related design references

- [TactiDiagram](https://github.com/mrhunsaker/TactiDiagram) demonstrates a richer label-guided pipeline: OCR, text-line grouping, leader-line detection, foreground analysis, segmentation prompts, and tactile layout. This studio adopts the useful early OCR/geometry-analysis concepts without claiming to reproduce its segmentation or tactile page-layout engine.
- [Salient Features for CVI](https://github.com/mrhunsaker/Salient-features-for-CVI) demonstrates event-based generation telemetry and exposing the assembled prompt and response lifecycle. This studio adopts visible processing stages and prompt inspection; it does not expose hidden model reasoning.
