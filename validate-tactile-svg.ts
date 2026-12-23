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
    const nums = matrixMatch[1].trim().split(/[\\s,]+/).map(Number);
    if (nums.length !== 6 || !nums.every(Number.isFinite)) return true;
    if (Math.abs(nums[1]) > 1e-6 || Math.abs(nums[2]) > 1e-6) return true;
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

function walkSvg(
  node: unknown,
  tag: string,
  ancestors: XmlNode[] = [],
  out: Array<{ node: XmlNode; ancestors: XmlNode[] }> = [],
  insideDefinition = false,
): Array<{ node: XmlNode; ancestors: XmlNode[] }> {
  if (node === null || typeof node !== 'object') return out;
  const obj = node as XmlNode;
  const nonRenderedContainers = new Set(['defs', 'clipPath', 'mask', 'marker', 'pattern', 'symbol']);
  for (const [key, value] of Object.entries(obj)) {
    if (key.startsWith('@_') || key === '#text') continue;
    const excluded = insideDefinition || nonRenderedContainers.has(key);
    for (const child of asArray(value)) {
      if (!excluded && key === tag && child !== null && typeof child === 'object') {
        out.push({ node: child as XmlNode, ancestors: [...ancestors, obj] });
      }
      walkSvg(child, tag, [...ancestors, obj], out, excluded);
    }
  }
  return out;
}

function nodeTextContent(node: unknown): string {
  if (node === null || typeof node !== 'object') return '';
  const obj = node as XmlNode;
  let text = typeof obj['#text'] === 'string' ? obj['#text'] : '';
  for (const [key, value] of Object.entries(obj)) {
    if (key.startsWith('@_') || key === '#text') continue;
    for (const child of asArray(value)) text += nodeTextContent(child);
  }
  return text;
}

function numberAttr(node: XmlNode, name: string, unit: string): number {
  return toMm(node[`@_${name}`] ?? '0', unit) ?? 0;
}

function pathBounds(data: string, unit: string): [number, number, number, number] | null {
  const tokenPattern = /[AaCcHhLlMmQqSsTtVvZz]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g;
  const tokens = data.match(tokenPattern) ?? [];
  if (data.replace(tokenPattern, '').replace(/[\s,]/g, '').length > 0) return null;
  const factor = toMm('1', unit) ?? 1;
  const points: Array<[number, number]> = [];
  const arity: Record<string, number> = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7 };
  let index = 0, command = '', x = 0, y = 0, sx = 0, sy = 0;
  const add = (px: number, py: number) => points.push([px * factor, py * factor]);
  try {
    while (index < tokens.length) {
      if (/^[A-Za-z]$/.test(tokens[index])) command = tokens[index++];
      if (!command) return null;
      const upper = command.toUpperCase(), relative = command !== upper;
      if (points.length === 0 && upper !== 'M') return null;
      if (upper === 'Z') { x = sx; y = sy; add(x, y); command = ''; continue; }
      const count = arity[upper];
      if (!count || index + count > tokens.length) return null;
      const values = tokens.slice(index, index + count).map(Number);
      if (!values.every(Number.isFinite) || tokens.slice(index, index + count).some(v => /^[A-Za-z]$/.test(v))) return null;
      index += count;
      if (upper === 'M' || upper === 'L' || upper === 'T') {
        x = relative ? x + values[0] : values[0];
        y = relative ? y + values[1] : values[1];
        add(x, y);
        if (upper === 'M') { sx = x; sy = y; command = relative ? 'l' : 'L'; }
      } else if (upper === 'H') {
        x = relative ? x + values[0] : values[0]; add(x, y);
      } else if (upper === 'V') {
        y = relative ? y + values[0] : values[0]; add(x, y);
      } else if (upper === 'C') {
        for (let j = 0; j < 6; j += 2) add(relative ? x + values[j] : values[j], relative ? y + values[j + 1] : values[j + 1]);
        x = relative ? x + values[4] : values[4]; y = relative ? y + values[5] : values[5];
      } else if (upper === 'S' || upper === 'Q') {
        for (let j = 0; j < 4; j += 2) add(relative ? x + values[j] : values[j], relative ? y + values[j + 1] : values[j + 1]);
        x = relative ? x + values[2] : values[2]; y = relative ? y + values[3] : values[3];
      } else if (upper === 'A') {
        if (values[0] < 0 || values[1] < 0 || ![0, 1].includes(values[3]) || ![0, 1].includes(values[4])) return null;
        const radius = 2 * Math.max(values[0], values[1]);
        const endX = relative ? x + values[5] : values[5];
        const endY = relative ? y + values[6] : values[6];
        add(x - radius, y - radius);
        add(x + radius, y + radius);
        add(endX - radius, endY - radius);
        add(endX + radius, endY + radius);
        x = endX; y = endY;
      }
    }
  } catch { return null; }
  if (!points.length) return null;
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

