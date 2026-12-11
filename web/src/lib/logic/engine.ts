import {
  BUILTIN_CATEGORIES,
  BUILTIN_KINDS,
  GATE_KINDS,
  PARAMETRIC_KINDS,
  type CircuitNodeData,
  type ComponentLibrary,
  type CustomGateDefinition,
  type InputRef,
  type NodePinInfo,
  type ParametricKind,
  type SerializedCircuit,
  type TruthTableResult,
} from "./types";

export interface ParametricSpec {
  kind: ParametricKind;
  minBits: number;
  maxBits: number;
  defaultBits: number;
  bitsLabel: string;
  pinAliases: Record<string, string>;
  pins: (n: number) => { inputNames: string[]; outputNames: string[] };
  compute: (n: number, values: boolean[]) => boolean[];
  describe: (n: number) => string;
}

function toInt(bits: boolean[]): number {
  let acc = 0;
  for (let i = 0; i < bits.length; i++) {
    if (bits[i]) acc |= 1 << i;
  }
  return acc;
}

export const PARAMETRIC_SPECS: Record<ParametricKind, ParametricSpec> = {
  "HALF ADDER": {
    kind: "HALF ADDER",
    minBits: 1,
    maxBits: 8,
    defaultBits: 1,
    bitsLabel: "Bits per operand",
    pinAliases: { A: "A0", A0: "A", B: "B0", B0: "B", SUM: "S0", S0: "SUM" },
    pins: (n) =>
      n === 1
        ? { inputNames: ["A", "B"], outputNames: ["SUM", "CARRY"] }
        : {
            inputNames: [
              ...Array.from({ length: n }, (_, i) => `A${i}`),
              ...Array.from({ length: n }, (_, i) => `B${i}`),
            ],
            outputNames: [
              ...Array.from({ length: n }, (_, i) => `S${i}`),
              "CARRY",
            ],
          },
    compute: (n, values) => {
      const total = toInt(values.slice(0, n)) + toInt(values.slice(n, 2 * n));
      return Array.from({ length: n + 1 }, (_, i) => Boolean((total >> i) & 1));
    },
    describe: (n) => `${n}-bit half adder`,
  },
  "FULL ADDER": {
    kind: "FULL ADDER",
    minBits: 1,
    maxBits: 8,
    defaultBits: 1,
    bitsLabel: "Bits per operand",
    pinAliases: { A: "A0", A0: "A", B: "B0", B0: "B", SUM: "S0", S0: "SUM" },
    pins: (n) =>
      n === 1
        ? { inputNames: ["A", "B", "CIN"], outputNames: ["SUM", "COUT"] }
        : {
            inputNames: [
              ...Array.from({ length: n }, (_, i) => `A${i}`),
              ...Array.from({ length: n }, (_, i) => `B${i}`),
              "CIN",
            ],
            outputNames: [
              ...Array.from({ length: n }, (_, i) => `S${i}`),
              "COUT",
            ],
          },
    compute: (n, values) => {
      const total =
        toInt(values.slice(0, n)) +
        toInt(values.slice(n, 2 * n)) +
        (values[2 * n] ? 1 : 0);
      return Array.from({ length: n + 1 }, (_, i) => Boolean((total >> i) & 1));
    },
    describe: (n) => `${n}-bit full adder`,
  },
  DECODER: {
    kind: "DECODER",
    minBits: 1,
    maxBits: 4,
    defaultBits: 2,
    bitsLabel: "Address bits",
    pinAliases: {},
    pins: (n) => ({
      inputNames: Array.from({ length: n }, (_, i) => `A${i}`),
      outputNames: Array.from({ length: 1 << n }, (_, k) => `D${k}`),
    }),
    compute: (n, values) => {
      const index = toInt(values.slice(0, n));
      return Array.from({ length: 1 << n }, (_, k) => k === index);
    },
    describe: (n) => `${n}-to-${1 << n} decoder`,
  },
  ENCODER: {
    kind: "ENCODER",
    minBits: 1,
    maxBits: 4,
    defaultBits: 2,
    bitsLabel: "Output bits",
    pinAliases: {},
    pins: (n) => ({
      inputNames: Array.from({ length: 1 << n }, (_, k) => `I${k}`),
      outputNames: [...Array.from({ length: n }, (_, i) => `Y${i}`), "V"],
    }),
    compute: (n, values) => {
      let top = -1;
      for (let k = 0; k < 1 << n; k++) {
        if (values[k]) top = k;
      }
      const valid = top >= 0;
      const code = valid ? top : 0;
      return [
        ...Array.from({ length: n }, (_, i) => Boolean((code >> i) & 1)),
        valid,
      ];
    },
    describe: (n) => `${1 << n}-to-${n} priority encoder`,
  },
  MUX: {
    kind: "MUX",
    minBits: 1,
    maxBits: 4,
    defaultBits: 2,
    bitsLabel: "Select bits",
    pinAliases: {},
    pins: (n) => ({
      inputNames: [
        ...Array.from({ length: 1 << n }, (_, k) => `D${k}`),
        ...Array.from({ length: n }, (_, i) => `S${i}`),
      ],
      outputNames: ["Y"],
    }),
    compute: (n, values) => {
      const lines = 1 << n;
      const sel = toInt(values.slice(lines, lines + n));
      return [Boolean(values[sel])];
    },
    describe: (n) => `${1 << n}-to-1 multiplexer`,
  },
  DEMUX: {
    kind: "DEMUX",
    minBits: 1,
    maxBits: 4,
    defaultBits: 2,
    bitsLabel: "Select bits",
    pinAliases: {},
    pins: (n) => ({
      inputNames: ["D", ...Array.from({ length: n }, (_, i) => `S${i}`)],
      outputNames: Array.from({ length: 1 << n }, (_, k) => `Y${k}`),
    }),
    compute: (n, values) => {
      const d = Boolean(values[0]);
      const index = toInt(values.slice(1, 1 + n));
      return Array.from({ length: 1 << n }, (_, k) => d && k === index);
    },
    describe: (n) => `1-to-${1 << n} demultiplexer`,
  },
};

