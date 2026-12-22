#!/usr/bin/env -S node
/**
 * Standalone & importable validator for BANA 2022 / NLS Spec 800 tactile SVG files.
 * Targets Node.js 24+ (stable TypeScript type stripping; no enum/namespace syntax).
 * Dependency: npm install fast-xml-parser@5.12.1
 */

import { readFileSync } from 'node:fs';
import { basename } from 'node:path';
import { parseArgs } from 'node:util';
import { XMLParser, XMLValidator } from 'fast-xml-parser';

const INKSCAPE_NS = 'http://www.inkscape.org/namespaces/inkscape';
const SODIPODI_NS = 'http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd';
const MM_PER_INCH = 25.4;
const MM_PER_PT = 25.4 / 72.0;
const MM_PER_PX_96 = 25.4 / 96.0;

const BRAILLE_ALLOWED_RE = /^[\u2800-\u283f\s]*$/;
const BRAILLE_TOKEN_RE = /[\u2800-\u283f]+/g;
const LENGTH_RE = /^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|in|pt|px)?\s*$/i;

export type Severity = 'error' | 'warning' | 'info';

export interface ValidationIssue {
  rule_id: string;
  severity: Severity;
  message: string;
  element_id?: string;
  details?: Record<string, unknown>;
}

export interface ValidationReport {
  valid: boolean;
  svg_name: string;
  error_count: number;
  warning_count: number;
  issues: ValidationIssue[];
  metrics: {
    layers_found: number;
    ueb_tokens_found: number;
    textures_count: number;
    line_styles_count: number;
    point_symbols_count: number;
  };
}

type XmlNode = Record<string, unknown>;

function asArray<T>(val: T | T[] | undefined): T[] {
  if (val === undefined) return [];
  return Array.isArray(val) ? val : [val];
}

function toMm(raw: unknown, defaultUnit = 'mm'): number | null {
  if (raw === undefined || raw === null) return null;
  const match = LENGTH_RE.exec(String(raw));
  if (!match) return null;
  const num = Number(match[1]);
  const unit = (match[2] ?? defaultUnit).toLowerCase();
  if (unit === 'mm') return num;
  if (unit === 'cm') return num * 10;
  if (unit === 'in') return num * MM_PER_INCH;
  if (unit === 'pt') return num * MM_PER_PT;
  if (unit === 'px') return num * MM_PER_PX_96;
  return num;
}

