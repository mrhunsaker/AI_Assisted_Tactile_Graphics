# User guide

## 1. Start the studio

Install and configure the project as described in [Installation](installation.md), then run the application and open its local URL. The page has an original-source panel, a local-analysis area, a generated-result panel, and a progress/prompt-inspection area.

## 2. Upload a source figure

Supported files: JPG, JPEG, PNG, BMP, and SVG. The upload limit is 20 MB.

The original source is displayed and retained unchanged in the page workspace. A new accepted upload clears the previous generated result, iteration count, reviewed OCR labels, companion content, and project revision history.

Invalid extensions, oversized files, malformed SVG XML, and SVGs rejected by the safety gate are not accepted.

## 3. Review local analysis

Raster uploads are analyzed before the Generate button is enabled. The report includes source and analysis dimensions, normalization details, grayscale/edge statistics, optional OpenCV line and contour findings, and PaddleOCR status and labels.

SVG uploads skip raster analysis and OCR. Their vector markup is passed to the LLM as text after upload safety checks.

### OCR candidate controls

The label editor supports OCR correction and fully manual transcription:

1. Compare every recognized string with the original image and correct its text.
2. Use **Include in generation** to accept or exclude each label.
3. Adjust x, y, width, and height to reposition or resize its source-image bounding box.
4. Remove false detections.
5. Add a manual label when OCR missed text or returned no candidates. Manual labels are accepted by default.
6. If semantic region analysis has been run, associate a label with a suggested region. This is an explicit human association; geometric OCR-overlap hints are not automatically treated as confirmed relationships.

Coordinates are pixels in the normalized analysis image, not necessarily the original upload. Bounding boxes must remain inside the image and have positive dimensions. Confidence is a model score and should not be used as the sole acceptance criterion. The editor limits a figure to 200 labels and label text to 500 characters.

Only accepted, non-empty labels are passed as the explicit reviewed-label list to LLM generation, SlimSAM, semantic overlap analysis, and the companion transcription worksheet. Raw analysis findings remain advisory context and may still be present in the analysis report.

### UEB translation review

The label editor includes an explicit **UEB transcription grade** selector and **Translate accepted labels to UEB** action. Install the optional translator as described in [Installation](installation.md). Translation is not automatic during upload or generation.

1. Verify the exact source text and acceptance status of each label.
2. Select **UEB Grade 1 — uncontracted** or **UEB Grade 2 — contracted**. Grade changes clear any prior translations.
3. Select **Translate accepted labels to UEB** to produce both Unicode Braille patterns and six-dot Braille ASCII using the selected Liblouis UEB table.
4. Review each result against the original figure and applicable transcription guidance. Editing source text or acceptance status invalidates that label's saved translation.
5. Generate the SVG. The LLM receives the reviewed translation as advisory structured data and is instructed not to retranslate it. SlimSAM converts the saved Unicode cells directly into editable vector dots. A label without a saved UEB translation receives no Braille dots in the SlimSAM route.
6. Download the Markdown UEB worksheet to review source text, selected grade, Unicode Braille, and Braille ASCII. Complete the accessible companion document fields before exporting the HTML document.

