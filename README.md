# Logic Gate Simulator

A drag-and-wire logic gate sandbox built with Python and tkinter (no extra libraries).

## Run

```
python view.py
```

## Structure

| File | Role |
|------|------|
| `main.py` | Logic only: gate classes (`AndGate`, `OrGate`, `NotGate`, `NandGate`, `NorGate`, `XorGate`, `XnorGate`), `Switch` / `Lamp` terminals, `CustomGate`, `Library` (custom gate definitions) and `Circuit` (nodes, wires, save/load). Never imports tkinter. |
| `view.py` | GUI only: menu bar, categorised picker, canvas, dialogs. Draws a `Circuit` and turns mouse events into `Circuit` calls. |
| `components.json` | Created automatically; your custom gates, kept between sessions. |
| `assests/` | Reference SVG artwork. The gate shapes in `view.py` use the same 512x512 grid. |

## Using it

- **Place a part**: pick it in the list on the left (grouped by category), then click the canvas. `Esc` cancels.
- **Wire**: drag from an output dot to an input dot. Drag from a wired input dot to pick the wire up again.
- **Switch**: click to toggle 0/1.
- **Clear Board**: removes everything from the canvas (asks first; your custom gates and the current file name stay).
- **Name things**: right-click a gate, switch or lamp, then *Rename*. Right-click also offers *Delete*. Right-click an input dot to remove its wire.

## Creating your own gates

1. Build the circuit from gates. Use a **SWITCH** for every input and a **LAMP** for every output, and rename them (`A`, `B`, `SUM`, `CARRY`, ...).
2. Press **Create Gate**, give it a name and a category (pick an existing one or type a new one).
3. The new gate appears in the picker under that category and behaves like any built-in gate. Its pins are labelled with the terminal names and ordered top to bottom as they were on the canvas.

Custom gates can be used inside other custom gates (a full adder from two half adders, and so on).
Saved circuit files embed the custom gates they need, so they open on other machines. To remove a custom gate, delete its entry from `components.json`.
