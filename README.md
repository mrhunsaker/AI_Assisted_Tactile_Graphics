# AI-Assisted Tactile Graphics

[![CI](https://img.shields.io/github/actions/workflow/status/mrhunsaker/AI_Assisted_Tactile_Graphics/ci.yml?label=CI)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions)
[![Python](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)](https://python.org/)
[![Node](https://img.shields.io/badge/Node.js-24%2B-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/)
[![License](https://img.shields.io/github/license/mrhunsaker/AI_Assisted_Tactile_Graphics)](LICENSE)
[![Issues](https://img.shields.io/github/issues/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/issues)
[![PRs](https://img.shields.io/github/issues-pr/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/pulls)

NiceGUI studio for creating and refining Inkscape-editable tactile-graphics SVGs with human review.

## Workflow
- Upload JPG/JPEG, BMP, PNG, or SVG and preview the original.
- Analyze raster figures locally: normalize orientation and transparency, detect edges, line segments and contours, and run TactiDiagram’s default PaddleOCR model pairing (PP-OCRv6 detector + English PP-OCRv5 recognizer) through RapidOCR/ONNX Runtime.
- Review, edit, and exclude OCR candidates before generation. Only accepted, reviewed labels are sent as OCR context.
- Generate a replacement SVG using a bounded provider-ready image derivative, advisory analysis report, optional edge preview, standalone JSON guidance, and custom instructions.
- Reject uploaded and generated SVGs containing active elements, event handlers, executable URLs, or external resource references.
- Download a companion transcription worksheet containing reviewed source labels and production checks. The worksheet is a draft, not an emboss-ready braille transcription.
- Inspect the output and structural validator report side-by-side.
- Iterate with the immutable original, previous generated SVG, and new feedback.
- Download the selected SVG and companion review worksheet. Original uploads remain unchanged; raster attachments are EXIF-corrected, resized to a 2,048-pixel maximum side, and compressed to a 4 MB JPEG ceiling before provider submission. Set LLM_SUPPORTS_VISION=false for a text-only model.

Install the local computer-vision and PaddleOCR stack with `pip install -e '.[vision]'`. OCR model files are downloaded to the local RapidOCR cache on first use; no Tesseract installation is needed or used. See [the preprocessing guide](docs/preprocessing.md).

## Standalone guidance and validators
- `prompts/generate-tactile-graphics-standards.json`
- `validate_tactile_svg.py` (Python 3.14+)
- `validate-tactile-svg.ts` (Node.js 24+, fast-xml-parser)

## Quick start
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[vision]'
cp .env.template .env
# Configure the selected provider/model and credentials in .env
python -m app.main
```
Open http://127.0.0.1:8080.

For documentation: `pip install -e '.[docs]'`; preview the MkDocs site with `mkdocs serve` or the Zensical site with `zensical serve`. GitHub Actions builds both configurations and deploys the Zensical site to GitHub Pages from `main`.

## Human review and BANA checklist
Automated validators cover technical XML/SVG rules only. They do not determine BANA compliance or replace the human-generated compliance checklist that will be supplied separately. That checklist is intentionally not fabricated or represented as already implemented. Human review and physical test embossing remain required.

## Contributions
Issues and pull requests are encouraged. See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
