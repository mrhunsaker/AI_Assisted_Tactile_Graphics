# User guide

Upload JPG/JPEG, BMP, PNG, or SVG (20 MB maximum). The source remains unchanged for the session and appears on the left.

Enter initial instructions and select **Generate new SVG**. The app first performs local figure preprocessing on raster uploads and displays an edge-analysis preview and report. OCR and OpenCV details are included when their optional dependencies are installed. Review these hints against the original; they are not ground truth. The model receives the original image or SVG source, the advisory analysis report, the optional edge preview, JSON guidance, and your instructions.

Review the right-hand preview and validation findings. Enter specific feedback and select **Refine current SVG**. Every iteration includes the immutable original and previous generated SVG.

The bottom progress panel reports distinct processing stages and batches streamed model output. Expand the prompt disclosure to inspect the exact request sent to the provider. Hidden model reasoning is not exposed. See [Local figure preprocessing](preprocessing.md) for setup and limitations. Select **Download SVG** when satisfied. Review and test-emboss all outputs.
