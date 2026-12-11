import { getNodePinInfo, isParametricKind } from "./engine";
import type { CircuitNodeData, ComponentLibrary } from "./types";

export const GRID_SIZE = 20;
export const MIN_ZOOM = 0.25;
export const MAX_ZOOM = 3.0;

// Exact 512x512 gate coordinate mapping from view.py onto 100x80 grid-aligned box
const SVG_IN_X = 16;
const SVG_OUT_X = 496;
const SVG_MID_Y = 256;
const SVG_PIN_Y: Record<number, number[]> = {
  1: [256],
  2: [160, 352],
};
const SVG_TOP = 105;
const SVG_BOTTOM = 407;
export const GATE_BUBBLE = { cx: 416, cy: 256, r: 23 };

export const GATE_W = 100;
export const GATE_H = 80;
const GATE_SCALE_X = GATE_W / (SVG_OUT_X - SVG_IN_X);
const GATE_SCALE_Y = GRID_SIZE / 96;

export const SWITCH_SIZE: [number, number] = [60, 40];
export const MOMENTARY_SIZE: [number, number] = [60, 40];
export const LAMP_SIZE: [number, number] = [40, 40];
export const SEVENSEG_SIZE: [number, number] = [120, 160];
export const SEVENSEG_PIN_PITCH = GRID_SIZE;
export const TITLE_ROW = GRID_SIZE;
export const PORT_HIT = 10;

export const PEN_COLORS: ReadonlyArray<{ name: string; hex: string | null }> = [
  { name: "Auto", hex: null },
  { name: "Red", hex: "#d63333" },
  { name: "Blue", hex: "#1b64d8" },
  { name: "Green", hex: "#128a42" },
  { name: "Amber", hex: "#d97706" },
  { name: "Violet", hex: "#7c3aed" },
];

export function gx(px: number): number {
  return (px - SVG_IN_X) * GATE_SCALE_X;
}

export function gy(py: number): number {
  return (py - SVG_MID_Y) * GATE_SCALE_Y + 40;
}

export function icTitle(node: Pick<CircuitNodeData, "kind" | "bits">): string {
  if (isParametricKind(node.kind)) {
    return `${node.kind} (${node.bits ?? 1}-bit)`;
  }
  return node.kind;
}

export function nodeSize(
  node: Pick<CircuitNodeData, "kind" | "bits">,
  library: ComponentLibrary = {}
): [number, number] {
  const info = getNodePinInfo(node, library);
  if (info.style === "switch") return SWITCH_SIZE;
  if (info.style === "momentary") return MOMENTARY_SIZE;
  if (info.style === "lamp") return LAMP_SIZE;
  if (info.style === "sevenseg") return SEVENSEG_SIZE;
  if (info.style === "ic") {
    const rows = Math.max(info.maxInputs, info.nOutputs, 1);
    const longestIn = info.inputNames.reduce((m, s) => Math.max(m, s.length), 0);
    const longestOut = info.outputNames.reduce((m, s) => Math.max(m, s.length), 0);
    const title = icTitle({ kind: node.kind, bits: info.bits });
    const wRaw = Math.max(100, 7 * (longestIn + longestOut) + 42, 8 * title.length + 28);
    const w = Math.ceil(wRaw / GRID_SIZE) * GRID_SIZE;
    const h = (rows + 2) * GRID_SIZE;
    return [w, h];
  }
  return [GATE_W, GATE_H];
}

export function nodeBox(
  node: Pick<CircuitNodeData, "kind" | "bits">,
  library: ComponentLibrary = {}
): [number, number, number, number] {
  const info = getNodePinInfo(node, library);
  const [w, h] = nodeSize(node, library);
  if (info.style === "gate") {
    return [0, gy(SVG_TOP), w, gy(SVG_BOTTOM)];
  }
  return [0, 0, w, h];
}

export function labelY(
  node: Pick<CircuitNodeData, "kind" | "bits">,
  library: ComponentLibrary = {}
): number {
  const info = getNodePinInfo(node, library);
  if (info.style === "gate") {
    return gy(SVG_BOTTOM) + 14;
  }
  return nodeSize(node, library)[1] + 14;
}

export function icPinY(count: number, rows: number, index: number): number {
  const start = TITLE_ROW + (Math.floor((rows - count) / 2) + 1) * GRID_SIZE;
  return start + index * GRID_SIZE;
}

