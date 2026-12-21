# Validation and standards

The generation guidance adapts the source skill's BANA 2022 and NLS Specification 800 material. The current Python validator checks XML well-formedness, SVG root and namespaces, Inkscape layer metadata, Unicode Braille-only text, and obvious rotated/skewed labels.

The validator is deliberately conservative. It does not yet calculate rendered geometric clearances, texture-area dimensions, line/symbol variety, Braille transcription correctness, or production-specific embossing parameters. It is **not a BANA compliance certification tool**. Treat its report as triage, then complete expert review and physical test embossing.
