from io import BytesIO

import pytest
from PIL import Image

from app.batch_workflow import expand_batch_documents, update_page_result
from app.input_formats import InputFormatError


def png(color: str = "red") -> bytes:
    output = BytesIO()
    Image.new("RGB", (12, 9), color).save(output, format="PNG")
    return output.getvalue()


def test_batch_expansion_preserves_document_and_page_order():
    result = expand_batch_documents([
        ("first.png", png("red")),
        ("second.png", png("blue")),
    ])
    assert [page.batch_index for page in result.pages] == [0, 1]
    assert [page.source_name for page in result.pages] == ["first.png", "second.png"]
    assert [page.page_index for page in result.pages] == [0, 0]
    assert result.errors == []


def test_bad_document_is_isolated_from_valid_documents():
    result = expand_batch_documents([
        ("bad.png", b"not an image"),
        ("good.png", png()),
    ])
    assert len(result.pages) == 1
    assert result.pages[0].source_name == "good.png"
    assert len(result.errors) == 1
    assert result.errors[0].source_name == "bad.png"


def test_empty_and_oversized_document_lists_are_rejected():
    with pytest.raises(InputFormatError):
        expand_batch_documents([])
    with pytest.raises(InputFormatError):
        expand_batch_documents([("x.png", png())] * 51)


@pytest.mark.parametrize("record", [
    "not-a-pair",
    ("name-only.png",),
    ("too", "many", "values"),
    (None, png()),
    ("", png()),
    ("   ", png()),
    ("bad\x00name.png", png()),
    ("x" * 256 + ".png", png()),
    ("image.png", bytearray(png())),
    ("image.png", None),
])
def test_malformed_batch_records_are_rejected_before_decoding(record):
    with pytest.raises(InputFormatError):
        expand_batch_documents([record])


def test_page_result_keeps_independent_settings_and_result_metadata():
    page = expand_batch_documents([("page.png", png())]).pages[0]
    update_page_result(
        page,
        settings={"paper_size": "letter"},
        svg="<svg/>",
        svg_valid=True,
        iteration=2,
        provenance={"route": "llm"},
    )
    assert page.settings == {"paper_size": "letter"}
    assert page.result["svg"] == "<svg/>"
    assert page.result["iteration"] == 2
    assert page.result["provenance"] == {"route": "llm"}


def test_page_result_updates_dictionary_backed_ui_record():
    page = {"settings": {}, "result": {}}
    update_page_result(
        page,
        settings={"paper_size": "letter"},
        svg="<svg/>",
        svg_valid=True,
        iteration=1,
        provenance={"route": "slimsam"},
        parity_clear=False,
    )
    assert page["settings"]["paper_size"] == "letter"
    assert page["result"]["svg"] == "<svg/>"
    assert page["result"]["parity_clear"] is False