function simpleBounds(node: XmlNode, tag: string, unit: string): [number, number, number, number] | null {
  let box: [number, number, number, number] | null = null;
  if (tag === 'rect') {
    const x = numberAttr(node, 'x', unit), y = numberAttr(node, 'y', unit);
    const w = numberAttr(node, 'width', unit), h = numberAttr(node, 'height', unit);
    box = [x, y, x + w, y + h];
  } else if (tag === 'circle') {
    const x = numberAttr(node, 'cx', unit), y = numberAttr(node, 'cy', unit), r = numberAttr(node, 'r', unit);
    box = [x - r, y - r, x + r, y + r];
  } else if (tag === 'ellipse') {
    const x = numberAttr(node, 'cx', unit), y = numberAttr(node, 'cy', unit);
    const rx = numberAttr(node, 'rx', unit), ry = numberAttr(node, 'ry', unit);
    box = [x - rx, y - ry, x + rx, y + ry];
  } else if (tag === 'line') {
    const x1 = numberAttr(node, 'x1', unit), y1 = numberAttr(node, 'y1', unit);
    const x2 = numberAttr(node, 'x2', unit), y2 = numberAttr(node, 'y2', unit);
    box = [Math.min(x1, x2), Math.min(y1, y2), Math.max(x1, x2), Math.max(y1, y2)];
  } else if (tag === 'text') {
    const x = numberAttr(node, 'x', unit), y = numberAttr(node, 'y', unit);
    const text = nodeTextContent(node);
    box = [x, y - 7.112, x + Math.max(text.length, 1) * 6.223, y + 3.048];
  } else if (tag === 'image') {
    const x = node['@_x'] === undefined ? 0 : toMm(node['@_x'], unit);
    const y = node['@_y'] === undefined ? 0 : toMm(node['@_y'], unit);
    const width = toMm(node['@_width'], unit), height = toMm(node['@_height'], unit);
    if (x === null || y === null || width === null || height === null || width < 0 || height < 0) return null;
    box = [x, y, x + width, y + height];
  } else if (tag === 'path') {
    box = pathBounds(String(node['@_d'] ?? ''), unit);
  } else if (tag === 'polyline' || tag === 'polygon') {
    const raw = String(node['@_points'] ?? '');
    const nums = raw.match(/[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?/g)?.map(Number) ?? [];
    if (nums.length >= 4 && nums.length % 2 === 0 && nums.every(Number.isFinite)) {
      const xs = nums.filter((_, i) => i % 2 === 0).map(v => v * (toMm('1', unit) ?? 1));
      const ys = nums.filter((_, i) => i % 2 === 1).map(v => v * (toMm('1', unit) ?? 1));
      box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    }
  }
  if (!box) return null;
  const pad = Math.max(numberAttr(node, 'stroke-width', unit), 0) / 2;
  return [box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad];
}

function transformedBounds(
  box: [number, number, number, number],
  ancestors: XmlNode[],
  unit: string,
  skipElement?: XmlNode,
): [number, number, number, number] | null {
  let points: Array<[number, number]> = [
    [box[0], box[1]], [box[0], box[3]], [box[2], box[1]], [box[2], box[3]],
  ];
  const factor = toMm('1', unit) ?? 1;
  for (const ancestor of [...ancestors].reverse()) {
    if (ancestor === skipElement) continue;
    const raw = ancestor['@_transform'];
    if (typeof raw !== 'string' || !raw.trim()) continue;
    const matches = [...raw.matchAll(/([A-Za-z]+)\s*\(([^)]*)\)/g)];
    const remainder = raw.replace(/[A-Za-z]+\s*\([^)]*\)/g, '').trim().replace(/^[,\s]+|[,\s]+$/g, '');
    if (remainder) return null;
    for (const match of matches.reverse()) {
      const name = match[1].toLowerCase();
      const args = match[2].trim().split(/[\s,]+/).filter(Boolean).map(Number);
      if (!args.every(Number.isFinite)) return null;
      if (name === 'translate' && (args.length === 1 || args.length === 2)) {
        const dx = args[0] * factor, dy = (args[1] ?? 0) * factor;
        points = points.map(([x, y]) => [x + dx, y + dy]);
      } else if (name === 'scale' && (args.length === 1 || args.length === 2)) {
        const sx = args[0], sy = args[1] ?? sx;
        points = points.map(([x, y]) => [x * sx, y * sy]);
      } else if (name === 'matrix' && args.length === 6) {
        const [a, b, c, d, e, f] = args;
        points = points.map(([x, y]) => [a*x + c*y + e*factor, b*x + d*y + f*factor]);
      } else if (name === 'rotate' && (args.length === 1 || args.length === 3)) {
        const angle = args[0] * Math.PI / 180, cx = (args[1] ?? 0) * factor, cy = (args[2] ?? 0) * factor;
        const co = Math.cos(angle), si = Math.sin(angle);
        points = points.map(([x, y]) => [cx + co*(x-cx) - si*(y-cy), cy + si*(x-cx) + co*(y-cy)]);
      } else return null;
    }
  }
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

