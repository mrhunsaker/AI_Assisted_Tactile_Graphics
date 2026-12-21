# AI-Assisted Tactile Graphics

[![CI](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions/workflows/ci.yml/badge.svg)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/actions)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/)
[![License](https://img.shields.io/github/license/mrhunsaker/AI_Assisted_Tactile_Graphics)](../LICENSE)
[![Issues](https://img.shields.io/github/issues/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/issues)
[![Pull requests](https://img.shields.io/github/issues-pr/mrhunsaker/AI_Assisted_Tactile_Graphics)](https://github.com/mrhunsaker/AI_Assisted_Tactile_Graphics/pulls)

A local-first NiceGUI application for generating, reviewing, and iteratively refining tactile-graphics SVGs with an LLM. The user remains in control of the final output.

## Workflow

1. Upload a JPG, JPEG, BMP, PNG, or SVG.
2. Preview the original alongside the generated result.
3. Add instructions and generate a new tactile SVG.
4. Inspect structural validation findings and visually review the result.
5. Refine repeatedly. Every iteration receives the immutable original, previous SVG, and new feedback.
6. Download the accepted SVG.

The lower panel streams model output and application progress.

## Important accessibility and standards note

The prompt is guidance, not a substitute for professional tactile review. The included validator is a preliminary structural checker. It cannot certify BANA compliance, UEB transcription correctness, actual tactile separation, or embosser-specific output. Always test-emboss and have the result reviewed by qualified braille/tactile-graphics practitioners.

## Documentation

See the [installation guide](installation.md), [user guide](user-guide.md), [provider setup](providers.md), and [validation notes](validation.md).

## Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING.md](../CONTRIBUTING.md) and the [Code of Conduct](../CODE_OF_CONDUCT.md).