export function inputPort(
  node: CircuitNodeData,
  slot: number,
  library: ComponentLibrary = {}
): [number, number] {
  const info = getNodePinInfo(node, library);
  if (info.style === "gate") {
    const y = SVG_PIN_Y[info.maxInputs]?.[slot] ?? SVG_MID_Y;
    return [node.x + gx(SVG_IN_X), node.y + gy(y)];
  }
  if (info.style === "sevenseg") {
    return [node.x, node.y + SEVENSEG_PIN_PITCH * (slot + 1)];
  }
  const [, h] = nodeSize(node, library);
  if (info.style === "ic") {
    const rows = Math.max(info.maxInputs, info.nOutputs, 1);
    return [node.x, node.y + icPinY(info.maxInputs, rows, slot)];
  }
  return [node.x, node.y + h / 2];
}

export function outputPort(
  node: CircuitNodeData,
  pin = 0,
  library: ComponentLibrary = {}
): [number, number] {
  const info = getNodePinInfo(node, library);
  if (info.style === "gate") {
    return [node.x + gx(SVG_OUT_X), node.y + gy(SVG_MID_Y)];
  }
  const [w, h] = nodeSize(node, library);
  if (info.style === "ic") {
    const rows = Math.max(info.maxInputs, info.nOutputs, 1);
    return [node.x + w, node.y + icPinY(info.nOutputs, rows, pin)];
  }
  return [node.x + w, node.y + h / 2];
}

export interface GateSvgGeometry {
  leads: Array<{ x1: number; y1: number; x2: number; y2: number }>;
  bodyPath: string;
  backArcPath: string | null;
  bubble: { cx: number; cy: number; rx: number; ry: number } | null;
}

export function getGateSvgGeometry(kind: string): GateSvgGeometry {
  const inverted =
    kind === "NAND" || kind === "NOR" || kind === "XNOR" || kind === "NOT";
  const pins = SVG_PIN_Y[kind === "NOT" ? 1 : 2];
  let bodyPath = "";
  let tip = 367;
  let leadTo = 105;

  if (kind === "AND" || kind === "NAND") {
    bodyPath = [
      `M ${gx(105)} ${gy(105)}`,
      `L ${gx(105)} ${gy(407)}`,
      `L ${gx(256)} ${gy(407)}`,
      `C ${gx(404)} ${gy(407)}, ${gx(404)} ${gy(105)}, ${gx(256)} ${gy(105)}`,
      "Z",
    ].join(" ");
    tip = 367;
    leadTo = 105;
  } else if (kind === "NOT") {
    bodyPath = [
      `M ${gx(105)} ${gy(111)}`,
      `L ${gx(105)} ${gy(401)}`,
      `L ${gx(365)} ${gy(256)}`,
      "Z",
    ].join(" ");
    tip = 365;
    leadTo = 105;
  } else {
    // OR, NOR, XOR, XNOR
    bodyPath = [
      `M ${gx(117)} ${gy(407)}`,
      `C ${gx(200)} ${gy(300)}, ${gx(200)} ${gy(212)}, ${gx(117)} ${gy(105)}`,
      `L ${gx(192)} ${gy(105)}`,
      `C ${gx(300)} ${gy(105)}, ${gx(365)} ${gy(190)}, ${gx(393)} ${gy(256)}`,
      `C ${gx(365)} ${gy(322)}, ${gx(300)} ${gy(407)}, ${gx(192)} ${gy(407)}`,
      "Z",
    ].join(" ");
    tip = 393;
    leadTo = 140;
  }

  const leads = pins.map((y) => ({
    x1: gx(SVG_IN_X),
    y1: gy(y),
    x2: gx(leadTo),
    y2: gy(y),
  }));
  leads.push({
    x1: gx(tip),
    y1: gy(SVG_MID_Y),
    x2: gx(SVG_OUT_X),
    y2: gy(SVG_MID_Y),
  });

  const backArcPath =
    kind === "XOR" || kind === "XNOR"
      ? `M ${gx(117 - 56)} ${gy(407)} C ${gx(200 - 56)} ${gy(300)}, ${gx(
          200 - 56
        )} ${gy(212)}, ${gx(117 - 56)} ${gy(105)}`
      : null;

  const bubble = inverted
    ? {
        cx: gx(GATE_BUBBLE.cx),
        cy: gy(GATE_BUBBLE.cy),
        rx: GATE_BUBBLE.r * GATE_SCALE_X,
        ry: GATE_BUBBLE.r * GATE_SCALE_Y,
      }
    : null;

  return { leads, bodyPath, backArcPath, bubble };
}