export function isParametricKind(kind: string): kind is ParametricKind {
  return PARAMETRIC_KINDS.has(kind);
}

export function isSwitchLike(kind: string): boolean {
  return kind === "SWITCH" || kind === "MOMENTARY";
}

export function getParametricSpec(kind: string): ParametricSpec | null {
  return isParametricKind(kind) ? PARAMETRIC_SPECS[kind] : null;
}

export function getNodePinInfo(
  node: Pick<CircuitNodeData, "kind" | "bits">,
  library: ComponentLibrary = {}
): NodePinInfo {
  const { kind } = node;
  if (kind === "SWITCH") {
    return {
      style: "switch",
      maxInputs: 0,
      nOutputs: 1,
      inputNames: [],
      outputNames: ["OUT"],
    };
  }
  if (kind === "MOMENTARY") {
    return {
      style: "momentary",
      maxInputs: 0,
      nOutputs: 1,
      inputNames: [],
      outputNames: ["OUT"],
    };
  }
  if (kind === "LAMP") {
    return {
      style: "lamp",
      maxInputs: 1,
      nOutputs: 0,
      inputNames: ["IN"],
      outputNames: [],
    };
  }
  if (kind === "7-SEGMENT") {
    return {
      style: "sevenseg",
      maxInputs: 7,
      nOutputs: 0,
      inputNames: ["A", "B", "C", "D", "E", "F", "G"],
      outputNames: [],
    };
  }
  if (GATE_KINDS.has(kind)) {
    const maxInputs = kind === "NOT" ? 1 : 2;
    return {
      style: "gate",
      maxInputs,
      nOutputs: 1,
      inputNames: maxInputs === 1 ? ["A"] : ["A", "B"],
      outputNames: ["Y"],
    };
  }
  const spec = getParametricSpec(kind);
  if (spec) {
    const bits =
      typeof node.bits === "number" &&
      node.bits >= spec.minBits &&
      node.bits <= spec.maxBits
        ? node.bits
        : spec.defaultBits;
    const { inputNames, outputNames } = spec.pins(bits);
    return {
      style: "ic",
      maxInputs: inputNames.length,
      nOutputs: outputNames.length,
      inputNames,
      outputNames,
      bits,
    };
  }
  const custom = library[kind];
  if (custom) {
    const nodeMap = new Map(custom.circuit.nodes.map((n) => [n.id, n]));
    const inputNames = custom.input_ids.map(
      (id, idx) => nodeMap.get(id)?.name ?? `IN${idx + 1}`
    );
    const outputNames = custom.output_ids.map(
      (id, idx) => nodeMap.get(id)?.name ?? `OUT${idx + 1}`
    );
    return {
      style: "ic",
      maxInputs: inputNames.length,
      nOutputs: outputNames.length,
      inputNames,
      outputNames,
    };
  }
  throw new Error(`Unknown component '${kind}'`);
}

