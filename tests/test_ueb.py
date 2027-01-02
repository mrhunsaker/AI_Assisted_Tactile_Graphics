import sys
from types import ModuleType
from typing import ClassVar

import pytest

from app.ueb import (
    clear_translator_cache,
    translate_reviewed_labels,
    translate_ueb,
    validate_ueb_input,
)


class FakeEncoding:
    def __init__(self, table):
        self.table = table


class FakeTranslator:
    calls: ClassVar[list] = []

    def __init__(self, tables, direction, *, braille_encoding=None):
        self.tables = tables
        self.direction = direction
        self.encoding = braille_encoding
        self.calls.append((tables, direction, braille_encoding))

    def translate(self, text):
        return "⠓⠑⠇⠇⠕" if self.encoding is None else "hello"


class FakeDirection:
    FORWARD = "forward"


@pytest.fixture
def fake_louis(monkeypatch):
    module = ModuleType("louis_py")
    module.BrailleEncoding = FakeEncoding
    module.Direction = FakeDirection
    module.Translator = FakeTranslator
    FakeTranslator.calls = []
    monkeypatch.setitem(sys.modules, "louis_py", module)
    clear_translator_cache()
    yield
    clear_translator_cache()


@pytest.mark.parametrize(
    ("grade", "table"),
    [(1, "en-ueb-g1.ctb"), ("2", "en-ueb-g2.ctb")],
)
def test_translates_unicode_and_braille_ascii_with_explicit_grade(fake_louis, grade, table):
    result = translate_ueb("hello", grade)
    assert result == {
        "source_text": "hello",
        "grade": int(grade),
        "table": table,
        "unicode_braille": "⠓⠑⠇⠇⠕",
        "braille_ascii": "hello",
    }
    assert len(FakeTranslator.calls) == 2
    assert FakeTranslator.calls[0][0] == [table]
    assert FakeTranslator.calls[1][2].table == "en-us-brf.dis"


def test_compiles_each_grade_once_and_reuses_translators(fake_louis):
    translate_ueb("first", 1)
    translate_ueb("second", 1)
    assert len(FakeTranslator.calls) == 2


@pytest.mark.parametrize("grade", [0, 3, None, True, "grade 2"])
def test_rejects_implicit_or_unsupported_grade(grade):
    with pytest.raises(ValueError, match="Grade 1 or Grade 2"):
        validate_ueb_input("hello", grade)


@pytest.mark.parametrize("text", ["", "   ", "x" * 501, "hello\x00world"])
def test_rejects_invalid_source_text(text):
    with pytest.raises(ValueError):
        validate_ueb_input(text, 1)


def test_rejects_non_string_source_text():
    with pytest.raises(TypeError, match="must be a string"):
        validate_ueb_input(None, 1)


def test_translation_preserves_source_label_metadata_and_skips_rejected_labels(fake_louis):
    labels = [
        {"id": "a", "text": "hello", "accepted": True, "region_id": "region-1"},
        {"id": "b", "text": "rejected", "accepted": False, "ueb_unicode": "stale"},
    ]
    result = translate_reviewed_labels(labels, 2)
    assert result[0]["ueb_grade"] == 2
    assert result[0]["ueb_unicode"] == "⠓⠑⠇⠇⠕"
    assert result[0]["braille_ascii"] == "hello"
    assert result[0]["region_id"] == "region-1"
    assert "ueb_unicode" not in result[1]
    assert labels[0] == {
        "id": "a", "text": "hello", "accepted": True, "region_id": "region-1"
    }


def test_missing_optional_dependency_has_install_guidance(monkeypatch):
    monkeypatch.setitem(sys.modules, "louis_py", None)
    clear_translator_cache()
    with pytest.raises(RuntimeError, match="requirements-ueb.txt"):
        translate_ueb("hello", 1)
    clear_translator_cache()
