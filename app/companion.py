"""Build a companion transcription/review worksheet from reviewed OCR labels."""
from __future__ import annotations

from typing import Any


def build_companion_worksheet(*, source_name: str, figure_number: int, labels: list[dict[str, Any]]) -> str:
    """Create a transparent draft; never invent UEB or Braille ASCII transcriptions."""
    rows = []
    for index, label in enumerate(labels, start=1):
        text = str(label.get("text", "")).replace("|", "\\|").replace("\n", " ")
        confidence = label.get("confidence", "not recorded")
        box = ", ".join(str(label.get(key, "")) for key in ("x", "y", "width", "height"))
        rows.append(f"| {index} | {text} | {confidence}% | {box} | Transcriber to complete |")
    if not rows:
        rows.append("| 1 | No reviewed OCR labels supplied | — | — | Transcriber to complete |")
    return "\n".join([
        f"# Companion transcription worksheet — Figure {figure_number}", "",
        f"- Source: {source_name}",
        "- Status: **Draft for qualified braille transcription and human review; not emboss-ready.**", "",
        "## Transcriber note", "",
        "Verify every source label against the original figure. Determine the appropriate UEB transcription, abbreviation/key policy, and Braille ASCII representation using applicable transcription standards. Do not infer missing text from OCR confidence.", "",
        "## Label inventory and transcription fields", "",
        "| # | Reviewed source text | OCR confidence | Source-image box (x, y, w, h) | UEB / Braille ASCII / expansion |",
        "|---:|---|---:|---|---|", ...rows, "",
        "## Production checks", "",
        "- [ ] UEB transcription reviewed by a qualified transcriber.",
        "- [ ] Braille ASCII mapping verified for the target embossing workflow.",
        "- [ ] Abbreviation/key entries match the final SVG exactly.",
        "- [ ] Page layout and physical dimensions checked.",
        "- [ ] Test-embossed and reviewed with tactile readers.", "",
        "This worksheet does not establish BANA compliance or replace professional transcription and physical production review.", ""
    ]);