export function generateUniqueName(
  nodes: CircuitNodeData[],
  kind: string
): string {
  const prefixes: Record<string, string> = {
    SWITCH: "IN",
    MOMENTARY: "BTN",
    LAMP: "OUT",
    "7-SEGMENT": "SEG",
    "HALF ADDER": "HA",
    "FULL ADDER": "FA",
    ENCODER: "ENC",
    DECODER: "DEC",
    MUX: "MUX",
    DEMUX: "DEMUX",
  };
  const prefix = prefixes[kind] ?? kind;
  const used = new Set(nodes.map((n) => n.name));
  let i = 1;
  while (used.has(`${prefix}${i}`)) {
    i += 1;
  }
  return `${prefix}${i}`;
}

export function createNode(
  nodes: CircuitNodeData[],
  kind: string,
  x: number,
  y: number,
  library: ComponentLibrary = {},
  explicitId?: number
): CircuitNodeData {
  const id =
    explicitId ??
    (nodes.length > 0 ? Math.max(...nodes.map((n) => n.id)) + 1 : 1);
  const spec = getParametricSpec(kind);
  const bits = spec ? spec.defaultBits : undefined;
  const info = getNodePinInfo({ kind, bits }, library);
  const node: CircuitNodeData = {
    id,
    kind,
    name: generateUniqueName(nodes, kind),
    inputs: Array.from({ length: info.maxInputs }, () => null),
    x,
    y,
  };
  if (isSwitchLike(kind)) {
    node.state = false;
  }
  if (bits !== undefined) {
    node.bits = bits;
  }
  return node;
}

export function dependsOn(
  nodes: CircuitNodeData[],
  srcId: number,
  targetId: number
): boolean {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const visited = new Set<number>();

  const walk = (currentId: number): boolean => {
    if (visited.has(currentId)) return false;
    visited.add(currentId);
    const node = byId.get(currentId);
    if (!node) return false;
    for (const ref of node.inputs) {
      if (!ref) continue;
      if (ref[0] === targetId) return true;
      if (walk(ref[0])) return true;
    }
    return false;
  };

  return walk(srcId);
}

export function canConnect(
  nodes: CircuitNodeData[],
  srcId: number,
  pin: number,
  dstId: number,
  slot: number,
  library: ComponentLibrary = {}
): { ok: true } | { ok: false; error: string } {
  const src = nodes.find((n) => n.id === srcId);
  const dst = nodes.find((n) => n.id === dstId);
  if (!src || !dst) return { ok: false, error: "Invalid node reference" };
  const srcInfo = getNodePinInfo(src, library);
  const dstInfo = getNodePinInfo(dst, library);
  if (pin < 0 || pin >= srcInfo.nOutputs) {
    return { ok: false, error: `${src.name} has no output pin ${pin}` };
  }
  if (slot < 0 || slot >= dstInfo.maxInputs) {
    return { ok: false, error: `${dst.name} has no input slot ${slot}` };
  }
  if (srcId === dstId || dependsOn(nodes, srcId, dstId)) {
    return { ok: false, error: "That wire would create a feedback loop" };
  }
  return { ok: true };
}

