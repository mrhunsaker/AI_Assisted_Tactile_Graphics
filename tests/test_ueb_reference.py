"""Reference vectors exercised against the actual Liblouis UEB tables."""
import pytest

from app.ueb import translate_ueb


@pytest.fixture(scope="module", autouse=True)
def require_louis_py():
    pytest.importorskip("louis_py")


@pytest.mark.parametrize(
    ("source", "grade", "unicode_braille", "braille_ascii"),
    [
        ("hello", 1, "⠓⠑⠇⠇⠕", "hello"),
        ("12", 1, "⠼⠁⠃", "#ab"),
        ("hi.", 1, "⠓⠊⠲", "hi."),
        ("the", 2, "⠮", "!"),
    ],
)
def test_liblouis_ueb_reference_vectors(source, grade, unicode_braille, braille_ascii):
    result = translate_ueb(source, grade)
    assert result["unicode_braille"] == unicode_braille
    assert result["braille_ascii"] == braille_ascii
