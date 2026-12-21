# Validation and standards

The generation prompt is based on the source skill specification in the repository. It captures page profiles, NLS Spec 800 nominal Braille dimensions, Unicode Braille label policy, Inkscape layers, and clearance/geometry targets.

The Python validator performs basic XML well-formedness, namespace, layer editability, print-text, and text orientation checks. It emits warnings where a complete geometric analysis or companion embossing document is unavailable.

**It is not a BANA compliance certification tool.** SVG DOM checks alone cannot reliably determine rendered geometry, tactile readability, correct UEB transcription, collisions, production-specific stroke weight, texture recognizability, or embosser output. Treat the report as triage and complete expert review plus physical test embossing.