function computeGateOutput(
  node: CircuitNodeData,
  values: boolean[],
  library: ComponentLibrary,
  depth: number
): boolean[] {
  switch (node.kind) {
    case "AND":
      return [values.every(Boolean)];
    case "OR":
      return [values.some(Boolean)];
    case "NOT":
      return [!values[0]];
    case "NAND":
      return [!values.every(Boolean)];
    case "NOR":
      return [!values.some(Boolean)];
    case "XOR":
      return [values.filter(Boolean).length % 2 === 1];
    case "XNOR":
      return [values.filter(Boolean).length % 2 === 0];
    case "SWITCH":
    case "MOMENTARY":
      return [Boolean(node.state)];
    case "LAMP":
      return [Boolean(values[0])];
    case "7-SEGMENT":
      return values.map(Boolean);
    default: {
      const spec = getParametricSpec(node.kind);
      if (spec) {
        const bits = node.bits ?? spec.defaultBits;
        return spec.compute(bits, values);
      }
      const def = library[node.kind];
      if (def) {
        if (depth > 32) {
          throw new Error("Maximum custom gate nesting depth exceeded");
        }
        const subLib: ComponentLibrary = {
          ...(def.circuit.components ?? {}),
          ...library,
        };
        const subNodes: CircuitNodeData[] = def.circuit.nodes.map((n) => ({
          ...n,
        }));
        const byId = new Map(subNodes.map((n) => [n.id, n]));
        def.input_ids.forEach((inId, idx) => {
          const sw = byId.get(inId);
          if (sw) sw.state = Boolean(values[idx]);
        });
        const subValues = evaluateCircuit(subNodes, subLib, depth + 1);
        return def.output_ids.map((outId) => Boolean(subValues[outId]?.[0]));
      }
      throw new Error(`Unknown component '${node.kind}'`);
    }
  }
}

export function evaluateCircuit(
  nodes: CircuitNodeData[],
  library: ComponentLibrary = {},
  depth = 0
): Record<number, boolean[]> {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const memo = new Map<number, boolean[]>();
  const visiting = new Set<number>();

  const evalNode = (node: CircuitNodeData): boolean[] => {
    const cached = memo.get(node.id);
    if (cached) return cached;
    if (visiting.has(node.id)) {
      throw new Error("Feedback loop detected");
    }
    visiting.add(node.id);
    try {
      const info = getNodePinInfo(node, library);
      const inputValues: boolean[] = [];
      for (let slot = 0; slot < info.maxInputs; slot++) {
        const ref = node.inputs[slot];
        if (!ref) {
          inputValues.push(false);
        } else {
          const src = byId.get(ref[0]);
          if (!src) {
            inputValues.push(false);
          } else {
            const srcOuts = evalNode(src);
            inputValues.push(Boolean(srcOuts[ref[1]]));
          }
        }
      }
      const result = computeGateOutput(node, inputValues, library, depth);
      memo.set(node.id, result);
      return result;
    } finally {
      visiting.delete(node.id);
    }
  };

  const out: Record<number, boolean[]> = {};
  for (const node of nodes) {
    out[node.id] = evalNode(node);
  }
  return out;
}

export function getTerminals(nodes: CircuitNodeData[]): {
  switches: CircuitNodeData[];
  lamps: CircuitNodeData[];
} {
  const byPos = (a: CircuitNodeData, b: CircuitNodeData) =>
    a.y !== b.y ? a.y - b.y : a.x - b.x;
  const switches = nodes.filter((n) => isSwitchLike(n.kind)).sort(byPos);
  const lamps = nodes.filter((n) => n.kind === "LAMP").sort(byPos);
  return { switches, lamps };
}

