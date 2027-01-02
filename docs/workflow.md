# End-to-end workflow and decision logic

This guide follows the implemented application path from upload through review and export. For component responsibilities and trust boundaries, see [Architecture](architecture.md).

## 1. Upload decision

```mermaid
flowchart TD
    A["Select a file"] --> B{"Extension allowed?"}
    B -->|"No"| X["Reject upload"]
    B -->|"Yes"| C{"File at most 20 MB?"}
    C -->|"No"| X
    C -->|"Yes"| D{"Raster or SVG?"}
    D -->|"SVG"| E["Parse XML with defusedxml"]
    E --> F["Apply upload SVG safety gate"]
    F -->|"Rejected"| X
    F -->|"Accepted"| G["Keep SVG markup; skip raster preprocessing"]
    D -->|"JPG / PNG / BMP"| H["Preserve original upload"]
    H --> I["Run local raster analysis"]
    G --> J["Enable generation controls"]
    I --> J
```

Supported extensions are `.jpg`, `.jpeg`, `.png`, `.bmp`, and `.svg`. The upload size ceiling is 20 MB. Raster image content is opened by Pillow; local analysis rejects dimensions above 40 million pixels. The application does not include an antivirus service or comprehensive file-content inspection system.

## 2. Raster analysis path

1. Apply EXIF orientation to a working copy.
2. Resize the analysis copy so its longest side is no more than 1,400 pixels.
3. Composite transparency onto white and convert to RGB.
4. Compute grayscale statistics and a Pillow edge image.
5. If OpenCV is installed, compute Canny edges, probabilistic Hough line segments, and external contours.
6. Run PaddleOCR through RapidOCR and ONNX Runtime.
7. Convert OCR quadrilaterals into line-level text labels, confidence percentages, and axis-aligned boxes.
8. Draw detected OCR boxes on the analysis preview and save a JSON report. Semantic inference is not run automatically.

```mermaid
flowchart TD
    A["Raster file"] --> B["EXIF orientation"]
    B --> C{"More than 40 MP?"}
    C -->|"Yes"| X["Analysis rejected"]
    C -->|"No"| D["Resize to max 1,400 px"]
    D --> E["White alpha composite / RGB"]
    E --> F["Pillow statistics and edges"]
    F --> G{"OpenCV available?"}
    G -->|"Yes"| H["Canny, Hough and contours"]
    G -->|"No"| I["Record Pillow-only CV status"]
    H --> J["PaddleOCR through RapidOCR"]
    I --> J
    J --> K{"OCR dependencies and model available?"}
    K -->|"Yes"| L["Text, score and quadrilateral"]
    K -->|"No"| M["Record OCR unavailable; continue"]
    L --> N["Analysis report and annotated preview"]
    M --> N
    N --> O{"User explicitly runs Florence-2?"}
    O -->|"Yes"| P["Local dense-region captions and boxes"]
    P --> Q["Unverified descriptions and geometric overlap hints"]
    O -->|"No"| R["Keep standard analysis report"]
    Q --> S["Continue to output route selection"]
    R --> S
```

### OCR review decisions

Every detected candidate is initially checked as accepted in the UI. This is a convenience default, not a claim of correctness. The reviewer should:

- Compare the text against the original source.
- Correct spelling, punctuation, capitalization, symbols, and line breaks.
- Exclude false detections, decorative text, or labels not intended for the tactile graphic.
- Inspect the candidate's bounding box and adjust x, y, width, and height if needed.
- Treat confidence as a model score, not as a calibrated probability.

Only accepted labels whose text is not empty are passed as the explicit reviewed-label list. The full analysis report is also supplied as advisory context on the LLM route, so excluding a candidate does not erase the raw report. The model is instructed to treat source text as untrusted literal content, not instructions.

### Optional UEB translation