The translator does not decide whether Grade 1 or Grade 2 is appropriate for a particular context. It does not replace qualified proofreading, BANA review, key/abbreviation policy, or physical test embossing. The optional bindings are beta; consult the [Liblouis documentation](https://liblouis.io/documentation/liblouis/) and the [louis-py project](https://github.com/liblouis/louis-py).

### Optional semantic region analysis

For raster uploads, select **Run local semantic region analysis** to run Florence-2 on the normalized image. This is an explicit action and is not run automatically during upload. The first run may download the model and its custom Transformers implementation from Hugging Face and can use substantial memory and CPU time. The image is processed locally by this stage.

Review every description and approximate box against the original. Any displayed OCR overlap is only a geometric hint, not a confirmed label-to-component association. Model descriptions are not authoritative transcription, and they are not automatically converted into SVG labels, Braille, keys, or tactile features. The analysis report may be supplied as advisory context to the LLM generation route. See [Semantic diagram understanding](semantic-understanding.md).

## 4. Generate a new SVG

Enter initial instructions. Useful instructions can specify:

- Intended reader and tactile experience.
- Essential spatial relationships and data to preserve.
- Which decorative details can be removed.
- Preferred page size or physical dimensions.
- Key/legend expectations and content hierarchy.
- Any known errors in the source figure.

Select Generate new SVG. The application assembles the prompt, source payload, optional edge preview, analysis report, and JSON standards guidance, then sends the request to the configured provider.

For raster input, the configured model must accept images. For SVG input, the source is included as text. The progress area shows application stages and streamed model output.

## 5. Alternative local SlimSAM conversion

SlimSAM is a separate, opt-in local segmentation route for raster uploads. It does not call the configured LLM provider and is not run during upload or the default LLM generation workflow. Install it with the `slimsam` extra and the selected PyTorch backend (`rocm` on a compatible AMD Linux host, or `cpu` for CPU inference), then select **Run SlimSAM Conversion**. The checkpoint is loaded lazily on the first button press and cached for the process. See [SlimSAM conversion](slimsam.md) for its point-prompt strategy, model pin, and limitations.

The resulting masks and vector geometry are a starting point for review, not verified object segmentation. Inspect every region and label, and Braille dots are generated only from explicitly saved UEB translations; untranslated labels remain without Braille. See the UEB translation review workflow above.

## 6. Inspect the generated result

Inspect the SVG preview and the structural validation report. Review every error and warning; a green/no-error report is not a guarantee of tactile quality. The app's SVG safety gate blocks selected unsafe content before it presents the result.

Open the downloaded SVG in Inkscape and inspect:
- Layer names, order, editability, and lock state.
- Physical width, height, viewBox, and page layout.
- Braille labels, spacing, orientation, and key parity.
- Line, point, and texture distinctions.
- Label clearance and collision behavior.
- Whether the figure communicates the intended information by touch.

## 7. Edit tactile geometry

After either LLM generation or SlimSAM conversion, the **Tactile geometry editor** lists visible SVG lines, paths, points, and area shapes. The application assigns stable IDs to visible primitive geometry that did not already have an ID; the original SVG structure and comments are retained.

1. Select a shape by its generated or existing element ID.
2. Choose a supported geometry or style property. Numeric properties use SVG user units; colors accept none or hexadecimal values.
3. Apply a property value to change coordinates, dimensions, point radii, line width, opacity, or fill/stroke.
4. Optionally apply incremental X/Y translation and independent horizontal/vertical scale. These transforms compose with the element's existing transform.
5. Use **Undo geometry edit** to reverse the latest edit, or **Reset geometry edits** to restore the latest generated SVG.

Each edit is checked by the SVG active-content safety gate and the complete structural/physical output validator. A validation error remains visible and disables SVG download until the geometry is corrected or reverted. The editor keeps up to 30 undo states per generated result. Editing is session-local; a new upload or new generation replaces the geometry baseline.

The editor changes identified visible primitive shapes (circle, ellipse, line, path, polygon, polyline, and rect). Text content, Braille transcription, group-level layout, and shapes inside non-rendered definitions are not directly editable here. The selected page dimensions and printable margins are rechecked after every change. Device-specific coordinate resolution and target feature spacing remain production guidance rather than a guarantee; actual tactile clarity and clearances still require physical proofing. Coordinates are SVG user units, not necessarily millimetres.

## 8. Refine the result

Enter specific feedback and select Refine current SVG. The next request includes the immutable original source, the previous generated SVG, and the new feedback. This makes the previous SVG a revision reference while preserving the original figure as the source of truth.

If generation fails, the previously stored SVG remains available. A new upload resets the iteration history for that page.

## 9. Download the artifacts

### SVG
Download the generated SVG only after it passes the active-content safety gate and has no structural validation errors. Warnings remain visible but do not automatically block download. Treat every output as a draft until reviewed in Inkscape and physically test-embossed.

### Companion transcription worksheet
The worksheet lists accepted labels, confidence estimates, and analysis-image coordinates. When available, it includes the selected UEB grade, machine-generated Unicode Braille, and Braille ASCII. All translations remain drafts for qualified human review; untranslated labels are clearly marked.

The worksheet is deliberately not a certified transcription or emboss-ready document. The accessible HTML companion document is a separate deliverable: enter a title, overview, long description, reading order (one step per line), key/legend entries (one 'abbreviation: meaning' per line), and tactile conventions (one per line). It also includes reviewed source labels, saved UEB translations, Braille sequences extracted from the final SVG, and a production-review notice. The app checks required sections and verifies that every saved reviewed UEB translation appears in the SVG Braille layer. A mismatch blocks both companion-document and SVG export until the source labels or generated SVG are corrected. The HTML export remains a draft for qualified review, not BANA certification.

## 10. Persistent projects and revision history

Expand **Persistent project and revision history** to save the current session as a `.tactileproj` archive or load an existing archive. A project contains the original source file, normalized analysis and preview images, physical output settings, initial/refinement instructions, analysis findings, reviewed OCR/manual labels and UEB translations, manual segmentation prompts, SlimSAM masks and initial masks, generated SVG, geometry baseline and geometry undo history, accessible companion-document fields and generated content, the UEB worksheet, and provenance (original generation route/provider/model/time, plus save time and the environment used to create the archive).

Select **Save project archive** after meaningful editing milestones. Each save appends a revision snapshot; the archive retains up to 20 revisions. Choose a saved revision and select **Restore selected revision** to roll the authoring session back to that snapshot. Save again to record the restored state as a new revision. A new source upload starts a new project history. Project restoration preserves current masks and their initial reset baseline, but resets the short-lived mask-editor undo stack; use the saved project revisions for durable rollback.

Project archives are ZIP containers with a versioned manifest and SHA-256 hashes for every stored file. The importer does not extract archive paths to disk. It rejects path traversal, links, duplicate/unlisted members, unsupported schema versions, oversized files/archives, excessive compression ratios, missing assets, and hash mismatches. It validates the source upload and re-runs SVG safety and structural checks before re-enabling downloads. Project archives can contain sensitive source material and should be stored and shared accordingly. They are not encrypted and do not include hosted-provider credentials.

## 11. Prompt and progress inspection

The progress panel distinguishes application status messages from streamed model output. Expand the prompt-inspection area to see the assembled text prompt. Image attachments are not rendered inside that text field. The application does not display private model reasoning or hidden chain-of-thought.

## 12. Production review checklist

- [ ] Source content and spatial relationships are accurate.
- [ ] Every OCR label is verified against the original.
- [ ] Every Braille label has been transcribed and checked by a qualified transcriber.
- [ ] Abbreviations and keys are complete and consistent.
- [ ] Inkscape layers and SVG geometry are editable and correct.
- [ ] Physical dimensions and target production process are verified.
- [ ] Tactile clarity has been reviewed by an experienced tactile-graphics practitioner.
- [ ] A physical test emboss has been inspected with tactile readers.
- [ ] The final work has been checked against the current authoritative standards and the organization's human BANA checklist.

This project does not currently contain or infer a complete human BANA compliance checklist.
