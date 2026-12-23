"""Tests for physical page and output-device profiles."""
import pytest

from app.output_profiles import apply_output_calibration, build_output_config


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



def test_manual_calibration_settings_are_validated_and_returned():
    config = build_output_config(
        calibration_scale_x_pct=99.5,
        calibration_scale_y_pct=100.8,
        calibration_offset_x_mm=1.2,
        calibration_offset_y_mm=-0.4,
        minimum_feature_spacing_mm=2.0,
        braille_dot_pitch_mm=2.7,
        braille_dot_radius_mm=0.65,
    )
    assert config["calibration_scale_x_pct"] == pytest.approx(99.5)
    assert config["calibration_offset_y_mm"] == pytest.approx(-0.4)
    assert config["minimum_feature_spacing_mm"] == pytest.approx(2.0)
    assert config["braille_dot_pitch_mm"] == pytest.approx(2.7)


def test_manual_calibration_preserves_top_level_layer_structure():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="100mm" height="50mm"><g id="layer-one" inkscape:groupmode="layer" inkscape:label="01_Test"><rect width="10" height="10"/></g></svg>'
    config = build_output_config(
        calibration_scale_x_pct=98.0,
        calibration_scale_y_pct=101.0,
        calibration_offset_x_mm=1.5,
        calibration_offset_y_mm=-0.5,
    )
    calibrated = apply_output_calibration(svg, config)
    assert 'id="manual-output-calibration"' not in calibrated
    assert 'translate(5.6693 -1.8898) scale(0.980000 1.010000)' in calibrated
    assert calibrated.count('inkscape:groupmode="layer"') == 1
    assert calibrated.index('transform="translate') < calibrated.index('<g id="layer-one"')
    assert 'transform="translate' not in calibrated[calibrated.index('<g id="layer-one"'):]
    assert calibrated.endswith("</g></svg>")


def test_default_calibration_leaves_svg_unchanged():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
    assert apply_output_calibration(svg, build_output_config()) == svg


@pytest.mark.parametrize(
    "kwargs",
    [
        {"calibration_scale_x_pct": 151},
        {"calibration_offset_y_mm": -26},
        {"minimum_feature_spacing_mm": 0.2},
        {"braille_dot_pitch_mm": 1.0},
        {"margin_x_mm": -1},
    ],
)
def test_out_of_range_manual_calibration_is_rejected(kwargs):
    with pytest.raises(ValueError):
        build_output_config(**kwargs)


@pytest.mark.parametrize(
    "key,value",
    [
        ("calibration_scale_x_pct", float("nan")),
        ("calibration_scale_y_pct", float("inf")),
        ("calibration_offset_x_mm", float("-inf")),
        ("calibration_scale_x_pct", 151.0),
        ("calibration_offset_y_mm", 26.0),
    ],
)
def test_apply_calibration_rejects_invalid_direct_transform_values(key, value):
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
    with pytest.raises(ValueError, match="Calibration"):
        apply_output_calibration(svg, {key: value})


def test_manual_calibration_does_not_create_non_layer_wrapper():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm"><g id="layer" transform="rotate(0)"><rect width="1" height="1"/></g></svg>'
    calibrated = apply_output_calibration(
        svg,
        build_output_config(calibration_scale_x_pct=99.0),
    )
    assert calibrated.count("<g ") == 1
    assert 'transform="translate(0.0000 0.0000) scale(0.990000 1.000000)"' in calibrated
    assert 'transform="rotate(0)"' in calibrated


def test_manual_calibration_uses_root_transform_when_svg_has_no_groups():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'
    calibrated = apply_output_calibration(
        svg,
        build_output_config(calibration_scale_x_pct=99.0),
    )
    assert '<svg xmlns="http://www.w3.org/2000/svg" transform="translate(0.0000 0.0000) scale(0.990000 1.000000)">' in calibrated
    assert "<g " not in calibrated


