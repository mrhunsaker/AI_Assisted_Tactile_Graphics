"""Build a companion transcription/review worksheet from reviewed OCR labels."""
from __future__ import annotations

from typing import Any


def build_companion_worksheet(
    *,
    source_name: str,
    figure_number: int,
    labels: list[dict[str, Any]],
    ueb_grade: int | None = None,
) -> str:
    """Create a review worksheet with explicit machine-translation provenance."""
    rows = []
    translated_count = 0
    for index, label in enumerate(labels, start=1):
        text = str(label.get("text", "")).replace("|", "\\|").replace("\n", " ")
        confidence = label.get("confidence", "not recorded")
        box = ", ".join(str(label.get(key, "")) for key in ("x", "y", "width", "height"))
        grade = label.get("ueb_grade")
        unicode_braille = str(label.get("ueb_unicode", "")).replace("|", "\\|").replace("\n", " ")
        braille_ascii = str(label.get("braille_ascii", "")).replace("|", "\\|").replace("\n", " ")
        if grade and unicode_braille:
            translated_count += 1
            transcription = (
                f"UEB Grade {grade}: {unicode_braille} "
                f"(Braille ASCII: {braille_ascii}) — human verification required"
            )
        else:
            transcription = "Not translated — transcriber to complete"
        rows.append(
            f"| {index} | {text} | {confidence}% | {box} | {transcription} |"
        )
    if not rows:
        rows.append("| 1 | No reviewed OCR labels supplied | — | — | Transcriber to complete |")
    grade_note = (
        f"- Requested UEB grade: **Grade {ueb_grade}** (explicit selection)."
        if ueb_grade in (1, 2)
        else "- Requested UEB grade: **not selected**."
    )
    return "\n".join([
        f"# Companion transcription worksheet — Figure {figure_number}", "",
        f"- Source: {source_name}",
        "- Status: **Draft for qualified braille transcription and human review; not emboss-ready.**",
        grade_note,
        f"- Machine-translated labels: {translated_count} of {len(labels)}.", "",
        "## Transcriber note", "",
        "Verify every source label against the original figure. Machine output uses the selected Liblouis UEB table; it is a draft, not a certification or a substitute for qualified transcription. Check context, typeforms, punctuation, capitalization, numbers, technical notation, abbreviations, and the applicable BANA guidance. Do not infer missing text from OCR confidence.", "",
        "## Label inventory and transcription fields", "",
        "| # | Reviewed source text | OCR confidence | Source-image box (x, y, w, h) | UEB / Unicode Braille / Braille ASCII |",
        "|---:|---|---:|---|---|", *rows, "",
        "## Production checks", "",
        "- [ ] Source labels checked against the original figure.",
        "- [ ] UEB grade and translation reviewed by a qualified transcriber.",
        "- [ ] Braille ASCII mapping verified for the target embossing workflow.",
        "- [ ] Abbreviation/key entries match the final SVG exactly.",
        "- [ ] Page layout and physical dimensions checked.",
        "- [ ] Test-embossed and reviewed with tactile readers.", "",
        "This worksheet does not establish BANA compliance or replace professional transcription and physical production review.", ""
    ]);
