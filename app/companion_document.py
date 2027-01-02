"""Accessible HTML companion documents for tactile graphics."""
from __future__ import annotations

from html import escape
from typing import Any

from defusedxml import ElementTree as ET


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _lines(value: Any, *, limit: int = 100) -> list[str]:
    if not isinstance(value, str):
        return []
    return [line.strip() for line in value.splitlines() if line.strip()][:limit]


def _text(value: Any) -> str:
    return escape(str(value if value is not None else ""), quote=True)


def extract_svg_braille_runs(svg: str) -> list[dict[str, str]]:
    """Extract non-empty Unicode Braille text runs from the named SVG label layer."""
    try:
        root = ET.fromstring(svg)
    except Exception as exc:
        raise ValueError(f"Cannot inspect companion parity because SVG XML is invalid: {exc}") from exc

    runs: list[dict[str, str]] = []
    for layer in root.iter():
        if _local_name(layer.tag) != "g":
            continue
        layer_label = layer.attrib.get("{http://www.inkscape.org/namespaces/inkscape}label", "")
        if layer_label != "07_UEB_Braille_Labels":
            continue
        for element in layer.iter():
            tag = _local_name(element.tag)
            if tag == "g" and element.attrib.get("data-braille-text"):
                raw = element.attrib["data-braille-text"]
            elif tag == "text":
                raw = "".join(element.itertext())
            else:
                continue
            braille = "".join(
                char for char in raw
                if "\u2800" <= char <= "\u283f"
            )
            if braille:
                runs.append({
                    "id": element.attrib.get("id", ""),
                    "aria_label": element.attrib.get("aria-label", ""),
                    "braille": braille,
                })
    return runs


def validate_companion_content(
    *,
    svg: str,
    labels: list[dict[str, Any]],
    title: str,
    overview: str,
    long_description: str,
    reading_order: str,
    key_entries: str,
    tactile_conventions: str,
) -> list[str]:
    """Return actionable completeness and SVG/companion parity errors."""
    issues: list[str] = []
    required = {
        "Title": title,
        "Overview": overview,
        "Long description": long_description,
        "Reading order": reading_order,
        "Key / legend entries": key_entries,
        "Tactile conventions": tactile_conventions,
    }
    for name, value in required.items():
        if not isinstance(value, str) or not value.strip():
            issues.append(f"{name} is required for a complete accessible companion document.")

    if title and len(title.strip()) > 200:
        issues.append("Title must be 200 characters or fewer.")
    if overview and len(overview.strip()) > 4000:
        issues.append("Overview must be 4,000 characters or fewer.")
    if long_description and len(long_description.strip()) > 20000:
        issues.append("Long description must be 20,000 characters or fewer.")

    keys = _lines(key_entries)
    for index, entry in enumerate(keys, start=1):
        if ":" not in entry or not all(part.strip() for part in entry.split(":", 1)):
            issues.append(
                f"Key entry {index} must use 'abbreviation: expanded meaning' format."
            )

    try:
        runs = extract_svg_braille_runs(svg)
    except ValueError as exc:
        issues.append(str(exc))
        return issues

    normalized_svg_runs = "".join(
        char for run in runs for char in run["braille"]
        if char != "\u2800" and not char.isspace()
    )
    for index, label in enumerate(labels, start=1):
        translation = label.get("ueb_unicode")
        if label.get("accepted", True) and isinstance(translation, str) and translation:
            normalized = "".join(
                char for char in translation
                if char != "\u2800" and not char.isspace()
            )
            if normalized not in normalized_svg_runs:
                issues.append(
                    f"Reviewed label {index} ({str(label.get('text', ''))[:60]!r}) has a saved UEB translation "
                    "that is not present in the SVG Braille label layer."
                )

    return issues


