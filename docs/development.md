# Development

Install development dependencies with `pip install -e '.[dev]'`. Run tests using `pytest` and lint with `ruff check .`.

## Layout

- `app/main.py`: NiceGUI workflow and session state.
- `app/llm.py`: provider-neutral streaming generation.
- `app/validator.py`: structural SVG checks.
- `prompts/`: machine-readable generation guidance.
- `docs/`: Zensical/MkDocs documentation.

## Design principles

- Keep the uploaded original immutable.
- Keep provider credentials in local environment variables.
- Treat LLM output as untrusted and validate before export.
- Keep validation findings visible to the human reviewer.
- Do not represent automated checks as standards certification.

Contributions improving accessible interaction, validator coverage, provider compatibility, documentation, and test coverage are welcome.
