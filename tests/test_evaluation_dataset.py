import json

from PIL import Image

from evaluation import generate_fixtures


def test_synthetic_evaluation_fixtures_are_reproducibly_generated(tmp_path, monkeypatch):
    monkeypatch.setattr(generate_fixtures, "OUTPUT", tmp_path)
    generate_fixtures.main()
    paths = sorted(tmp_path.glob("fixture-*.png"))
    assert len(paths) == 3
    for path in paths:
        with Image.open(path) as image:
            assert image.format == "PNG"
            assert image.size == (1000, 800)


def test_evaluation_manifest_is_versioned_and_contains_no_private_data():
    manifest_path = generate_fixtures.ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["dataset"] == "synthetic-tactile-ocr"
    assert manifest["version"] == "1.0.0"
    assert manifest["license"] == "CC0-1.0"
    assert len(manifest["samples"]) == 3
    assert all(sample["expected_text"] for sample in manifest["samples"])
