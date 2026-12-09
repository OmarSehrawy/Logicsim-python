# Logic Gate Simulator

A small drag-and-wire logic gate sandbox built with Python and tkinter (no extra dependencies).

## Run

```
python view.py
```

No extra libraries needed. Gates are drawn on the canvas using the same 512x512 grid as the SVG files in `assests/` (the SVGs are kept as reference artwork).

## Structure

| File | Role |
|------|------|
| `main.py` | Logic only: `base_gate`, `AndGate`, `OrGate`, `NotGate`, `NandGate`, `NorGate`, `XorGate`, `XnorGate`, plus `Switch` (input), `Lamp` (output) and `Circuit` (holds nodes/wires, save/load). Never imports tkinter. |
| `view.py` | GUI only: menu bar, palette sidebar, canvas. Draws a `Circuit` and translates mouse events into `Circuit` calls. |

## Controls

- **Palette button, then click the canvas**: place a gate/switch/lamp (`Esc` cancels)
- **Drag a node**: move it
- **Drag from an output dot to an input dot**: connect a wire
- **Drag from a connected input dot**: pick the wire up again
- **Click a SWITCH**: toggle 0/1
- **Right-click a node**: delete it; **right-click an input dot**: remove its wire
- **New / Open / Save File**: circuits are saved as `.json`
