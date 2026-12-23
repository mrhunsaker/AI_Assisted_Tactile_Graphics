import test from 'node:test';
import assert from 'node:assert/strict';
import { validateTactileSvg } from '../validate-tactile-svg.ts';

const INKSCAPE = 'http://www.inkscape.org/namespaces/inkscape';
const SODIPODI = 'http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd';

const svg = (text) => `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}"><g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text>${text}</text></g></svg>`;

test('rejects malformed XML', () => {
  assert.equal(validateTactileSvg('<broken').valid, false);
});

test('rejects print text', () => {
  const report = validateTactileSvg(svg('ABC'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-03'));
});

test('accepts Unicode Braille patterns', () => {
  const report = validateTactileSvg(svg('⠁⠃⠉'));
  assert.ok(!report.issues.some((issue) => issue.rule_id === 'VR-03'));
});


test('requires all seven editable tactile layers', () => {
  const report = validateTactileSvg(svg('⠁'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-02' && issue.message.includes('Required editable layer is missing')));
});

test('rejects duplicate element identifiers', () => {
  const report = validateTactileSvg(svg('⠁').replace('</g>', '<rect id="same"/><circle id="same"/></g>'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-02' && issue.message.includes('Duplicate SVG element id')));
});

const completeLayers = () => [
  '01_Page_Guides_NonPrinting', '02_Area_Textures', '03_Primary_Lines_And_Axes',
  '04_Lead_Lines', '05_Point_Symbols', '06_Key_Legend_Samples', '07_UEB_Braille_Labels',
].map((name, i) => `<g id="layer-${i}" inkscape:groupmode="layer" inkscape:label="${name}"></g>`).join('');

test('checks nested label clearance against nested transformed obstacles', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g id="l1" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g id="l2" inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g id="l3" inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g transform="translate(1 0)"><rect id="obstacle" x="5" y="5" width="10" height="10"/></g></g>
    <g id="l4" inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g id="l5" inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g id="l6" inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g id="l7" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g><text id="label" x="0" y="10">⠁</text></g></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'label'));
});

test('rejects transformed artwork beyond the physical page', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g id="l1" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g id="l2" inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g id="l3" inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g id="l4" inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g id="l5" inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g id="l6" inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g id="l7" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g transform="translate(95 0)"><rect id="off-page" x="0" y="5" width="10" height="10"/></g></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'off-page'));
});

test('includes nested SVG path geometry in label-clearance checks', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g><path id="path-obstacle" d="M 5 0 L 5 20"/></g></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text id="path-label" x="0" y="10">⠁</text></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'path-label'));
});

test('rejects print text following a nested tspan', () => {
  const source = svg('<tspan>⠁</tspan>PRINT');
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-03'));
});

test('rejects duplicate Inkscape layer labels', () => {
  const source = svg('⠁').replace('</svg>', '<g id="second" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/></svg>');
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-02' && issue.message.includes('Duplicate Inkscape layer label')));
});

test('applies nested transforms to Node label-clearance geometry', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g transform="translate(-10 0)"><rect id="moved-obstacle" x="15" y="5" width="10" height="10"/></g></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text id="transformed-label" x="0" y="10">⠁</text></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'transformed-label'));
});

test('requires physical page dimensions', () => {
  const report = validateTactileSvg(svg('⠁'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.message.includes('positive physical width and height')));
});

test('reports malformed viewBox without throwing', () => {
  const source = svg('⠁').replace('<svg ', '<svg width="100mm" height="100mm" viewBox="0 nope 100 100" ');
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.message.includes('viewBox is malformed')));
});

test('counts nested texture styles toward the component variety cap', () => {
  const fills = ['#111111', '#222222', '#333333', '#444444', '#555555', '#666666']
    .map((fill, i) => `<rect id="nested-${i}" width="20" height="20" fill="${fill}"/>`).join('');
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><g>${fills}</g></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-06' && issue.message.includes('Too many area textures')));
});

test('includes arc path envelopes in Node page-bound checks', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><path id="arc-off-page" d="M 10 10 A 20 20 0 0 1 80 80"/></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'arc-off-page'));
});

test('uses independent scales for preserveAspectRatio none', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 50" preserveAspectRatio="none">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="negative-y" x="10" y="-10" width="10" height="10"/></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'negative-y'));
});

test('reports unsupported preserveAspectRatio values', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 50" preserveAspectRatio="bogus">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.message.includes('preserveAspectRatio')));
});

test('maps viewBox user units independently of physical page units', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="4in" height="4in" viewBox="0 0 1000 1000">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="inside-page" x="400" y="400" width="100" height="100"/></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(!report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'inside-page'));
});

test('maps unitless geometry to CSS pixels when no viewBox exists', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="css-pixel-geometry" x="200" y="10" width="10" height="10"/></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(!report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'css-pixel-geometry'));
});

test('reports malformed path tokens as unverifiable page geometry', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><path id="malformed-path" d="M 0 0 @ L 10 10"/></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'malformed-path'));
});

