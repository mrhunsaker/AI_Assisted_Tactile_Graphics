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