def build_accessible_companion_document(
    *,
    source_name: str,
    figure_number: int,
    svg: str,
    labels: list[dict[str, Any]],
    title: str,
    overview: str,
    long_description: str,
    reading_order: str,
    key_entries: str,
    tactile_conventions: str,
    ueb_grade: int | None = None,
) -> str:
    """Build a self-contained, semantic HTML document with no external resources."""
    runs = extract_svg_braille_runs(svg)
    reading_steps = _lines(reading_order)
    key_rows = _lines(key_entries)
    conventions = _lines(tactile_conventions)

    reading_html = (
        "<ol>\n" + "\n".join(f"<li>{_text(item)}</li>" for item in reading_steps) + "\n</ol>"
        if reading_steps else "<p>Reading order has not been supplied.</p>"
    )
    key_html = (
        "<dl>\n" + "\n".join(
            f"<dt>{_text(entry.split(':', 1)[0].strip())}</dt>"
            f"<dd>{_text(entry.split(':', 1)[1].strip())}</dd>"
            for entry in key_rows if ":" in entry
        ) + "\n</dl>"
        if key_rows else "<p>No key or legend entries have been supplied.</p>"
    )
    conventions_html = (
        "<ul>\n" + "\n".join(f"<li>{_text(item)}</li>" for item in conventions) + "\n</ul>"
        if conventions else "<p>Tactile conventions have not been supplied.</p>"
    )

    label_rows = []
    for index, label in enumerate(labels, start=1):
        source_text = _text(label.get("text", ""))
        confidence = label.get("confidence")
        confidence_text = f"{_text(confidence)}%" if confidence is not None else "Not recorded"
        coordinates = ", ".join(
            str(label.get(key, "")) for key in ("x", "y", "width", "height")
        )
        translation = label.get("ueb_unicode")
        grade = label.get("ueb_grade", ueb_grade)
        braille = (
            f'<span class="braille" role="img" aria-label="Unicode Braille translation, UEB Grade {_text(grade)}">'
            f'{_text(translation)}</span>'
            if isinstance(translation, str) and translation
            else "Not translated"
        )
        ascii_text = _text(label.get("braille_ascii", "")) or "Not available"
        label_rows.append(
            "<tr>"
            f"<th scope=\"row\">{index}</th>"
            f"<td>{source_text}</td>"
            f"<td>{confidence_text}</td>"
            f"<td>{_text(coordinates)}</td>"
            f"<td>{braille}<br><span class=\"small\">Braille ASCII: <code>{ascii_text}</code></span></td>"
            "</tr>"
        )
    labels_html = (
        '<table><caption>Reviewed source labels and saved UEB translations</caption>'
        "<thead><tr><th scope=\"col\">Number</th><th scope=\"col\">Source text</th>"
        "<th scope=\"col\">OCR confidence</th><th scope=\"col\">Normalized analysis-image box (x, y, width, height; pixels)</th>"
        "<th scope=\"col\">UEB translation</th></tr></thead>"
        f"<tbody>{''.join(label_rows)}</tbody></table>"
        if label_rows else "<p>No reviewed source labels are recorded.</p>"
    )

    run_rows = []
    for index, run in enumerate(runs, start=1):
        accessible_name = run["aria_label"] or f"Braille text run {index}"
        run_rows.append(
            "<li>"
            f"<strong>{_text(accessible_name)}</strong>: "
            f'<span class="braille" role="img" aria-label="Unicode Braille cell sequence">{_text(run["braille"])}</span>'
            f" <span class=\"small\">(SVG element: <code>{_text(run['id'] or 'unidentified')}</code>)</span>"
            "</li>"
        )
    braille_html = (
        "<ol>\n" + "\n".join(run_rows) + "\n</ol>"
        if run_rows else "<p>The SVG contains no Unicode Braille text in its designated Braille label layer.</p>"
    )

    grade_text = f"UEB Grade {ueb_grade}" if ueb_grade in (1, 2) else "Not selected"
    overview_html = (
        f"<p>{_text(overview).replace(chr(10), '<br>')}</p>"
        if overview.strip() else "<p>Overview not supplied.</p>"
    )
    long_description_html = (
        "\n".join(f"<p>{_text(part)}</p>" for part in long_description.split("\n\n") if part.strip())
        if long_description.strip() else "<p>Long description not supplied.</p>"
    )
    safe_title = _text(title.strip() or f"Tactile graphic — Figure {figure_number}")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe_title} — Accessible companion document</title>
<style>
:root {{ color-scheme: light; font-family: system-ui, sans-serif; line-height: 1.55; color: #202124; background: #fff; }}
body {{ max-width: 72rem; margin: 0 auto; padding: 1.5rem; }}
h1, h2 {{ line-height: 1.2; }}
a {{ color: #174ea6; }}
table {{ border-collapse: collapse; width: 100%; margin-block: 1rem; }}
caption {{ text-align: left; font-weight: 700; padding: .5rem 0; }}
th, td {{ border: 1px solid #666; padding: .55rem; text-align: left; vertical-align: top; }}
th {{ background: #eee; }}
.braille {{ font-size: 1.35rem; letter-spacing: .12em; }}
.small {{ font-size: .9rem; }}
:focus-visible {{ outline: 3px solid #174ea6; outline-offset: 3px; }}
@media print {{ body {{ max-width: none; padding: 0; }} a {{ color: inherit; text-decoration: none; }} }}
</style>
</head>
<body>
<a href="#main-content">Skip to main content</a>
<header>
<h1>{safe_title}</h1>
<p><strong>Figure:</strong> {_text(figure_number)} · <strong>Source file:</strong> {_text(source_name)}</p>
<p><strong>Transcription status:</strong> Draft for qualified review; not emboss-ready or certified.</p>
<p><strong>UEB grade selected in the application:</strong> {_text(grade_text)}</p>
</header>
<nav aria-label="Companion document sections">
<h2>Contents</h2>
<ul>
<li><a href="#overview">Overview</a></li>
<li><a href="#long-description">Long description</a></li>
<li><a href="#reading-order">Reading order</a></li>
<li><a href="#key">Key and legend</a></li>
<li><a href="#tactile-conventions">Tactile conventions</a></li>
<li><a href="#labels">Reviewed labels and translations</a></li>
<li><a href="#svg-braille">Braille labels in the SVG</a></li>
</ul>
</nav>
<main id="main-content">
<section aria-labelledby="overview"><h2 id="overview">Overview</h2>{overview_html}</section>
<section aria-labelledby="long-description"><h2 id="long-description">Long description</h2>{long_description_html}</section>
<section aria-labelledby="reading-order"><h2 id="reading-order">Reading order</h2>{reading_html}</section>
<section aria-labelledby="key"><h2 id="key">Key and legend</h2>{key_html}</section>
<section aria-labelledby="tactile-conventions"><h2 id="tactile-conventions">Tactile conventions</h2>{conventions_html}</section>
<section aria-labelledby="labels"><h2 id="labels">Reviewed labels and translations</h2>{labels_html}</section>
<section aria-labelledby="svg-braille"><h2 id="svg-braille">Braille labels in the SVG</h2>{braille_html}</section>
</main>
<footer>
<h2>Production and review notice</h2>
<p>Verify the description, reading order, keys, source labels, UEB transcription, Braille ASCII, and tactile conventions against the final SVG and original source. Machine translation is a draft only. Qualified transcription review, physical proofing, and tactile-reader evaluation remain necessary. This document does not establish BANA compliance.</p>
</footer>
</body>
</html>
"""