export function computeTruthTable(
  nodes: CircuitNodeData[],
  library: ComponentLibrary = {},
  maxInputs = 10
): TruthTableResult {
  const { switches, lamps } = getTerminals(nodes);
  if (switches.length === 0) {
    throw new Error("Add at least one SWITCH (an input) to the board");
  }
  if (lamps.length === 0) {
    throw new Error("Add at least one LAMP (an output) to the board");
  }
  if (switches.length > maxInputs) {
    throw new Error(
      `${switches.length} inputs is too many for a table (the limit is ${maxInputs})`
    );
  }

  const totalRows = 1 << switches.length;
  const rows: TruthTableResult["rows"] = [];

  for (let mask = 0; mask < totalRows; mask++) {
    const inputBits: boolean[] = switches.map((_, idx) => {
      const bitPos = switches.length - 1 - idx;
      return Boolean((mask >> bitPos) & 1);
    });
    const stateOverrides = new Map<number, boolean>();
    switches.forEach((sw, idx) => stateOverrides.set(sw.id, inputBits[idx]));

    const cloned = nodes.map((n) =>
      stateOverrides.has(n.id) ? { ...n, state: stateOverrides.get(n.id) } : n
    );
    const evaluated = evaluateCircuit(cloned, library);
    const outputBits = lamps.map((l) => Boolean(evaluated[l.id]?.[0]));
    rows.push({ inputs: inputBits, outputs: outputBits });
  }

  return {
    inputNames: switches.map((s) => s.name),
    outputNames: lamps.map((l) => l.name),
    rows,
  };
}

export function createCustomGateDefinition(
  rawName: string,
  rawCategory: string,
  nodes: CircuitNodeData[],
  library: ComponentLibrary
): CustomGateDefinition {
  const name = rawName.trim();
  const category = rawCategory.trim() || "Custom";
  if (!name) {
    throw new Error("Give the gate a name");
  }
  const taken = new Set(
    [...BUILTIN_KINDS, ...Object.keys(library)].map((k) => k.toLowerCase())
  );
  if (taken.has(name.toLowerCase())) {
    throw new Error(`A component called '${name}' already exists`);
  }
  const { switches, lamps } = getTerminals(nodes);
  if (switches.length === 0) {
    throw new Error(
      "Add at least one SWITCH — it becomes an input of the new gate"
    );
  }
  if (lamps.length === 0) {
    throw new Error(
      "Add at least one LAMP — it becomes an output of the new gate"
    );
  }

  // Collect only custom component definitions referenced by this circuit
  const usedComponents: ComponentLibrary = {};
  const collectDeps = (circuitNodes: CircuitNodeData[]) => {
    for (const n of circuitNodes) {
      if (!BUILTIN_KINDS.has(n.kind) && library[n.kind] && !usedComponents[n.kind]) {
        usedComponents[n.kind] = library[n.kind];
        collectDeps(library[n.kind].circuit.nodes);
      }
    }
  };
  collectDeps(nodes);

  const definition: CustomGateDefinition = {
    name,
    category,
    circuit: {
      nodes: nodes.map((n) => ({
        ...n,
        inputs: n.inputs.map((r) => (r ? ([r[0], r[1]] as [number, number]) : null)),
      })),
      ...(Object.keys(usedComponents).length > 0
        ? { components: usedComponents }
        : {}),
    },
    input_ids: switches.map((s) => s.id),
    output_ids: lamps.map((l) => l.id),
  };

  // Validate by evaluating a test evaluation
  const testLib: ComponentLibrary = { ...library, [name]: definition };
  const testNode = createNode([], name, 0, 0, testLib, 1);
  evaluateCircuit([testNode], testLib);

  return definition;
}

