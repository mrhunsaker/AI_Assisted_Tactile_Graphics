# AI-Assisted Tactile Graphics

[![CI](https://img.shields.io/github/actions/workflow/status/mrhunsaker/AI_Assisted_Tactile_Graphics/ci.yml?label=CI)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions) [![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python)](https://python.org/) [![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/) [![License](https://img.shields.io/github/license/mrhunsaker/AI_Assisted_Tactile_Graphics)](../LICENSE) [![Issues](https://img.shields.io/github/issues/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/issues)

Local-first, human-reviewed NiceGUI workflow for generating and refining tactile SVGs.

## Workflow
1. Upload JPG/JPEG, BMP, PNG, or SVG.
2. Preview the original beside the generated result.
3. Generate a new SVG using JSON guidance and custom instructions.
4. Inspect the SVG and structural validation report.
5. Iterate using the immutable original, prior SVG, and latest feedback.
6. Download the reviewed SVG.

The lower panel streams model output and application progress.

!!! warning "Standards disclaimer"
    Prompt guidance and structural validation do not certify BANA compliance, UEB transcription, tactile legibility, or embosser suitability. Expert review and physical test embossing are necessary.

See [installation](installation.md), [user guide](user-guide.md), [providers](providers.md), and [validation](validation.md).
