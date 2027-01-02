"""Standards-table-backed Unified English Braille translation.

Translation is opt-in and requires the separately installed louis-py/liblouis
runtime. Source labels remain authoritative; translated output is always a
human-review draft and is never represented as certified transcription.
"""
from __future__ import annotations  # noqa: I001

from functools import lru_cache
from typing import Any


MAX_LABEL_LENGTH = 500
TABLES = {1: "en-ueb-g1.ctb", 2: "en-ueb-g2.ctb"}
DISPLAY_TABLE = "en-us-brf.dis"


@lru_cache(maxsize=2)
def _translators(grade: int):
    """Compile and cache UEB Unicode and Braille ASCII translators per grade."""
    try:
        from louis_py import BrailleEncoding, Direction, Translator
    except ImportError as exc:
        raise RuntimeError(
            "UEB translation is an optional dependency. Install it with "
            "uv pip install -r requirements-ueb.txt after uv sync."
        ) from exc

    table = TABLES[grade]
    try:
        unicode_translator = Translator([table], Direction.FORWARD)
        ascii_translator = Translator(
            [table],
            Direction.FORWARD,
            braille_encoding=BrailleEncoding(DISPLAY_TABLE),
        )
    except Exception as exc:
        raise RuntimeError(
            f"Could not load the Liblouis {table} translation tables: {exc}"
        ) from exc
    return unicode_translator, ascii_translator


def validate_ueb_input(text: Any, grade: Any) -> tuple[str, int]:
    """Validate one source label and an explicitly selected UEB grade."""
    if isinstance(grade, bool) or grade not in (1, 2, "1", "2"):
        raise ValueError("UEB grade must be explicitly set to Grade 1 or Grade 2.")
    selected_grade = int(grade)
    if not isinstance(text, str):
        raise TypeError("UEB source text must be a string.")
    source = " ".join(text.split())
    if not source or len(source) > MAX_LABEL_LENGTH:
        raise ValueError("UEB source text must contain 1–500 characters.")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in source):
        raise ValueError("UEB source text contains unsupported control characters.")
    return source, selected_grade


def translate_ueb(text: str, grade: int | str) -> dict[str, Any]:
    """Translate source text using the selected Liblouis UEB table.

    Both outputs represent the same translation: Unicode Braille patterns for
    display and six-dot Braille ASCII for BRF-oriented workflows.
    """
    source, selected_grade = validate_ueb_input(text, grade)
    unicode_translator, ascii_translator = _translators(selected_grade)
    try:
        unicode_braille = unicode_translator.translate(source)
        braille_ascii = ascii_translator.translate(source)
    except Exception as exc:
        raise ValueError(f"UEB translation failed: {exc}") from exc
    if not unicode_braille or not any("\u2800" <= char <= "\u28ff" for char in unicode_braille):
        raise ValueError("UEB translator returned no Unicode Braille cells.")
    if any(not ("\u2800" <= char <= "\u28ff" or char.isspace()) for char in unicode_braille):
        raise ValueError("UEB translator returned characters outside the Unicode Braille block.")
    if not braille_ascii or any(not 32 <= ord(char) <= 126 for char in braille_ascii):
        raise ValueError("UEB translator returned invalid Braille ASCII output.")
    return {
        "source_text": source,
        "grade": selected_grade,
        "table": TABLES[selected_grade],
        "unicode_braille": unicode_braille,
        "braille_ascii": braille_ascii,
    }


def translate_reviewed_labels(
    labels: list[dict[str, Any]], grade: int | str
) -> list[dict[str, Any]]:
    """Translate accepted labels, preserving rejected labels and all source metadata."""
    _, selected_grade = validate_ueb_input("validation", grade)
    translated: list[dict[str, Any]] = []
    for label in labels:
        item = dict(label)
        if item.get("accepted", True) and str(item.get("text", "")).strip():
            result = translate_ueb(str(item["text"]), selected_grade)
            item.update(
                ueb_grade=result["grade"],
                ueb_table=result["table"],
                ueb_unicode=result["unicode_braille"],
                braille_ascii=result["braille_ascii"],
            )
        else:
            item.pop("ueb_grade", None)
            item.pop("ueb_table", None)
            item.pop("ueb_unicode", None)
            item.pop("braille_ascii", None)
        translated.append(item)
    return translated


def clear_translator_cache() -> None:
    """Clear compiled table objects, primarily for tests and explicit reloads."""
    _translators.cache_clear()