function hSeg(x0: number, x1: number, cy: number, ht = 5, gap = 3) {
  const pts: [number, number][] = [
    [x0 + gap, cy],
    [x0 + gap + ht, cy - ht],
    [x1 - gap - ht, cy - ht],
    [x1 - gap, cy],
    [x1 - gap - ht, cy + ht],
    [x0 + gap + ht, cy + ht],
  ];
  return { pts, center: [(x0 + x1) / 2, cy] as [number, number] };
}

function vSeg(cx: number, y0: number, y1: number, ht = 5, gap = 3) {
  const pts: [number, number][] = [
    [cx, y0 + gap],
    [cx + ht, y0 + gap + ht],
    [cx + ht, y1 - gap - ht],
    [cx, y1 - gap],
    [cx - ht, y1 - gap - ht],
    [cx - ht, y0 + gap + ht],
  ];
  return { pts, center: [cx, (y0 + y1) / 2] as [number, number] };
}

export const SEVENSEG_POLYS = (() => {
  const lx = 14;
  const rx = 66;
  const ty = 14;
  const my = 68;
  const by = 122;
  return [
    { label: "A", ...hSeg(lx, rx, ty) },
    { label: "B", ...vSeg(rx, ty, my) },
    { label: "C", ...vSeg(rx, my, by) },
    { label: "D", ...hSeg(lx, rx, by) },
    { label: "E", ...vSeg(lx, my, by) },
    { label: "F", ...vSeg(lx, ty, my) },
    { label: "G", ...hSeg(lx, rx, my) },
  ];
})();

export function snapCoord(value: number, enabled: boolean): number {
  return enabled ? Math.round(value / GRID_SIZE) * GRID_SIZE : value;
}

export function snapPoint(
  wx: number,
  wy: number,
  enabled: boolean
): [number, number] {
  return [snapCoord(wx, enabled), snapCoord(wy, enabled)];
}

export function pointToSegmentDist(
  px: number,
  py: number,
  ax: number,
  ay: number,
  bx: number,
  by: number
): number {
  const dx = bx - ax;
  const dy = by - ay;
  if (dx === 0 && dy === 0) return Math.hypot(px - ax, py - ay);
  const t = Math.max(
    0,
    Math.min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy))
  );
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

export function simplifyOrth(pts: [number, number][]): [number, number][] {
  const out: [number, number][] = [];
  for (const pt of pts) {
    const p: [number, number] = [pt[0], pt[1]];
    while (true) {
      if (out.length > 0 && p[0] === out[out.length - 1][0] && p[1] === out[out.length - 1][1]) {
        break;
      }
      if (
        out.length >= 2 &&
        ((out[out.length - 2][0] === out[out.length - 1][0] &&
          out[out.length - 1][0] === p[0]) ||
          (out[out.length - 2][1] === out[out.length - 1][1] &&
            out[out.length - 1][1] === p[1]))
      ) {
        out.pop();
        continue;
      }
      out.push(p);
      break;
    }
  }
  return out;
}

export function appendGridStep(
  path: [number, number][],
  target: [number, number]
): [number, number][] {
  if (path.length === 0) return [[target[0], target[1]]];
  const [lx, ly] = path[path.length - 1];
  const [gxVal, gyVal] = target;
  if (gxVal === lx && gyVal === ly) return path;
  if (gxVal === lx || gyVal === ly) {
    return simplifyOrth([...path, [gxVal, gyVal]]);
  }
  const elbow: [number, number] =
    Math.abs(gxVal - lx) >= Math.abs(gyVal - ly) ? [gxVal, ly] : [lx, gyVal];
  return simplifyOrth([...path, elbow, [gxVal, gyVal]]);
}

export function orthPolyline(
  a: [number, number],
  waypoints: [number, number][] | undefined,
  b: [number, number],
  snap = true
): [number, number][] {
  let pts: [number, number][] = [[a[0], a[1]]];
  if (waypoints && waypoints.length > 0) {
    for (const wp of waypoints) {
      pts = appendGridStep(pts, wp);
    }
    pts = appendGridStep(pts, b);
    return pts;
  }
  if (a[0] === b[0] || a[1] === b[1]) {
    return [
      [a[0], a[1]],
      [b[0], b[1]],
    ];
  }
  let mid = (a[0] + b[0]) / 2;
  if (snap) {
    mid = Math.round(mid / GRID_SIZE) * GRID_SIZE;
  }
  return simplifyOrth([
    [a[0], a[1]],
    [mid, a[1]],
    [mid, b[1]],
    [b[0], b[1]],
  ]);
}