export function setNodeBits(
  nodes: CircuitNodeData[],
  wirePaths: Record<string, [number, number][]>,
  nodeId: number,
  newBits: number
): {
  nodes: CircuitNodeData[];
  wirePaths: Record<string, [number, number][]>;
} {
  const target = nodes.find((n) => n.id === nodeId);
  if (!target) throw new Error("Component not found");
  const spec = getParametricSpec(target.kind);
  if (!spec) {
    throw new Error(`${target.name} has no bit width to change`);
  }
  if (!Number.isInteger(newBits) || newBits < spec.minBits || newBits > spec.maxBits) {
    throw new Error(
      `${spec.kind} supports ${spec.minBits} to ${spec.maxBits} bits`
    );
  }

  const oldBits = target.bits ?? spec.defaultBits;
  if (oldBits === newBits) {
    return { nodes, wirePaths };
  }

  const oldPins = spec.pins(oldBits);
  const newPins = spec.pins(newBits);
  const aliases = spec.pinAliases;

  const oldInByName = new Map<
    string,
    { ref: InputRef; path?: [number, number][] }
  >();
  oldPins.inputNames.forEach((pinName, slot) => {
    oldInByName.set(pinName, {
      ref: target.inputs[slot] ?? null,
      path: wirePaths[`${nodeId}:${slot}`],
    });
  });

  const nextWirePaths: Record<string, [number, number][]> = { ...wirePaths };
  for (let slot = 0; slot < oldPins.inputNames.length; slot++) {
    delete nextWirePaths[`${nodeId}:${slot}`];
  }

  const nextInputs: InputRef[] = newPins.inputNames.map((pinName, slot) => {
    const match =
      oldInByName.get(pinName) ??
      (aliases[pinName] ? oldInByName.get(aliases[pinName]) : undefined);
    if (match && match.ref) {
      if (match.path) {
        nextWirePaths[`${nodeId}:${slot}`] = match.path;
      }
      return match.ref;
    }
    return null;
  });

  const newOutIndex = new Map<string, number>();
  newPins.outputNames.forEach((name, idx) => newOutIndex.set(name, idx));

  const nextNodes = nodes.map((n) => {
    if (n.id === nodeId) {
      return { ...n, bits: newBits, inputs: nextInputs };
    }
    let changed = false;
    const updatedInputs = n.inputs.map((ref, slot) => {
      if (!ref || ref[0] !== nodeId) return ref;
      changed = true;
      const oldOutName = oldPins.outputNames[ref[1]];
      const mappedName =
        oldOutName && newOutIndex.has(oldOutName)
          ? oldOutName
          : oldOutName
          ? aliases[oldOutName]
          : undefined;
      if (mappedName !== undefined && newOutIndex.has(mappedName)) {
        return [nodeId, newOutIndex.get(mappedName)!] as [number, number];
      }
      delete nextWirePaths[`${n.id}:${slot}`];
      return null;
    });
    return changed ? { ...n, inputs: updatedInputs } : n;
  });

  return { nodes: nextNodes, wirePaths: nextWirePaths };
}

export function getLibraryCategories(
  library: ComponentLibrary
): Array<{ category: string; kinds: string[] }> {
  const map = new Map<string, string[]>();
  for (const { category, kinds } of BUILTIN_CATEGORIES) {
    map.set(category, [...kinds]);
  }
  const sortedNames = Object.keys(library).sort((a, b) =>
    a.toLowerCase().localeCompare(b.toLowerCase())
  );
  for (const name of sortedNames) {
    const cat = library[name].category || "Custom";
    const list = map.get(cat) ?? [];
    list.push(name);
    map.set(cat, list);
  }
  return Array.from(map.entries()).map(([category, kinds]) => ({
    category,
    kinds,
  }));
}

export function mergeLibraries(
  base: ComponentLibrary,
  incoming?: ComponentLibrary
): ComponentLibrary {
  if (!incoming) return { ...base };
  const merged: ComponentLibrary = { ...base };
  const builtinLower = new Set(Array.from(BUILTIN_KINDS).map((k) => k.toLowerCase()));
  for (const [name, def] of Object.entries(incoming)) {
    if (!builtinLower.has(name.toLowerCase()) && !(name in merged)) {
      merged[name] = def;
    }
  }
  return merged;
}

