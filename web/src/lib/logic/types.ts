export type BuiltinGateKind =
  | "AND"
  | "OR"
  | "NOT"
  | "NAND"
  | "NOR"
  | "XOR"
  | "XNOR";

export type ParametricKind =
  | "HALF ADDER"
  | "FULL ADDER"
  | "ENCODER"
  | "DECODER"
  | "MUX"
  | "DEMUX";

export type IOAxisKind = "SWITCH" | "MOMENTARY" | "LAMP" | "7-SEGMENT";

export type BuiltinKind = BuiltinGateKind | ParametricKind | IOAxisKind;

export type NodeKind = BuiltinKind | (string & {});

export type NodeStyle =
  | "gate"
  | "ic"
  | "switch"
  | "momentary"
  | "lamp"
  | "sevenseg";

export const BUILTIN_CATEGORIES: ReadonlyArray<{
  category: string;
  kinds: BuiltinKind[];
}> = [
  { category: "Basic Gates", kinds: ["AND", "OR", "NOT"] },
  { category: "Compound Gates", kinds: ["NAND", "NOR", "XOR", "XNOR"] },
  { category: "Adders", kinds: ["HALF ADDER", "FULL ADDER"] },
  { category: "Encoding", kinds: ["ENCODER", "DECODER"] },
  { category: "Multiplexing", kinds: ["MUX", "DEMUX"] },
  {
    category: "Input / Output",
    kinds: ["SWITCH", "MOMENTARY", "LAMP", "7-SEGMENT"],
  },
];

export const BUILTIN_KINDS = new Set<string>(
  BUILTIN_CATEGORIES.flatMap((c) => c.kinds)
);

export const GATE_KINDS = new Set<string>([
  "AND",
  "OR",
  "NOT",
  "NAND",
  "NOR",
  "XOR",
  "XNOR",
]);

export const PARAMETRIC_KINDS = new Set<string>([
  "HALF ADDER",
  "FULL ADDER",
  "ENCODER",
  "DECODER",
  "MUX",
  "DEMUX",
]);

export type InputRef = [number, number] | null;

export interface CircuitNodeData {
  id: number;
  kind: string;
  name: string;
  inputs: InputRef[];
  x: number;
  y: number;
  state?: boolean;
  bits?: number;
}

export interface StrokeData {
  points: [number, number][];
  color: string | null;
}

export interface CommentData {
  id: number;
  x: number;
  y: number;
  text: string;
}

export interface SerializedCircuit {
  nodes: CircuitNodeData[];
  components?: Record<string, CustomGateDefinition>;
  wire_paths?: Record<string, [number, number][]>;
  strokes?: StrokeData[];
  comments?: CommentData[];
}

export interface CustomGateDefinition {
  name: string;
  category: string;
  circuit: SerializedCircuit;
  input_ids: number[];
  output_ids: number[];
}

export type ComponentLibrary = Record<string, CustomGateDefinition>;

export interface NodePinInfo {
  style: NodeStyle;
  maxInputs: number;
  nOutputs: number;
  inputNames: string[];
  outputNames: string[];
  bits?: number;
}

export interface TruthTableResult {
  inputNames: string[];
  outputNames: string[];
  rows: Array<{ inputs: boolean[]; outputs: boolean[] }>;
}

export interface CircuitSummary {
  id: string;
  title: string;
  description: string;
  isTemplate: boolean;
  nodeCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface CircuitRecord extends CircuitSummary {
  data: SerializedCircuit;
}