test('checks vector Braille dots against nearby artwork', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    import test from 'node:test';
import assert from 'node:assert/strict';
import { validateTactileSvg } from '../validate-tactile-svg.ts';

const INKSCAPE = 'http://www.inkscape.org/namespaces/inkscape';
const SODIPODI = 'http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd';

const svg = (text) => `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}"><g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text>${text}</text></g></svg>`;

test('rejects malformed XML', () => {
  assert.equal(validateTactileSvg('<broken').valid, false);
});

test('rejects print text', () => {
  const report = validateTactileSvg(svg('ABC'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-03'));
});

test('accepts Unicode Braille patterns', () => {
  const report = validateTactileSvg(svg('⠁⠃⠉'));
  assert.ok(!report.issues.some((issue) => issue.rule_id === 'VR-03'));
});


test('requires all seven editable tactile layers', () => {
  const report = validateTactileSvg(svg('⠁'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-02' && issue.message.includes('Required editable layer is missing')));
});

test('rejects duplicate element identifiers', () => {
  const report = validateTactileSvg(svg('⠁').replace('</g>', '<rect id="same"/><circle id="same"/></g>'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-02' && issue.message.includes('Duplicate SVG element id')));
});

const completeLayers = () => [
  '01_Page_Guides_NonPrinting', '02_Area_Textures', '03_Primary_Lines_And_Axes',
  '04_Lead_Lines', '05_Point_Symbols', '06_Key_Legend_Samples', '07_UEB_Braille_Labels',
].map((name, i) => `<g id="layer-${i}" inkscape:groupmode="layer" inkscape:label="${name}"></g>`).join('');

test('checks nested label clearance against nested transformed obstacles', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g id="l1" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g id="l2" inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g id="l3" inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g transform="translate(1 0)"><rect id="obstacle" x="5" y="5" width="10" height="10"/></g></g>
    <g id="l4" inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g id="l5" inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g id="l6" inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g id="l7" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g><text id="label" x="0" y="10">⠁</text></g></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'label'));
});

test('rejects transformed artwork beyond the physical page', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g id="l1" inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g id="l2" inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g id="l3" inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g id="l4" inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g id="l5" inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g id="l6" inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g id="l7" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g transform="translate(95 0)"><rect id="off-page" x="0" y="5" width="10" height="10"/></g></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'off-page'));
});

test('includes nested SVG path geometry in label-clearance checks', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g><path id="path-obstacle" d="M 5 0 L 5 20"/></g></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text id="path-label" x="0" y="10">⠁</text></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'path-label'));
});

test('rejects print text following a nested tspan', () => {
  const source = svg('<tspan>⠁</tspan>PRINT');
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-03'));
});

test('rejects duplicate Inkscape layer labels', () => {
  const source = svg('⠁').replace('</svg>', '<g id="second" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/></svg>');
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-02' && issue.message.includes('Duplicate Inkscape layer label')));
});

test('applies nested transforms to Node label-clearance geometry', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><g transform="translate(-10 0)"><rect id="moved-obstacle" x="15" y="5" width="10" height="10"/></g></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><text id="transformed-label" x="0" y="10">⠁</text></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'transformed-label'));
});

test('requires physical page dimensions', () => {
  const report = validateTactileSvg(svg('⠁'));
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.message.includes('positive physical width and height')));
});

test('reports malformed viewBox without throwing', () => {
  const source = svg('⠁').replace('<svg ', '<svg width="100mm" height="100mm" viewBox="0 nope 100 100" ');
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.message.includes('viewBox is malformed')));
});

test('counts nested texture styles toward the component variety cap', () => {
  const fills = ['#111111', '#222222', '#333333', '#444444', '#555555', '#666666']
    .map((fill, i) => `<rect id="nested-${i}" width="20" height="20" fill="${fill}"/>`).join('');
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><g>${fills}</g></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-06' && issue.message.includes('Too many area textures')));
});

test('includes arc path envelopes in Node page-bound checks', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><path id="arc-off-page" d="M 10 10 A 20 20 0 0 1 80 80"/></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'arc-off-page'));
});

test('uses independent scales for preserveAspectRatio none', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 50" preserveAspectRatio="none">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="negative-y" x="10" y="-10" width="10" height="10"/></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'negative-y'));
});

test('reports unsupported preserveAspectRatio values', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 50" preserveAspectRatio="bogus">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.message.includes('preserveAspectRatio')));
});

test('maps viewBox user units independently of physical page units', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="4in" height="4in" viewBox="0 0 1000 1000">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="inside-page" x="400" y="400" width="100" height="100"/></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(!report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'inside-page'));
});

test('maps unitless geometry to CSS pixels when no viewBox exists', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="css-pixel-geometry" x="200" y="10" width="10" height="10"/></g>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(!report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'css-pixel-geometry'));
});

test('reports malformed path tokens as unverifiable page geometry', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"><path id="malformed-path" d="M 0 0 @ L 10 10"/></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"/>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-09' && issue.element_id === 'malformed-path'));
});

test('checks vector Braille dots against nearby artwork', () => {
  const source = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="${INKSCAPE}" xmlns:sodipodi="${SODIPODI}" width="100mm" height="100mm" viewBox="0 0 100 100">
    <g inkscape:groupmode="layer" inkscape:label="01_Page_Guides_NonPrinting"/>
    <g inkscape:groupmode="layer" inkscape:label="03_Primary_Lines_And_Axes"/>
    <g inkscape:groupmode="layer" inkscape:label="02_Area_Textures"><rect id="near-vector-braille" x="12" y="9" width="10" height="4"/></g>
    <g inkscape:groupmode="layer" inkscape:label="04_Lead_Lines"/>
    <g inkscape:groupmode="layer" inkscape:label="05_Point_Symbols"/>
    <g inkscape:groupmode="layer" inkscape:label="06_Key_Legend_Samples"/>
    <g inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels"><g id="vector-label" data-braille-text="a"><circle cx="10" cy="10" r="1"/></g></g>
  </svg>`;
  const report = validateTactileSvg(source);
  assert.ok(report.issues.some((issue) => issue.rule_id === 'VR-05' && issue.element_id === 'vector-label' && issue.details?.against_element_id === 'near-vector-braille'), JSON.stringify(report.issues));
});
