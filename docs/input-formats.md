# Expanded input formats and batch processing

The decoder in `app.input_formats` supports JPG/JPEG, PNG, BMP, WebP, TIFF, and PDF. TIFF frames and PDF pages are enumerated in document order and normalized to independent PNG page payloads. WebP supports still and animated/multi-frame input. The decoder does not overwrite the original upload.

## Safety bounds

- Maximum source document: 100 MB.
- Maximum pages per document: 100.
- Maximum decoded pixels per page: 40 million.
- Maximum decoded pixels across a document: 200 million.
- Maximum source documents in a batch: 50.
- PDF rasterization: 150 DPI.
- Password-protected or repaired PDFs are rejected.

PDF support uses PyMuPDF and is optional. Install PyMuPDF into the active environment to enable PDF decoding. Raster formats use the existing Pillow dependency.

## Batch API

`process_batch` accepts an ordered list of `(filename, bytes)` pairs and a page processor callback. It calls the processor once per page, in document and page order, passing the decoded `InputPage` and a copy of that page's settings. A failure on one page is captured in that page's result and does not stop later pages. The helper deliberately does not prescribe generation settings or launch heavyweight model inference concurrently; callers control scheduling and per-page settings.

Each `BatchPageResult` retains the source filename, zero-based page index, settings, result, and error. Consumers should persist these fields with project provenance so each page remains auditable.

## Review requirements

PDF pages are rasterized at 150 DPI. Verify page orientation, crop, transparency, and small text before generation. The existing tactile output validator should be applied independently to every generated SVG. Batch success does not imply that every page generated a valid or tactilely usable output.