export function normalizeCircuit(
  raw: unknown,
  existingLibrary: ComponentLibrary = {}
): { circuit: SerializedCircuit; mergedLibrary: ComponentLibrary } {
  if (!raw || typeof raw !== "object") {
    throw new Error("Invalid circuit file format");
  }
  const obj = raw as Record<string, unknown>;
  if (!Array.isArray(obj.nodes)) {
    throw new Error("Circuit JSON is missing a 'nodes' array");
  }

  const incomingComponents =
    obj.components && typeof obj.components === "object"
      ? (obj.components as ComponentLibrary)
      : {};
  const mergedLibrary = mergeLibraries(existingLibrary, incomingComponents);

  const nodes: CircuitNodeData[] = obj.nodes.map((entry) => {
    const e = entry as Record<string, unknown>;
    const id = Number(e.id);
    const kind = String(e.kind ?? "");
    const bits = typeof e.bits === "number" ? e.bits : undefined;
    const info = getNodePinInfo({ kind, bits }, mergedLibrary);
    const rawInputs = Array.isArray(e.inputs) ? e.inputs : [];
    const inputs: InputRef[] = Array.from({ length: info.maxInputs }, (_, i) => {
      const ref = rawInputs[i];
      if (ref === null || ref === undefined) return null;
      if (typeof ref === "number") return [ref, 0];
      if (Array.isArray(ref) && ref.length >= 2) {
        return [Number(ref[0]), Number(ref[1])];
      }
      return null;
    });
    const node: CircuitNodeData = {
      id,
      kind,
      name: typeof e.name === "string" && e.name.trim() ? e.name : `${kind}${id}`,
      inputs,
      x: Number(e.x ?? 0),
      y: Number(e.y ?? 0),
    };
    if (isSwitchLike(kind)) {
      node.state = Boolean(e.state);
    }
    if (info.bits !== undefined) {
      node.bits = info.bits;
    }
    return node;
  });

  // Validate no feedback loops
  evaluateCircuit(nodes, mergedLibrary);

  const wire_paths: Record<string, [number, number][]> = {};
  if (obj.wire_paths && typeof obj.wire_paths === "object") {
    for (const [k, pts] of Object.entries(
      obj.wire_paths as Record<string, unknown>
    )) {
      if (Array.isArray(pts)) {
        wire_paths[k] = pts
          .filter((p): p is [number, number] => Array.isArray(p) && p.length >= 2)
          .map((p) => [Number(p[0]), Number(p[1])]);
      }
    }
  }

  const strokes = Array.isArray(obj.strokes)
    ? obj.strokes
        .filter((s) => s && typeof s === "object" && Array.isArray((s as Record<string, unknown>).points))
        .map((s) => {
          const item = s as Record<string, unknown>;
          return {
            points: (item.points as unknown[])
              .filter((p): p is [number, number] => Array.isArray(p) && p.length >= 2)
              .map((p) => [Number(p[0]), Number(p[1])] as [number, number]),
            color: typeof item.color === "string" ? item.color : null,
          };
        })
    : [];

  const comments = Array.isArray(obj.comments)
    ? obj.comments
        .filter((c) => c && typeof c === "object")
        .map((c, idx) => {
          const item = c as Record<string, unknown>;
          return {
            id: typeof item.id === "number" ? item.id : idx + 1,
            x: Number(item.x ?? 0),
            y: Number(item.y ?? 0),
            text: String(item.text ?? ""),
          };
        })
    : [];

  return {
    circuit: {
      nodes,
      ...(Object.keys(incomingComponents).length > 0
        ? { components: incomingComponents }
        : {}),
      ...(Object.keys(wire_paths).length > 0 ? { wire_paths } : {}),
      ...(strokes.length > 0 ? { strokes } : {}),
      ...(comments.length > 0 ? { comments } : {}),
    },
    mergedLibrary,
  };
}
