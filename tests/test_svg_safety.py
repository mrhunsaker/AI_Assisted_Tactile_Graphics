import pytest

from app.svg_safety import validate_svg_safety


def test_safe_svg_is_accepted():
    validate_svg_safety('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0 L1 1"/></svg>')


def test_utf8_bom_svg_is_accepted():
    validate_svg_safety('\ufeff<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0 L1 1"/></svg>')


@pytest.mark.parametrize("svg, message", [
    ('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', "Active SVG"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect onclick="alert(1)"/></svg>', "event-handler"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/x.png"/></svg>', "External SVG"),
])
def test_active_or_external_svg_is_rejected(svg, message):
    with pytest.raises(ValueError, match=message):
        validate_svg_safety(svg)


def test_external_css_import_is_rejected():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><style>@import url(https://example.com/x.css);</style></svg>'
    with pytest.raises(ValueError, match="CSS imports"):
        validate_svg_safety(svg)


def test_external_css_url_is_rejected_even_with_local_reference():
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:url(#local);filter:url(https://example.com/f.svg#f)}</style></svg>'
    with pytest.raises(ValueError, match="External CSS"):
        validate_svg_safety(svg)


@pytest.mark.parametrize("tag", ["animate", "animateTransform", "animateMotion", "animateColor", "discard", "set"])
def test_smil_animation_elements_are_rejected(tag):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"><{tag} attributeName="href" to="https://example.com"/></rect></svg>'
    with pytest.raises(ValueError, match="Active SVG"):
        validate_svg_safety(svg)

def test_external_xml_stylesheet_processing_instruction_is_rejected():
    svg = (
        '<?xml version="1.0"?>'
        '<?xml-stylesheet type="text/css" href="https://example.com/style.css"?>'
        '<svg xmlns="http://www.w3.org/2000/svg"/>'
    )
    with pytest.raises(ValueError, match="External XML stylesheets"):
        validate_svg_safety(svg)


def test_non_declaration_processing_instructions_are_rejected():
    svg = '<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><?custom run?></svg>'
    with pytest.raises(ValueError, match="processing instructions"):
        validate_svg_safety(svg)

@pytest.mark.parametrize(
    "style",
    [
        r"fill:u\72l(https://example.com/remote.svg#paint)",
        "fill:u/**/rl(https://example.com/remote.svg#paint)",
    ],
)
def test_obfuscated_external_css_urls_are_rejected(style):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg"><rect style="{style}"/></svg>'
    with pytest.raises(ValueError, match="External CSS"):
        validate_svg_safety(svg)


def test_xml_base_cannot_rebase_local_fragment_references():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xml:base="https://example.com/remote.svg">'
        '<use href="#local-shape"/></svg>'
    )
    with pytest.raises(ValueError, match="xml:base"):
        validate_svg_safety(svg)

def test_processing_instruction_text_inside_comment_or_cdata_is_not_executable():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<!-- <?custom ignored?> -->'
        '<text><![CDATA[<?custom literal text?>]]></text>'
        '</svg>'
    )
    validate_svg_safety(svg)

@pytest.mark.parametrize(
    "svg",
    [
        '<svg xmlns="http://www.w3.org/2000/svg"><rect style="transform:translate(500px,0)"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><style>@keyframes shift{to{transform:translateX(500px)}} .part{animation:shift 1s}</style><rect class="part"/></svg>',
        r'<svg xmlns="http://www.w3.org/2000/svg"><rect style="tr\61nsform:translateX(500px)"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><rect style="translate:500px 0"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><rect style="rotate:45deg"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><rect style="scale:2"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><rect style="offset-path:path(\'M0 0 L500 0\')"/></svg>',
    ],
)
def test_css_transforms_and_animations_are_rejected(svg):
    with pytest.raises(ValueError, match="CSS transforms and animations"):
        validate_svg_safety(svg)
