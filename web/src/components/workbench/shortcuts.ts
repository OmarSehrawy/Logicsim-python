export interface ShortcutEntry {
  keys: string[];
  description: string;
  note?: string;
}

export interface ShortcutGroup {
  id: string;
  title: string;
  items: ShortcutEntry[];
}

export const QUICK_PLACE_KEYS: Record<string, string> = {
  "1": "AND",
  "2": "OR",
  "3": "NOT",
  "4": "NAND",
  "5": "NOR",
  "6": "XOR",
  "7": "XNOR",
  "8": "SWITCH",
  "9": "LAMP",
  "0": "7-SEGMENT",
};

export const SHORTCUT_GROUPS: ShortcutGroup[] = [
  {
    id: "tools",
    title: "Tools & Modes",
    items: [
      { keys: ["V"], description: "Select tool (move, wire, toggle)" },
      { keys: ["H"], description: "Pan canvas tool" },
      { keys: ["Space"], description: "Hold + drag to pan anytime" },
      { keys: ["X"], description: "Delete Link tool (or delete selected wire)" },
      { keys: ["P"], description: "Pen freehand annotation tool" },
      { keys: ["I"], description: "Cycle pen ink color" },
      { keys: ["N"], description: "Text Box sticky note tool" },
      { keys: ["Esc"], description: "Cancel placement / wire / close modal" },
    ],
  },
  {
    id: "editing",
    title: "Component & Wire Editing",
    items: [
      { keys: ["Del"], description: "Delete selected component or wire", note: "or Backspace" },
      { keys: ["F2"], description: "Rename selected component" },
      { keys: ["B"], description: "Configure bit width (Adders, Mux, Decoder...)" },
      { keys: ["D"], description: "Duplicate selected component" },
      { keys: ["Enter"], description: "Toggle selected SWITCH (0 / 1)" },
      { keys: ["←", "↑", "↓", "→"], description: "Nudge selected part by 1 grid cell", note: "Shift = fine 4px" },
      { keys: ["Ctrl", "Z"], description: "Undo last change" },
      { keys: ["Ctrl", "Y"], description: "Redo change", note: "or Ctrl+Shift+Z" },
    ],
  },
  {
    id: "quick-place",
    title: "Quick Place Parts",
    items: [
      { keys: ["1"], description: "Arm AND gate" },
      { keys: ["2"], description: "Arm OR gate" },
      { keys: ["3"], description: "Arm NOT gate" },
      { keys: ["4"], description: "Arm NAND gate" },
      { keys: ["5"], description: "Arm NOR gate" },
      { keys: ["6"], description: "Arm XOR gate" },
      { keys: ["7"], description: "Arm XNOR gate" },
      { keys: ["8"], description: "Arm SWITCH input" },
      { keys: ["9"], description: "Arm LAMP output" },
      { keys: ["0"], description: "Arm 7-SEGMENT display" },
      { keys: ["/"], description: "Focus sidebar parts search" },
    ],
  },
  {
    id: "view",
    title: "View & Canvas",
    items: [
      { keys: ["+"], description: "Zoom in", note: "or =" },
      { keys: ["-"], description: "Zoom out" },
      { keys: ["Ctrl", "0"], description: "Reset zoom to 100%" },
      { keys: ["F"], description: "Fit entire circuit to screen" },
      { keys: ["G"], description: "Toggle 20px Snap to Grid" },
      { keys: ["M"], description: "Toggle Dark / Light mode" },
    ],
  },
  {
    id: "workspace",
    title: "Circuit & Workspace",
    items: [
      { keys: ["Ctrl", "S"], description: "Save & Share circuit link" },
      { keys: ["Ctrl", "O"], description: "Open Circuits & Templates browser" },
      { keys: ["Ctrl", "E"], description: "Export circuit as .json" },
      { keys: ["T"], description: "Open Truth Table" },
      { keys: ["C"], description: "Create Custom IC Gate" },
      { keys: ["?"], description: "Open / close Keyboard Shortcuts Guide" },
    ],
  },
];

export const MOUSE_TIPS: Array<{ gesture: string; action: string }> = [
  { gesture: "Drag output pin → input pin", action: "Route an orthogonal wire directly" },
  { gesture: "Click output → corners → input", action: "Route a custom multi-corner wire through grid" },
  { gesture: "Drag from wired input pin", action: "Pick up and re-route an existing wire" },
  { gesture: "Double-click part or label", action: "Rename component or edit text note" },
  { gesture: "Right-click anywhere", action: "Context menu (Rename, Set Bits, Delete Link)" },
  { gesture: "Mouse wheel / Middle-drag", action: "Zoom at cursor / Pan canvas" },
];
