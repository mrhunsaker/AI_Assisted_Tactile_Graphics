# Expanded input formats and batch processing

The decoder in `app.input_formats` supports JPG/JPEG, PNG, BMP, WebP, TIFF, and PDF. TIFF frames, animated WebP frames, and PDF pages are expanded in source order and normalized to independent PNG pages. The original uploaded document is not modified.

## Installation

The default installation does not include PDFium. Install the optional PDF extra when PDF input is required:

```bash
uv sync --extra pdf
```

For development environments that also need the test and lint dependencies:

```bash
uv sync --extra dev --extra pdf
```

PDF rendering uses pypdfium2 (version 5.x), with PDFium as its rendering engine. The bindings are available under Apache-2.0 or BSD-3-Clause; PDFium uses a BSD-style license. Retain bundled third-party license notices when redistributing its binaries. This avoids adding PyMuPDF's AGPL licensing path to the project. The PDF extra is optional so raster-only installations do not acquire the additional binary dependency.

The project lockfile must include the PDF extra before this installation command can be used with `--locked`. Until the regenerated lockfile is committed, run `uv lock` after checking out this branch, then use `uv sync --locked --extra pdf`. The lockfile update is intentionally tracked as part of this feature and must be completed before merge.

## Safety bounds

- Maximum source document: 100 MB in the decoder (the current web upload control retains its 20 MB per-file limit).
- Maximum pages per document: 100.
- Maximum decoded pixels per page: 40 million.
- Maximum decoded pixels across one document: 80 million.
- Maximum source documents in a batch: 50.
- Maximum expanded pages in a batch: 500.
- Maximum aggregate source bytes in one batch expansion: 250 MB.
- Maximum batch page assets retained in a project archive: 150 MB.
- PDF rasterization: 150 DPI.
- Password-protected PDFs that cannot be opened without a password are rejected. Malformed PDFs rejected by PDFium are reported as input errors.

## NiceGUI batch workflow

Use the **Batch documents** uploader to add one or more files. Multipage PDF, TIFF, and WebP inputs are expanded in document order; each uploaded document is added to the queue independently. The app runs local figure analysis for each page, then exposes a page selector. Selecting a page activates that page in the existing authoring interface, where the LLM or SlimSAM route remains explicitly user-triggered. This avoids unattended bulk generation and keeps every tactile output subject to human review.

Each queue entry retains its source identity, page index, local analysis, per-page output settings, and generated SVG/validity/provenance metadata. Switching pages saves the current page's result before activating the next page. A normal single-image upload detaches the active batch page without deleting the rest of the queue.

Project archives retain the ordered batch queue, page source assets, per-page settings, generated SVGs, validity state, iteration, and provenance. On restore, page assets and SVGs are revalidated; local analysis is rerun when a restored page is first activated.

## Batch API

`expand_batch_documents` accepts an ordered list of `(filename, bytes)` pairs and returns successful pages plus isolated document errors. A malformed document does not discard pages from other valid documents. `update_page_result` stores bounded per-page settings and result metadata. The earlier `process_batch` callback helper remains available for callers that need direct page-level processing.

## Review requirements

PDF pages are rasterized at 150 DPI. Verify page orientation, crop, transparency, and small text before generation. The tactile output validator must be applied independently to every generated SVG. A batch queue or successful local analysis does not imply that every page has a valid or tactilely usable output.