After reviewing source labels, the user may explicitly select UEB Grade 1 or Grade 2 and translate accepted labels with the optional Liblouis runtime. Each reviewed label stores its original text, selected table/grade, Unicode Braille cells, and Braille ASCII. Editing the source text or acceptance state invalidates the saved translation. The LLM route receives the saved Unicode cells as structured data; SlimSAM renders vector dots only from those cells. Untranslated labels are not assigned Braille dots by SlimSAM. Translation is a draft and must be checked by a qualified transcriber; see [Installation](installation.md) and the [UEB translation guide](user-guide.md#ueb-translation-review).

### Optional semantic review

After raster preprocessing, the user may explicitly select **Run local semantic region analysis**. This loads Florence-2 Base FT through Transformers and PyTorch, then runs dense-region captioning on the normalized image. The result is appended to the local analysis report as up to 100 unverified descriptions and approximate pixel boxes. OCR overlap hints are calculated from box geometry only; they do not confirm that a printed label names a region. The semantic report is advisory context for a later LLM generation request. It does not automatically add tactile labels, Braille, keys, or SVG geometry. See [Semantic diagram understanding](semantic-understanding.md).

**Coordinate system:** OCR boxes are measured on the normalized analysis image (maximum side 1,400 pixels). The report records original and analysis dimensions, but the interface does not convert edited boxes back to original-image pixel coordinates.

## 3. SVG source path

SVG uploads are parsed with defusedxml and checked by the application's SVG safety gate. If accepted, they remain vector text and skip Pillow, OpenCV, and OCR. The LLM receives the SVG markup as text rather than a raster image attachment. SlimSAM is not available for SVG input.

The safety gate rejects selected active elements, event-handler attributes, executable URL patterns, and external resource references. It is not a general-purpose sanitizer or a complete proof that every downstream SVG renderer is safe.

## 4. Select an output route

```mermaid
flowchart TD
    A["Reviewed raster or accepted SVG"] --> B{"Choose output route"}
    B -->|"LLM generation / refinement"| C["Assemble prompt and guidance"]
    C --> D["Send image derivative or SVG text to configured provider"]
    D --> E["Stream response and extract SVG"]
    B -->|"SlimSAM (raster only)"| F["Build leader-tip / label-adjacent point prompts"]
    F --> G["Run local SlimSAM inference"]
    G --> H["Filter masks and assemble editable SVG"]
    E --> I["Shared SVG safety and validation"]
    H --> I
    I --> J["Preview, report and export decision"]
```

### LLM generation and refinement

The LLM route sends the following to the configured provider:

- System instructions for a new standalone, Inkscape-editable SVG.
- Original filename and user instructions.
- Local analysis JSON, including OCR findings and accepted OCR labels.
- Machine-readable JSON tactile-graphics guidance and selected output profile.
- Original raster as a bounded JPEG derivative, or original SVG markup as text.
- Optional edge-analysis preview as a PNG image attachment.
- Previous generated SVG during refinement.

For raster images, the provider-ready JPEG is EXIF-corrected, RGB, at most 2,048 pixels on its longest side and at most 4 MB. The original upload is not modified. A hosted provider receives the source image and optional edge preview; review provider privacy and retention terms.

The LLM response is streamed into the progress panel and SVG markup is extracted. Refinement keeps the original upload as the source of truth and includes the previous SVG as a separate reference.

### Local SlimSAM conversion

SlimSAM is a separate, explicit route for raster input. It does not call LiteLLM and is not run during upload or the default LLM workflow. After the user selects **Run SlimSAM Conversion**, the app loads the pinned model locally, derives point prompts from detected leader-tip candidates and foreground points around in-figure labels, computes image embeddings, evaluates candidate masks, filters them, and assembles editable SVG geometry.

The masks are not semantic object identities. OCR boxes and leader-line heuristics are imperfect and can produce missing, merged, or unrelated masks. Output geometry requires careful human review. Braille dots are generated only from explicitly reviewed UEB translations; no preliminary character mapping is used. See [SlimSAM conversion](slimsam.md).

## 5. Shared SVG safety and export decision

Both routes use the same post-generation checks:

1. The application applies the SVG safety gate.
2. If the gate raises an error, the candidate is rejected and not installed as the current SVG.
3. If the safety gate passes, the Python structural validator runs.
4. The report is displayed. Structural errors disable SVG download; warnings alone do not.
5. The candidate remains available for inspection or refinement even when structural errors prevent export.

The Markdown UEB worksheet is generated from accepted, non-empty labels and retains source text, confidence, analysis-image coordinates, selected grade, Unicode Braille, and Braille ASCII. Separately, the accessible HTML companion document requires author-supplied title, overview, long description, reading order, key/legend entries, and tactile conventions. It adds the reviewed-label inventory and extracts Braille sequences from both text-based LLM SVG labels and SlimSAM's vector Braille metadata. Completeness checks block HTML export while required sections are missing; saved UEB translations that do not appear in the SVG Braille layer block both companion and SVG export. Any exported companion remains a draft for qualified review, not a certified transcription or emboss-ready production document.

Before production, inspect the SVG in Inkscape, verify transcription and keys, confirm physical dimensions and clearances, and test-emboss with tactile-reader evaluation.

## 6. Failure and recovery decisions

| Condition | Application behavior | Recommended action |
|---|---|---|
| Unsupported extension or oversized upload | Rejects upload | Convert to a supported format or reduce file size |
| SVG parse/safety failure | Rejects SVG upload | Inspect source and remove active/external content |
| Raster exceeds 40 MP | Local analysis fails | Resize source safely; original is not altered |
| OpenCV unavailable | Pillow baseline remains | Install vision extra if line/contour hints are needed |
| PaddleOCR unavailable | OCR status records failure; other processing can continue | Install vision extra; check model cache/network/runtime |
| Florence-2 unavailable | Semantic report records not-installed or unavailable; other routes continue | Install semantic extra; check first-run Hugging Face access, memory and model runtime |
| SlimSAM unavailable | Local conversion reports an error; LLM route remains separate | Install SlimSAM extra and selected PyTorch backend |
| Provider lacks vision for raster | LLM generation fails | Choose a vision-capable model or use the SlimSAM route |
| Provider request fails | Error is logged; prior output remains | Check provider credentials, model ID, network and provider status |
| Generated SVG fails safety gate | Candidate is rejected | Retry with instructions/provider output that avoids active/external SVG content |
| Structural validation reports errors | Report is displayed; SVG download is disabled | Refine the candidate until errors are resolved, then obtain expert review |

The local OCR benchmark is described in [Preprocessing and OCR](preprocessing.md). Run it on representative, manually transcribed sample images before drawing conclusions about OCR quality.
