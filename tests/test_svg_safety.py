import pytest

from app.svg_safety import validate_svg_safety


def test_safe_svg_is_accepted():
    validate_svg_safety('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0 L1 1"/></svg>')


@pytest.mark.parametrize("svg, message", [
    ('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', "Active SVG"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect onclick="alert(1)"/></svg>', "event-handler"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/x.png"/></svg>', "External SVG"),
])
def test_active_or_external_svg_is_rejected(svg, message):
    with pytest.raises(ValueError, match=message):
        validate_svg_safety(svg)
