from app.semantic import _add_ocr_overlap_hints, _normalize_regions


def test_florence_regions_are_clipped_and_marked_unverified():
    regions = _normalize_regions(
        {
            "labels": ["  left   ventricle ", "invalid", ""],
            "bboxes": [[-10, 4, 50, 40], [20, 20, 20, 30], [1, 1, 5, 5]],
        },
        width=100,
        height=80,
    )

    assert len(regions) == 1
    assert regions[0]["description"] == "left ventricle"
    assert regions[0]["bbox"] == {"x": 0.0, "y": 4.0, "width": 50.0, "height": 36.0}
    assert regions[0]["review_status"] == "unverified"


def test_ocr_overlap_is_only_a_geometric_hint():
    regions = _normalize_regions(
        {"labels": ["a chamber"], "bboxes": [[10, 10, 60, 60]]},
        width=100,
        height=100,
    )
    _add_ocr_overlap_hints(
        regions,
        [{"text": "Left ventricle", "x": 20, "y": 20, "width": 15, "height": 8}],
    )

    assert regions[0]["ocr_overlap_hints"][0]["text"] == "Left ventricle"
    assert "not a confirmed" in regions[0]["ocr_overlap_hints"][0]["basis"]


def test_ocr_nonoverlap_does_not_create_hint():
    regions = _normalize_regions(
        {"labels": ["a chamber"], "bboxes": [[10, 10, 60, 60]]},
        width=100,
        height=100,
    )
    _add_ocr_overlap_hints(
        regions,
        [{"text": "Distant label", "x": 80, "y": 80, "width": 10, "height": 8}],
    )

    assert regions[0]["ocr_overlap_hints"] == []


def test_region_limit_counts_only_valid_normalized_regions():
    from app.semantic import _MAX_REGIONS

    labels = [""] + [f"region {i}" for i in range(_MAX_REGIONS + 2)]
    boxes = [[0, 0, 0, 0]] + [[i, 1, i + 1, 2] for i in range(_MAX_REGIONS + 2)]
    regions = _normalize_regions({"labels": labels, "bboxes": boxes}, 1000, 100)

    assert len(regions) == _MAX_REGIONS
    assert regions[-1]["description"] == f"region {_MAX_REGIONS - 1}"


def test_florence_inference_pipeline_runs_with_mocked_runtime(tmp_path, monkeypatch):
    import sys
    from contextlib import nullcontext
    from types import ModuleType

    from PIL import Image

    from app import semantic

    source = tmp_path / "source.png"
    Image.new("RGB", (40, 30), "white").save(source)

    class FakeTensor:
        def to(self, _device):
            return self

    class FakeProcessor:
        def __call__(self, **kwargs):
            assert kwargs["text"] == semantic.TASK
            return {"input_ids": FakeTensor(), "pixel_values": FakeTensor()}

        def batch_decode(self, _generated, **_kwargs):
            return ["decoded"]

        def post_process_generation(self, _decoded, **_kwargs):
            return {
                semantic.TASK: {
                    "labels": ["region"],
                    "bboxes": [[2, 3, 20, 18]],
                }
            }

    class FakeModel:
        device = "cpu"

        def generate(self, **kwargs):
            assert isinstance(kwargs["input_ids"], FakeTensor)
            assert isinstance(kwargs["pixel_values"], FakeTensor)
            return ["generated"]

    torch = ModuleType("torch")
    torch.inference_mode = nullcontext
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setattr(semantic, "_load_model", lambda: (FakeProcessor(), FakeModel()))

    result = semantic.analyze_semantics(source)

    assert result["status"] == "complete"
    assert result["regions"][0]["description"] == "region"
    assert result["image_dimensions"] == {"width": 40, "height": 30}
    assert result["review_required"] is True


def test_florence_loader_pins_model_and_processor_to_reviewed_revision(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace
    from unittest.mock import patch

    from app import semantic

    calls = []

    class FakeModel:
        def to(self, _device):
            return self

        def eval(self):
            return None

    class FakeLoader:
        @staticmethod
        def from_pretrained(model_id, **kwargs):
            calls.append((model_id, kwargs))
            if len(calls) == 1:
                return FakeModel()
            return object()

    torch = ModuleType("torch")
    torch.float32 = "float32"
    transformers = ModuleType("transformers")
    transformers.AutoModelForCausalLM = FakeLoader
    transformers.AutoProcessor = FakeLoader
    dynamic = ModuleType("transformers.dynamic_module_utils")
    dynamic.get_imports = lambda _filename: []
    transformers.dynamic_module_utils = dynamic
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setitem(sys.modules, "transformers.dynamic_module_utils", dynamic)
    monkeypatch.setattr(semantic, "select_torch_device", lambda _torch: "cpu")
    monkeypatch.setattr(semantic, "_MODEL", None)
    monkeypatch.setattr(semantic, "_PROCESSOR", None)
    monkeypatch.setattr("transformers.dynamic_module_utils.get_imports", lambda _filename: [])

    with patch("transformers.dynamic_module_utils.get_imports", lambda _filename: []):
        semantic._load_model()

    assert len(calls) == 2
    assert all(model_id == semantic.MODEL_ID for model_id, _ in calls)
    assert all(kwargs["revision"] == semantic.MODEL_REVISION for _, kwargs in calls)
