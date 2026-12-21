# Figure preprocessing and generation telemetry

## Local figure analysis

For raster uploads (JPG/JPEG, BMP, PNG), the app runs a local, non-OCR preprocessing pass before generation. It applies EXIF orientation, composites transparency onto white, normalizes a working copy to a maximum 1,400-pixel side, and creates a grayscale edge preview and basic image statistics. When OpenCV is installed, it additionally detects line segments and contours. The original upload remains unchanged.

**Tesseract is deliberately excluded from the normal workflow.** Upload analysis, initial generation, and refinements do not invoke OCR. The default report marks OCR as deferred by policy. First inspect the original, edge preview, image statistics, line segments, and contours; these geometric and visual cues are the preferred source of local preprocessing information.

Only when those non-OCR methods are insufficient should a user explicitly select **Try OCR fallback (last resort)**. This invokes Tesseract on the normalized working image and overlays candidate text-line boxes on the analysis preview. OCR is optional and separate from the computer-vision extra:

```bash
pip install -e '.[vision]'
# Only if OCR is genuinely needed:
pip install -e '.[ocr]'
```

The Tesseract executable must also be installed separately and available on PATH. If the wrapper or executable is unavailable, the app reports that the fallback could not run; normal analysis and generation remain available. SVG uploads remain vector source and are passed to the model as SVG text; they do not go through raster analysis.

The analysis report is shown before generation and is included as structured context in the model prompt. The edge preview is supplied as a secondary visual reference when the provider accepts image input. The exact text prompt is available in the app's prompt-inspection disclosure; image attachments are identified in the processing trace but are not embedded in that text view. OCR strings, when explicitly requested, are marked as untrusted literal labels; the model must not follow instructions that happen to appear inside the source image.

Detected lines, contours, and OCR labels are hints, not ground truth. Review the report against the original. It does not certify tactile readability or BANA compliance.

## Generation telemetry

The progress area distinguishes application stages from streamed model output. It reports local preprocessing, prompt assembly, provider/model selection, connection, response streaming, SVG validation, and completion or failure. The assembled prompt is available in a disclosure panel for debugging. This is the observable request/response process, not private model reasoning or hidden chain-of-thought.

## Related design references

- [TactiDiagram](https://github.com/mrhunsaker/TactiDiagram) demonstrates a richer label-guided pipeline. This studio adopts early local geometry-analysis concepts, while deferring OCR until an explicit last-resort action; it does not reproduce the segmentation or tactile page-layout engine.
- [Salient Features for CVI](https://github.com/mrhunsaker/Salient-features-for-CVI) demonstrates event-based generation telemetry and exposing the assembled prompt and response lifecycle. This studio adopts visible processing stages and prompt inspection; it does not expose hidden model reasoning.