function hasRotationOrSkew(transform: unknown): boolean {
  if (typeof transform !== 'string') return false;
  if (/rotate\s*\(/i.test(transform) || /skew[xy]\s*\(/i.test(transform)) return true;
  const matrixMatch = /matrix\s*\(\s*([^)]+)\s*\)/i.exec(transform);
  if (matrixMatch) {
    const nums = matrixMatch[1].trim().split(/[\s,]+/).map(Number);
    if (nums.length === 6 && (Math.abs(nums[1]) > 1e-6 || Math.abs(nums[2]) > 1e-6)) {
      return true;
    }
  }
  return false;
}

function collectTextNodes(
  node: unknown,
  tagName: string,
  issues: ValidationIssue[],
  tokens: Set<string>,
): void {
  if (node === null || node === undefined || typeof node !== 'object') return;
  const obj = node as XmlNode;
  const eid = typeof obj['@_id'] === 'string' ? obj['@_id'] : undefined;

  if (tagName === 'textPath') {
    issues.push({
      rule_id: 'VR-04',
      severity: 'error',
      message: '<textPath> is forbidden; UEB labels must be horizontal.',
      element_id: eid,
    });
  }

  if (tagName === 'text' || tagName === 'tspan') {
    if (hasRotationOrSkew(obj['@_transform'])) {
      issues.push({
        rule_id: 'VR-04',
        severity: 'error',
        message: `Rotated or skewed transform on <${tagName}> is forbidden.`,
        element_id: eid,
      });
    }
    const rawText = typeof obj['#text'] === 'string' ? obj['#text'] : '';
    if (rawText.trim().length > 0) {
      if (!BRAILLE_ALLOWED_RE.test(rawText)) {
        const bad = [...new Set([...rawText].filter((c) => !/[\u2800-\u283f\s]/.test(c)))];
        issues.push({
          rule_id: 'VR-03',
          severity: 'error',
          message: `Non-UEB/print characters detected in <${tagName}>: ${bad.join('')}`,
          element_id: eid,
          details: { invalid_chars: bad },
        });
      }
      for (const m of rawText.matchAll(BRAILLE_TOKEN_RE)) {
        tokens.add(m[0]);
      }
    }
  }

  for (const [k, v] of Object.entries(obj)) {
    if (k.startsWith('@_') || k === '#text') continue;
    for (const child of asArray(v)) {
      collectTextNodes(child, k, issues, tokens);
    }
  }
}

export function validateTactileSvg(
  svgText: string,
  options: { svgName?: string; companionText?: string } = {},
): ValidationReport {
  const issues: ValidationIssue[] = [];
  const svgName = options.svgName ?? 'input.svg';

  // VR-01: Well-formed XML validation
  const xmlCheck = XMLValidator.validate(svgText);
  if (xmlCheck !== true) {
    issues.push({
      rule_id: 'VR-01',
      severity: 'error',
      message: `Invalid XML: ${xmlCheck.err.msg} (line ${xmlCheck.err.line})`,
    });
    return {
      valid: false,
      svg_name: svgName,
      error_count: 1,
      warning_count: 0,
      issues,
      metrics: { layers_found: 0, ueb_tokens_found: 0, textures_count: 0, line_styles_count: 0, point_symbols_count: 0 },
    };
  }

  const parser = new XMLParser({
    ignoreAttributes: false,
    attributeNamePrefix: '@_',
    trimValues: false,
    alwaysCreateTextNode: true,
  });
  const doc = parser.parse(svgText) as XmlNode;
  const root = doc.svg as XmlNode | undefined;

  if (!root) {
    issues.push({ rule_id: 'VR-01', severity: 'error', message: 'Root <svg> element not found.' });
    return {
      valid: false,
      svg_name: svgName,
      error_count: 1,
      warning_count: 0,
      issues,
      metrics: { layers_found: 0, ueb_tokens_found: 0, textures_count: 0, line_styles_count: 0, point_symbols_count: 0 },
    };
  }

  if (root['@_xmlns:inkscape'] !== INKSCAPE_NS) {
    issues.push({ rule_id: 'VR-01', severity: 'error', message: `Missing or invalid xmlns:inkscape (expected ${INKSCAPE_NS}).` });
  }
  if (root['@_xmlns:sodipodi'] !== SODIPODI_NS) {
    issues.push({ rule_id: 'VR-01', severity: 'error', message: `Missing or invalid xmlns:sodipodi (expected ${SODIPODI_NS}).` });
  }

  const widthMatch = LENGTH_RE.exec(String(root['@_width'] ?? ''));
  const defaultUnit = (widthMatch?.[2] ?? 'mm').toLowerCase();

  // VR-02: Inkscape layer editability
  const layers = asArray(root.g as XmlNode | XmlNode[] | undefined);
  const layerMap = new Map<string, XmlNode>();
  for (const g of layers) {
    const gid = typeof g['@_id'] === 'string' ? g['@_id'] : undefined;
    if (g['@_inkscape:groupmode'] !== 'layer') {
      issues.push({ rule_id: 'VR-02', severity: 'error', message: "Top-level <g> missing inkscape:groupmode='layer'.", element_id: gid });
    }
    const label = typeof g['@_inkscape:label'] === 'string' ? g['@_inkscape:label'] : '';
    if (!label) {
      issues.push({ rule_id: 'VR-02', severity: 'error', message: 'Top-level layer missing inkscape:label.', element_id: gid });
    } else {
      layerMap.set(label, g);
    }
    if (g['@_sodipodi:insensitive'] === 'true') {
      issues.push({ rule_id: 'VR-02', severity: 'error', message: "Layer is locked (sodipodi:insensitive='true').", element_id: gid });
    }
  }

  // Required editable layers and globally unique element identifiers.
  const requiredLayers = ["01_Page_Guides_NonPrinting","02_Area_Textures","03_Primary_Lines_And_Axes","04_Lead_Lines","05_Point_Symbols","06_Key_Legend_Samples","07_UEB_Braille_Labels"];
  for (const requiredLabel of requiredLayers) {
    if (!layerMap.has(requiredLabel)) {
      issues.push({ rule_id: 'VR-02', severity: 'error', message: `Required editable layer is missing: ${requiredLabel}.` });
    }
  }
  const seenIds = new Set<string>();
  function inspectIds(node: unknown): void {
    if (node === null || typeof node !== 'object') return;
    const obj = node as XmlNode;
    const id = obj['@_id'];
    if (typeof id === 'string' && id.length > 0) {
      if (seenIds.has(id)) {
        issues.push({ rule_id: 'VR-02', severity: 'error', message: `Duplicate SVG element id: ${id}.`, element_id: id });
      } else seenIds.add(id);
    }
    for (const [key, value] of Object.entries(obj)) {
      if (key.startsWith('@_') || key === '#text') continue;
      for (const child of asArray(value)) inspectIds(child);
    }
  }
  inspectIds(root);

  // VR-03 & VR-04: Zero print text, UEB Unicode only, horizontal labels
  const tokens = new Set<string>();
  collectTextNodes(root, 'svg', issues, tokens);

  const labelLayer = layerMap.get('07_UEB_Braille_Labels');
  if (labelLayer && hasRotationOrSkew(labelLayer['@_transform'])) {
    issues.push({ rule_id: 'VR-04', severity: 'error', message: 'UEB Braille label layer must not be rotated or skewed.' });
  }

  // VR-06: Component variety caps (<= 5)
  const textures = new Set<string>();
  const lineStyles = new Set<string>();
  const pointSymbols = new Set<string>();

  const texLayer = layerMap.get('02_Area_Textures');
  if (texLayer) {
    for (const tag of ['rect', 'path', 'polygon', 'circle']) {
      for (const el of asArray(texLayer[tag] as XmlNode[])) {
        const fill = el['@_fill'];
        if (typeof fill === 'string' && fill !== 'none') textures.add(fill);
        if (tag === 'rect') {
          const w = toMm(el['@_width'], defaultUnit) ?? 0;
          const h = toMm(el['@_height'], defaultUnit) ?? 0;
          if (w * h < 161.29) {
            issues.push({ rule_id: 'VR-07', severity: 'warning', message: `Textured area ${(w * h).toFixed(1)} mm² < 161.29 mm² (0.25 sq in).`, element_id: String(el['@_id'] ?? '') || undefined });
          }
        }
      }
    }
  }

  const lineLayer = layerMap.get('03_Primary_Lines_And_Axes');
  if (lineLayer) {
    for (const tag of ['line', 'path', 'polyline', 'polygon', 'rect']) {
      for (const el of asArray(lineLayer[tag] as XmlNode[])) {
        lineStyles.add(`${el['@_stroke-dasharray'] ?? 'solid'}|${el['@_stroke-width'] ?? 'default'}`);
        if (tag === 'line') {
          const x1 = toMm(el['@_x1'], defaultUnit) ?? 0;
          const y1 = toMm(el['@_y1'], defaultUnit) ?? 0;
          const x2 = toMm(el['@_x2'], defaultUnit) ?? 0;
          const y2 = toMm(el['@_y2'], defaultUnit) ?? 0;
          const len = Math.hypot(x2 - x1, y2 - y1);
          if (len < 12.7) {
            issues.push({ rule_id: 'VR-07', severity: 'warning', message: `Primary line length ${len.toFixed(2)} mm < 12.7 mm.`, element_id: String(el['@_id'] ?? '') || undefined });
          }
        }
      }
    }
  }

  const leadLayer = layerMap.get('04_Lead_Lines');
  if (leadLayer) {
    for (const el of asArray(leadLayer.line as XmlNode[])) {
      const x1 = toMm(el['@_x1'], defaultUnit) ?? 0;
      const y1 = toMm(el['@_y1'], defaultUnit) ?? 0;
      const x2 = toMm(el['@_x2'], defaultUnit) ?? 0;
      const y2 = toMm(el['@_y2'], defaultUnit) ?? 0;
      const len = Math.hypot(x2 - x1, y2 - y1);
      if (len < 19.05) {
        issues.push({ rule_id: 'VR-07', severity: 'warning', message: `Lead line length ${len.toFixed(2)} mm < 19.05 mm.`, element_id: String(el['@_id'] ?? '') || undefined });
      }
    }
  }

  const ptLayer = layerMap.get('05_Point_Symbols');
  if (ptLayer) {
    for (const tag of ['circle', 'rect', 'polygon', 'path']) {
      for (const el of asArray(ptLayer[tag] as XmlNode[])) {
        pointSymbols.add(`${tag}|${el['@_fill'] ?? 'none'}`);
        if (tag === 'circle') {
          const diam = 2 * (toMm(el['@_r'], defaultUnit) ?? 0);
          if (diam < 6.35) {
            issues.push({ rule_id: 'VR-07', severity: 'warning', message: `Point symbol diameter ${diam.toFixed(2)} mm < 6.35 mm.`, element_id: String(el['@_id'] ?? '') || undefined });
          }
        }
      }
    }
  }

  if (textures.size > 5) issues.push({ rule_id: 'VR-06', severity: 'error', message: `Too many area textures: ${textures.size} (max 5).` });
  if (lineStyles.size > 5) issues.push({ rule_id: 'VR-06', severity: 'error', message: `Too many line styles: ${lineStyles.size} (max 5).` });
  if (pointSymbols.size > 5) issues.push({ rule_id: 'VR-06', severity: 'error', message: `Too many point symbols: ${pointSymbols.size} (max 5).` });

  // VR-08: Companion embossing document parity
  if (options.companionText !== undefined) {
    for (const tok of [...tokens].sort()) {
      if (!options.companionText.includes(tok)) {
        issues.push({ rule_id: 'VR-08', severity: 'error', message: `UEB abbreviation token '${tok}' missing from companion embossing document.` });
      }
    }
  } else if (tokens.size > 0) {
    issues.push({ rule_id: 'VR-08', severity: 'warning', message: 'No companion embossing document supplied; skipped key-parity check.' });
  }

  const errorCount = issues.filter((i) => i.severity === 'error').length;
  const warningCount = issues.filter((i) => i.severity === 'warning').length;

  return {
    valid: errorCount === 0,
    svg_name: svgName,
    error_count: errorCount,
    warning_count: warningCount,
    issues,
    metrics: {
      layers_found: layerMap.size,
      ueb_tokens_found: tokens.size,
      textures_count: textures.size,
      line_styles_count: lineStyles.size,
      point_symbols_count: pointSymbols.size,
    },
  };
}

function main(): number {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      companion: { type: 'string', short: 'c' },
      json: { type: 'boolean', default: false },
    },
  });

  if (positionals.length < 1) {
    console.error('Usage: node validate-tactile-svg.ts <file.svg> [--companion doc.md] [--json]');
    return 2;
  }

  const svgPath = positionals[0];
  const svgText = readFileSync(svgPath, 'utf-8');
  const companionText = values.companion ? readFileSync(values.companion, 'utf-8') : undefined;
  const report = validateTactileSvg(svgText, { svgName: basename(svgPath), companionText });

  if (values.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    const tag = report.valid ? 'PASS' : 'FAIL';
    console.log(`[${tag}] ${report.svg_name} — ${report.error_count} error(s), ${report.warning_count} warning(s)`);
    for (const issue of report.issues) {
      const loc = issue.element_id ? ` (#${issue.element_id})` : '';
      console.log(`  - [${issue.severity.toUpperCase()}] ${issue.rule_id}${loc}: ${issue.message}`);
    }
  }
  return report.valid ? 0 : 1;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  process.exitCode = main();
}