def test_manual_calibration_transforms_each_self_closing_top_level_layer():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<g id="empty" inkscape:groupmode="layer"/>'
        '<g id="art" inkscape:groupmode="layer"><path d="M0 0"/></g>'
        '<g id="last" inkscape:groupmode="layer"/>'
        '</svg>'
    )
    calibrated = apply_output_calibration(
        svg,
        build_output_config(calibration_scale_y_pct=101.0),
    )
    assert calibrated.count('transform="translate(0.0000 0.0000) scale(1.000000 1.010000)"') == 1
    assert calibrated.count('inkscape:groupmode="layer"') == 3
    assert calibrated.count('<g ') == 3



def test_braille_cell_pitch_is_exposed_in_output_configuration():
    config = build_output_config(braille_cell_pitch_mm=6.2)
    assert config["braille_cell_pitch_mm"] == pytest.approx(6.2)


def test_braille_cell_pitch_must_clear_dot_geometry():
    with pytest.raises(ValueError, match="Braille cell pitch"):
        build_output_config(
            braille_dot_pitch_mm=2.5,
            braille_dot_radius_mm=0.72,
            braille_cell_pitch_mm=3.9,
        )



def test_calibration_applies_to_root_level_artwork_and_layers_once():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="20mm" height="20mm">'
        '<path id="direct-path" d="M0 0 L5 5"/>'
        '<g id="layer" transform="translate(2 3)"><rect width="1" height="1"/></g>'
        '<circle id="direct-circle" cx="8" cy="8" r="1"/>'
        '</svg>'
    )
    calibrated = apply_output_calibration(svg, build_output_config(calibration_scale_x_pct=98.0))
    assert calibrated.count('transform="translate(0.0000 0.0000) scale(0.980000 1.000000)"') == 1
    assert 'id="direct-path"' in calibrated and 'id="direct-circle"' in calibrated
    assert 'id="layer" transform="translate(2 3)"' in calibrated

def test_calibration_does_not_treat_data_transform_as_svg_transform():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" data-transform="keep-me" '
        'width="100mm" height="100mm"><rect width="10" height="10"/></svg>'
    )
    calibrated = apply_output_calibration(
        svg,
        build_output_config(calibration_offset_x_mm=2.0),
    )
    assert 'data-transform="keep-me"' in calibrated
    assert 'transform="translate(7.5591 0.0000) scale(1.000000 1.000000)"' in calibrated

def test_calibration_ignores_svg_markup_inside_xml_comments():
    svg = (
        '<!-- Example only: <svg data-transform="comment"/> -->'
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm">'
        '<rect width="10" height="10"/></svg>'
    )
    calibrated = apply_output_calibration(
        svg,
        build_output_config(calibration_offset_y_mm=1.0),
    )
    assert '<!-- Example only: <svg data-transform="comment"/> -->' in calibrated
    assert calibrated.count('transform="translate(0.0000 3.7795) scale(1.000000 1.000000)"') == 1

def test_calibration_preserves_greater_than_inside_quoted_root_attribute():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" aria-label="input > output" '
        'width="100mm" height="100mm"><rect width="10" height="10"/></svg>'
    )
    calibrated = apply_output_calibration(
        svg,
        build_output_config(calibration_offset_x_mm=1.0),
    )
    assert 'aria-label="input > output"' in calibrated
    assert calibrated.count('transform="translate(3.7795 0.0000) scale(1.000000 1.000000)"') == 1


@pytest.mark.parametrize("value", [None, "not-a-number", float("nan"), float("inf")])
def test_invalid_index_braille_size_types_and_nonfinite_values_raise_value_error(value):
    with pytest.raises(ValueError, match="Index Basic-D V5"):
        build_output_config(device_profile="index_basic_d_v5", index_braille_size_mm=value)


def test_calibration_offsets_are_converted_from_mm_to_outer_svg_css_pixels():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100"><rect width="10" height="10"/></svg>'
    calibrated = apply_output_calibration(
        svg, build_output_config(calibration_offset_x_mm=2.54, calibration_offset_y_mm=1.27)
    )
    assert 'translate(9.6000 4.8000) scale(1.000000 1.000000)' in calibrated


def test_calibration_supports_self_closing_svg_root():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm"/>'
    calibrated = apply_output_calibration(
        svg, build_output_config(calibration_offset_x_mm=1.0)
    )
    assert calibrated.endswith('/>')
    assert 'transform="translate(3.7795 0.0000) scale(1.000000 1.000000)"/>' in calibrated
