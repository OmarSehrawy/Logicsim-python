import type { SerializedCircuit } from "./types";

export interface StarterTemplate {
  id: string;
  title: string;
  description: string;
  data: SerializedCircuit;
}

export const STARTER_TEMPLATES: StarterTemplate[] = [
  {
    id: "tpl-half-adder",
    title: "Half Adder (XOR + AND)",
    description:
      "Classic 1-bit binary half adder built from basic XOR and AND gates. Toggle switches A and B to compute SUM and CARRY.",
    data: {
      nodes: [
        { id: 1, kind: "SWITCH", name: "A", inputs: [], x: 100, y: 120, state: true },
        { id: 2, kind: "SWITCH", name: "B", inputs: [], x: 100, y: 240, state: false },
        {
          id: 3,
          kind: "XOR",
          name: "XOR1",
          inputs: [
            [1, 0],
            [2, 0],
          ],
          x: 280,
          y: 100,
        },
        {
          id: 4,
          kind: "AND",
          name: "AND1",
          inputs: [
            [1, 0],
            [2, 0],
          ],
          x: 280,
          y: 220,
        },
        { id: 5, kind: "LAMP", name: "SUM", inputs: [[3, 0]], x: 480, y: 120 },
        { id: 6, kind: "LAMP", name: "CARRY", inputs: [[4, 0]], x: 480, y: 240 },
      ],
      wire_paths: {
        "3:0": [[220, 140], [220, 120]],
        "3:1": [[240, 260], [240, 160]],
        "4:0": [[220, 140], [220, 240]],
        "4:1": [[240, 260], [240, 280]],
      },
      comments: [
        {
          id: 1,
          x: 100,
          y: 340,
          text: "Click switches A and B to toggle 0/1. Pick parts from the sidebar, drag from output pins to wire, or open Truth Table.",
        },
      ],
    },
  },
  {
    id: "tpl-2bit-adder",
    title: "2-Bit Full Adder",
    description:
      "Configurable 2-bit FULL ADDER IC adding operands A[1:0] + B[1:0] + CIN into S[1:0] and COUT. Right-click the IC to change bit width (1–8 bits).",
    data: {
      nodes: [
        { id: 1, kind: "SWITCH", name: "A0", inputs: [], x: 80, y: 80, state: true },
        { id: 2, kind: "SWITCH", name: "A1", inputs: [], x: 80, y: 140, state: false },
        { id: 3, kind: "SWITCH", name: "B0", inputs: [], x: 80, y: 200, state: true },
        { id: 4, kind: "SWITCH", name: "B1", inputs: [], x: 80, y: 260, state: true },
        { id: 5, kind: "SWITCH", name: "CIN", inputs: [], x: 80, y: 320, state: false },
        {
          id: 6,
          kind: "FULL ADDER",
          name: "FA1",
          bits: 2,
          inputs: [
            [1, 0],
            [2, 0],
            [3, 0],
            [4, 0],
            [5, 0],
          ],
          x: 260,
          y: 120,
        },
        { id: 7, kind: "LAMP", name: "S0", inputs: [[6, 0]], x: 540, y: 120 },
        { id: 8, kind: "LAMP", name: "S1", inputs: [[6, 1]], x: 540, y: 200 },
        { id: 9, kind: "LAMP", name: "COUT", inputs: [[6, 2]], x: 540, y: 280 },
      ],
      comments: [
        {
          id: 1,
          x: 260,
          y: 300,
          text: "A = 01 (1) + B = 11 (3) + CIN = 0 => 100 (4): S0=0, S1=0, COUT=1.",
        },
      ],
    },
  },
  {
    id: "tpl-7seg-demo",
    title: "7-Segment Display Bench",
    description:
      "Direct segment control for a 7-segment LED display (segments A–G). Currently displaying the digit '3'.",
    data: {
      nodes: [
        { id: 1, kind: "SWITCH", name: "SEG_A", inputs: [], x: 100, y: 60, state: true },
        { id: 2, kind: "SWITCH", name: "SEG_B", inputs: [], x: 100, y: 120, state: true },
        { id: 3, kind: "SWITCH", name: "SEG_C", inputs: [], x: 100, y: 180, state: true },
        { id: 4, kind: "SWITCH", name: "SEG_D", inputs: [], x: 100, y: 240, state: true },
        { id: 5, kind: "SWITCH", name: "SEG_E", inputs: [], x: 100, y: 300, state: false },
        { id: 6, kind: "SWITCH", name: "SEG_F", inputs: [], x: 100, y: 360, state: false },
        { id: 7, kind: "SWITCH", name: "SEG_G", inputs: [], x: 100, y: 420, state: true },
        {
          id: 8,
          kind: "7-SEGMENT",
          name: "DISP1",
          inputs: [
            [1, 0],
            [2, 0],
            [3, 0],
            [4, 0],
            [5, 0],
            [6, 0],
            [7, 0],
          ],
          x: 340,
          y: 160,
        },
      ],
      comments: [
        {
          id: 1,
          x: 340,
          y: 360,
          text: "Toggle switches A–G to draw any digit or character on the 7-segment LED display.",
        },
      ],
    },
  },
  {
    id: "tpl-decoder",
    title: "2-to-4 Binary Decoder",
    description:
      "A 2-bit address decoder activating one of four one-hot lamp outputs (D0–D3).",
    data: {
      nodes: [
        { id: 1, kind: "SWITCH", name: "A0", inputs: [], x: 100, y: 140, state: true },
        { id: 2, kind: "SWITCH", name: "A1", inputs: [], x: 100, y: 220, state: false },
        {
          id: 3,
          kind: "DECODER",
          name: "DEC1",
          bits: 2,
          inputs: [
            [1, 0],
            [2, 0],
          ],
          x: 260,
          y: 120,
        },
        { id: 4, kind: "LAMP", name: "D0", inputs: [[3, 0]], x: 520, y: 100 },
        { id: 5, kind: "LAMP", name: "D1", inputs: [[3, 1]], x: 520, y: 160 },
        { id: 6, kind: "LAMP", name: "D2", inputs: [[3, 2]], x: 520, y: 220 },
        { id: 7, kind: "LAMP", name: "D3", inputs: [[3, 3]], x: 520, y: 280 },
      ],
    },
  },
];
