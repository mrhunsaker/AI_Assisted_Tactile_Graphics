"""Tests for physical page and output-device profiles."""
import pytest

from app.output_profiles import build_output_config


def test_default_is_letter_swell_paper():
    config = build_output_config()
    assert config["page_width_mm"] == pytest.approx(215.9)
    assert config["page_height_mm"] == pytest.approx(279.4)
    assert config["device_profile"] == "swell"
    assert config["index_braille_size_mm"] is None


def test_11_5_by_11_page_is_292_1_by_279_4_mm():
    config = build_output_config(paper_size="11_5x11")
    assert config["page_width_mm"] == pytest.approx(292.1)
    assert config["page_height_mm"] == pytest.approx(279.4)


def test_viewplus_delta_profile_uses_published_resolution_and_minimum_spacing():
    config = build_output_config(device_profile="viewplus_delta")
    assert config["coordinate_resolution_mm"] == pytest.approx(0.254)
    assert config["minimum_graphic_dot_spacing_mm"] == pytest.approx(25.4 / 17)


def test_index_profile_exposes_braille_font_sizes_without_claiming_dot_spacing():
    config = build_output_config(device_profile="index_basic_d_v5", index_braille_size_mm=3.2)
    assert config["coordinate_resolution_mm"] == pytest.approx(0.0508)
    assert config["minimum_graphic_dot_spacing_mm"] is None
    assert config["index_braille_size_mm"] == 3.2


def test_invalid_index_braille_size_is_rejected():
    with pytest.raises(ValueError, match="Index Basic-D V5"):
        build_output_config(device_profile="index_basic_d_v5", index_braille_size_mm=2.7)


def test_viewplus_braille_standard_is_configurable():
    config = build_output_config(
        device_profile="viewplus_delta",
        viewplus_braille_standard="Marburg Medium",
    )
    assert config["viewplus_braille_standard"] == "Marburg Medium"