type ViewBoxMapping = { scaleX: number; scaleY: number; offsetX: number; offsetY: number };

function viewBoxMapping(
  viewBox: number[] | null,
  pageWidth: number,
  pageHeight: number,
  preserveAspectRatio = 'xMidYMid meet',
): ViewBoxMapping | null {
  if (!viewBox) return { scaleX: 1, scaleY: 1, offsetX: 0, offsetY: 0 };
  if (viewBox.length !== 4 || !viewBox.every(Number.isFinite) || viewBox[2] <= 0 || viewBox[3] <= 0) return null;
  let parts = preserveAspectRatio.trim().split(/\s+/).filter(Boolean);
  if (parts[0]?.toLowerCase() === 'defer') parts = parts.slice(1);
  const alignment = parts[0] ?? 'xMidYMid';
  const mode = (parts[1] ?? 'meet').toLowerCase();
  if (alignment === 'none') {
    if (parts.length > 1) return null;
    const scaleX = pageWidth / viewBox[2], scaleY = pageHeight / viewBox[3];
    return { scaleX, scaleY, offsetX: -viewBox[0] * scaleX, offsetY: -viewBox[1] * scaleY };
  }
  const alignments = new Set([
    'xMinYMin', 'xMidYMin', 'xMaxYMin',
    'xMinYMid', 'xMidYMid', 'xMaxYMid',
    'xMinYMax', 'xMidYMax', 'xMaxYMax',
  ]);
  if (!alignments.has(alignment) || !['meet', 'slice'].includes(mode) || parts.length > 2) return null;
  const scale = mode === 'meet'
    ? Math.min(pageWidth / viewBox[2], pageHeight / viewBox[3])
    : Math.max(pageWidth / viewBox[2], pageHeight / viewBox[3]);
  const extraX = pageWidth - viewBox[2] * scale;
  const extraY = pageHeight - viewBox[3] * scale;
  const xFactor = alignment.includes('xMin') ? 0 : alignment.includes('xMax') ? 1 : 0.5;
  const yFactor = alignment.endsWith('YMin') ? 0 : alignment.endsWith('YMax') ? 1 : 0.5;
  return {
    scaleX: scale,
    scaleY: scale,
    offsetX: extraX * xFactor - viewBox[0] * scale,
    offsetY: extraY * yFactor - viewBox[1] * scale,
  };
}

