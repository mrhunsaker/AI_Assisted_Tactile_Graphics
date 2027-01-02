import pytest

from app.label_editor import (
    add_label,
    export_reviewed_labels,
    remove_label,
    update_label,
)


def test_add_manual_label_without_ocr_and_associate_region():
    labels = add_label(
        [],
        {
            "text": " Left   ventricle ",
            "x": 10,
            "y": 20,
            "width": 80,
            "height": 30,
            "region_id": "region-1",
        },
        image_width=200,
        image_height=100,
    )
    assert labels == [
        {
            "text": "Left ventricle",
            "x": 10.0,
            "y": 20.0,
            "width": 80.0,
            "height": 30.0,
            "confidence": None,
            "accepted": True,
            "region_id": "region-1",
            "source": "manual",
            "id": "manual-1",
        }
    ]


def test_update_text_position_acceptance_and_preserve_ocr_metadata():
    original = {
        "id": "ocr-1",
        "text": "old",
        "x": 5,
        "y": 6,
        "width": 30,
        "height": 10,
        "confidence": 98.5,
        "accepted": True,
        "quad": [[5, 6], [35, 6], [35, 16], [5, 16]],
    }
    labels = update_label(
        [original],
        0,
        {"text": "corrected", "x": 8, "accepted": False, "region_id": "region-2"},
        image_width=100,
        image_height=50,
    )
    assert labels[0]["text"] == "corrected"
    assert labels[0]["x"] == 8
    assert labels[0]["accepted"] is False
    assert labels[0]["region_id"] == "region-2"
    assert labels[0]["quad"] == [[8.0, 6.0], [38.0, 6.0], [38.0, 16.0], [8.0, 16.0]]
    assert labels[0]["confidence"] == 98.5
    assert original["text"] == "old"


@pytest.mark.parametrize(
    "changes",
    [
        {"text": "   "},
        {"x": -1},
        {"x": 99, "width": 2},
        {"y": 49, "height": 2},
        {"width": 0},
        {"height": float("inf")},
        {"x": float("nan")},
    ],
)
def test_update_rejects_invalid_text_and_geometry(changes):
    label = {
        "text": "valid",
        "x": 10,
        "y": 10,
        "width": 20,
        "height": 10,
        "confidence": 90,
        "accepted": True,
    }
    with pytest.raises(ValueError):
        update_label([label], 0, changes, image_width=100, image_height=50)


def test_manual_label_ids_do_not_collide_after_removal():
    first = add_label([], {
        "text": "first", "x": 0, "y": 0, "width": 10, "height": 10,
    }, image_width=100, image_height=50)
    second = add_label(first, {
        "text": "second", "x": 10, "y": 0, "width": 10, "height": 10,
    }, image_width=100, image_height=50)
    after_remove = remove_label(second, 0)
    third = add_label(after_remove, {
        "text": "third", "x": 20, "y": 0, "width": 10, "height": 10,
    }, image_width=100, image_height=50)
    assert [label["id"] for label in third] == ["manual-2", "manual-1"]


def test_remove_and_export_only_accepted_nonempty_labels():
    labels = [
        {"text": "included", "accepted": True, "x": 1},
        {"text": "excluded", "accepted": False, "x": 2},
        {"text": "  ", "accepted": True, "x": 3},
    ]
    assert export_reviewed_labels(labels) == [{"text": "included", "x": 1}]
    assert remove_label(labels, 1) == [labels[0], labels[2]]
    with pytest.raises(IndexError):
        remove_label(labels, 5)


def test_label_limit_is_enforced():
    labels = [
        {
            "id": f"ocr-{i}", "text": "x", "x": 0, "y": 0,
            "width": 1, "height": 1, "accepted": True,
        }
        for i in range(200)
    ]
    with pytest.raises(ValueError, match="maximum of 200"):
        add_label(
            labels,
            {"text": "overflow", "x": 0, "y": 0, "width": 1, "height": 1},
            image_width=10,
            image_height=10,
        )


def test_text_or_acceptance_changes_invalidate_saved_ueb_translation():
    label = {
        "id": "label-1",
        "text": "artery",
        "x": 1, "y": 2, "width": 30, "height": 10,
        "accepted": True,
        "ueb_grade": 2,
        "ueb_table": "en-ueb-g2.ctb",
        "ueb_unicode": "⠜⠞⠑⠗⠽",
        "braille_ascii": "ARTY",
    }
    moved = update_label(
        [label], 0, {"x": 3},
        image_width=100, image_height=50,
    )[0]
    assert moved["ueb_unicode"] == label["ueb_unicode"]
    edited = update_label(
        [label], 0, {"text": "vein"},
        image_width=100, image_height=50,
    )[0]
    assert "ueb_unicode" not in edited
    excluded = update_label(
        [label], 0, {"accepted": False},
        image_width=100, image_height=50,
    )[0]
    assert "ueb_unicode" not in excluded
