# Development

Install dev tools with `pip install -e '.[dev]'`. Run `pytest` and `ruff check .`.

## Structure
- `app/main.py`: NiceGUI workflow and session state.
- `app/llm.py`: provider-neutral streaming generation.
- `validate_tactile_svg.py`: standalone structural validator, also imported by the app.
- `validate-tactile-svg.ts`: standalone Node.js 24+ validator.
- `prompts/`: machine-readable tactile guidance.
- `docs/`: Zensical/MkDocs documentation.

Keep source assets immutable, keep credentials out of Git, treat model output as untrusted, and never label automated validation as standards certification. Contributions improving accessibility, validator coverage, provider support, documentation, and tests are welcome.