function boxGap(a: [number, number, number, number], b: [number, number, number, number]): number {
  const dx = Math.max(a[0] - b[2], b[0] - a[2], 0);
  const dy = Math.max(a[1] - b[3], b[1] - a[3], 0);
  return Math.hypot(dx, dy);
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

  // Unitless geometry is expressed in viewBox user units when a viewBox
  // exists, and in CSS px otherwise. Root dimensions default to CSS px.
  const defaultUnit = String(root['@_viewBox'] ?? '').trim() ? 'mm' : 'px';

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
    } else if (layerMap.has(label)) {
      issues.push({ rule_id: 'VR-02', severity: 'error', message: `Duplicate Inkscape layer label: ${label}.`, element_id: gid });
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

  // VR-05: minimum label-to-obstacle clearance, including nested groups and transforms.
  const clearancePageWidth = toMm(root['@_width'], 'px');
  const clearancePageHeight = toMm(root['@_height'], 'px');
  const clearanceViewBox = String(root['@_viewBox'] ?? '').trim();
  const clearanceViewBoxValues = clearanceViewBox ? clearanceViewBox.split(/[\s,]+/).map(Number) : null;
  const clearanceMapping = clearancePageWidth !== null && clearancePageHeight !== null
    ? viewBoxMapping(
      clearanceViewBoxValues,
      clearancePageWidth,
      clearancePageHeight,
      String(root['@_preserveAspectRatio'] ?? 'xMidYMid meet'),
    )
    : null;
  const clearanceScaleX = clearanceMapping?.scaleX ?? 1;
  const clearanceScaleY = clearanceMapping?.scaleY ?? 1;
  const scaleClearanceBox = (box: [number, number, number, number]): [number, number, number, number] =>
    [box[0] * clearanceScaleX, box[1] * clearanceScaleY, box[2] * clearanceScaleX, box[3] * clearanceScaleY];
  const textLabelEntries = labelLayer
    ? walkSvg(labelLayer, 'text').map(entry => ({ ...entry, tag: 'text' as const, labelId: typeof entry.node['@_id'] === 'string' ? entry.node['@_id'] : undefined }))
    : [];
  const vectorBrailleEntries = labelLayer
    ? walkSvg(labelLayer, 'circle').map(entry => {
        const group = [...entry.ancestors].reverse().find(ancestor =>
          typeof ancestor['@_id'] === 'string' || ancestor['@_data-braille-text'] !== undefined);
        return {
          ...entry,
          tag: 'circle' as const,
          labelId: typeof group?.['@_id'] === 'string' ? group['@_id'] : undefined,
        };
      })
    : [];
  const labelEntries = [...textLabelEntries, ...vectorBrailleEntries];
  const obstacles: Array<{ node: XmlNode; ancestors: XmlNode[]; box: [number, number, number, number] }> = [];
  for (const layerName of ['02_Area_Textures', '03_Primary_Lines_And_Axes', '04_Lead_Lines', '05_Point_Symbols', '06_Key_Legend_Samples']) {
    const layer = layerMap.get(layerName);
    if (!layer) continue;
    for (const tag of ['line', 'rect', 'circle', 'ellipse', 'polyline', 'polygon', 'path', 'image']) {
      for (const entry of walkSvg(layer, tag)) {
        const box = simpleBounds(entry.node, tag, defaultUnit);
        if (!box) continue;
        const transformed = transformedBounds(box, [...entry.ancestors, entry.node], defaultUnit, root);
        if (transformed) {
          const mapped = scaleClearanceBox(transformed);
          const outerTransformed = transformedBounds(mapped, [root], 'px');
          if (outerTransformed) obstacles.push({ ...entry, box: outerTransformed });
        }
      }
    }
  }
  for (const label of labelEntries) {
    const rawBox = simpleBounds(label.node, label.tag, defaultUnit);
    if (!rawBox) continue;
    const rawLabelBox = transformedBounds(rawBox, [...label.ancestors, label.node], defaultUnit, root);
    if (!rawLabelBox) continue;
    const mappedLabelBox = scaleClearanceBox(rawLabelBox);
    const labelBox = transformedBounds(mappedLabelBox, [root], 'px');
    if (!labelBox) continue;
    for (const obstacle of obstacles) {
      const gap = boxGap(labelBox, obstacle.box);
      if (gap < 3.175) {
        issues.push({
          rule_id: 'VR-05', severity: 'error',
          message: `Clearance ${gap.toFixed(2)} mm is below minimum 3.175 mm (1/8 in).`,
          element_id: label.labelId ?? (typeof label.node['@_id'] === 'string' ? label.node['@_id'] : undefined),
          details: {
            against_element_id: typeof obstacle.node['@_id'] === 'string' ? obstacle.node['@_id'] : undefined,
            gap_mm: Number(gap.toFixed(3)),
          },
        });
      }
    }
  }

  // VR-09: physical page bounds after nested affine transforms and viewBox mapping.
  const pageWidth = toMm(root['@_width'], 'px');
  const pageHeight = toMm(root['@_height'], 'px');
  const viewBoxRaw = String(root['@_viewBox'] ?? '');
  const viewBox = viewBoxRaw.trim() ? viewBoxRaw.trim().split(/[\s,]+/).map(Number) : null;
  if (pageWidth === null || pageHeight === null || pageWidth <= 0 || pageHeight <= 0) {
    issues.push({ rule_id: 'VR-09', severity: 'error', message: 'SVG must declare positive physical width and height to validate page bounds.' });
  } else {
    if (viewBox && (viewBox.length !== 4 || !viewBox.every(Number.isFinite) || viewBox[2] <= 0 || viewBox[3] <= 0)) {
      issues.push({ rule_id: 'VR-09', severity: 'error', message: 'SVG viewBox is malformed; physical page bounds cannot be verified.' });
    } else {
      const mapping = viewBoxMapping(
        viewBox,
        pageWidth,
        pageHeight,
        String(root['@_preserveAspectRatio'] ?? 'xMidYMid meet'),
      );
      if (!mapping) {
        issues.push({ rule_id: 'VR-09', severity: 'error', message: 'SVG preserveAspectRatio or viewBox mapping is unsupported; physical page bounds cannot be verified.' });
      } else {
      const { scaleX, scaleY, offsetX, offsetY } = mapping;
      for (const nested of walkSvg(root, 'svg')) {
        issues.push({
          rule_id: 'VR-09', severity: 'error',
          message: 'Nested SVG viewports are unsupported by static page-bound validation.',
          element_id: typeof nested.node['@_id'] === 'string' ? nested.node['@_id'] : undefined,
        });
      }
      for (const tag of ['path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'text', 'image', 'use']) {
        for (const entry of walkSvg(root, tag)) {
          const rawBox = simpleBounds(entry.node, tag, defaultUnit);
          if (!rawBox) {
            if ((tag === 'path' && String(entry.node['@_d'] ?? '').trim()) || tag === 'image' || tag === 'use') {
              issues.push({
                rule_id: 'VR-09', severity: 'error',
                message: tag === 'path'
                  ? 'Malformed or unsupported SVG path data prevents reliable page-bound validation.'
                  : `Unsupported or malformed <${tag}> geometry prevents reliable page-bound validation.`,
                element_id: typeof entry.node['@_id'] === 'string' ? entry.node['@_id'] : undefined,
              });
            }
            continue;
          }
          const transformed = transformedBounds(rawBox, [...entry.ancestors, entry.node], defaultUnit, root);
          if (!transformed) {
            issues.push({
              rule_id: 'VR-09', severity: 'error',
              message: 'Unsupported or malformed SVG transform prevents reliable page-bound validation.',
              element_id: typeof entry.node['@_id'] === 'string' ? entry.node['@_id'] : undefined,
            });
            continue;
          }
          const mappedBox: [number, number, number, number] = [
            transformed[0] * scaleX + offsetX, transformed[1] * scaleY + offsetY,
            transformed[2] * scaleX + offsetX, transformed[3] * scaleY + offsetY,
          ];
          const box = transformedBounds(mappedBox, [root], 'px');
          if (!box) {
            issues.push({
              rule_id: 'VR-09', severity: 'error',
              message: 'Unsupported or malformed outer SVG transform prevents reliable page-bound validation.',
              element_id: typeof entry.node['@_id'] === 'string' ? entry.node['@_id'] : undefined,
            });
            continue;
          }
          if (box[0] < -0.01 || box[1] < -0.01 || box[2] > pageWidth + 0.01 || box[3] > pageHeight + 0.01) {
            issues.push({
              rule_id: 'VR-09', severity: 'error',
              message: 'Rendered element extends beyond the physical SVG page bounds.',
              element_id: typeof entry.node['@_id'] === 'string' ? entry.node['@_id'] : undefined,
              details: { bbox_mm: box.map(v => Number(v.toFixed(3))), page_mm: [pageWidth, pageHeight] },
            });
          }
        }
      }
      }
    }
  }

  // VR-06: Component variety caps (<= 5), traversing nested groups.
  const textures = new Set<string>();
  const lineStyles = new Set<string>();
  const pointSymbols = new Set<string>();

  const texLayer = layerMap.get('02_Area_Textures');
  if (texLayer) {
    for (const tag of ['rect', 'path', 'polygon', 'circle']) {
      for (const { node: el } of walkSvg(texLayer, tag)) {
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
      for (const { node: el } of walkSvg(lineLayer, tag)) {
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
    for (const { node: el } of walkSvg(leadLayer, 'line')) {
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
      for (const { node: el } of walkSvg(ptLayer, tag)) {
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
