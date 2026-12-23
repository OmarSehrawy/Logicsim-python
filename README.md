# Logic Gate Simulator (v3)

A drag-and-wire combinational and sequential logic gate sandbox written in Python with tkinter. Build digital circuits on a grid-aligned worktable, wire components together, trace live signal paths, run clocks and flip-flops, and save your work as JSON.

```
python view.py
```

Or run the standalone Windows executable at `dist/LogicGateSimulator-v3.exe`.

## Files

| File | Purpose |
|------|---------|
| `main.py` | Logic layer only — gates, adders, encoders/decoders, mux/demux, custom gates, 7-segment display. No tkinter. |
| `view.py` | GUI layer only — canvas, tools, dialogs, drawing. |
| `assets/icon.ico` & `assets/icon.png` | Application icon. |
| `components.json` | Your custom gates. Created automatically next to `view.py` (or next to the `.exe`). |
| `README.md` | This file. |

## Quick start

1. Run `python view.py`.
2. Pick **AND** from the left-hand picker.
3. Click the canvas to place the gate.
4. Pick **SWITCH**, place two of them to the left of the AND gate.
5. Pick **LAMP**, place it to the right.
6. Select the **Select** tool (top toolbar).
7. Drag from a switch's output dot to the AND gate's top input dot; repeat for the second switch and the bottom input; drag from the AND output to the lamp.
8. Click a switch to toggle it between `0` and `1`. The lamp lights when both switches are on.

## Controls

### Placing parts

- **Picker**: click a category in the left sidebar, then click a part name to arm it. Click the canvas to place it. `Esc` or right-click cancels placement.
- **Number keys** (when not typing in a text field):
  - `1` AND · `2` OR · `3` NOT · `4` NAND · `5` NOR · `6` XOR · `7` XNOR
  - `8` SWITCH · `9` BUTTON · `0` LAMP · `Shift+0` 7-SEGMENT

### Parts included

- **Basic gates**: AND, OR, NOT, NAND, NOR, XOR, XNOR
- **Adders**: HALF ADDER (1–8 bits), FULL ADDER (1–8 bits)
- **Encoding**: ENCODER (1–4 bits, with `V` valid output), DECODER (1–4 bits)
- **Multiplexing**: MUX (1–4 select bits), DEMUX (1–4 select bits)
- **Input / output**: SWITCH, BUTTON (momentary), LAMP, 7-SEGMENT

All parts and pins snap to the 20px grid when **Snap: ON**.

### Configuring bit width

Select an adder, encoder, decoder, mux, or demux and:

- Click **Set Bits** in the toolbar, or
- Right-click the part → **Set Bits (N-bit)...**

A dialog lets you pick a new width and previews the resulting pin count. Wires on pins whose names match (or 1-bit aliases) are preserved; wires on pins that disappear are disconnected.

### Naming parts

- Select a part and press **Rename**, `F2`, or double-click the part or its name label.
- Or right-click → **Rename**.

### Wiring

Two ways to draw a wire:

- **Drag**: press on an output dot, drag through the grid to an input dot, release.
- **Click-through-grid**: click an output dot, click grid intersections to add corners, then click an input dot to finish. `Esc` or right-click cancels.

Notes:

- Press on a wired input dot to pick a wire up and reroute it.
- Routing uses A\* around component bodies with a bend penalty, so wires avoid clipping through parts.
- Right-click a wire → **Delete Link**.
- You can also select a wire and press `Delete` / `Backspace`, or erase it with the Omni-Eraser.

### Selecting

- **Select** tool: click a part, wire, comment, or stroke to select it. `Shift+click` adds or toggles.
- **Select Box** tool: drag a rectangle anywhere on the canvas to select every item it touches. `Shift` extends the current selection.
- Drag any selected item to move the whole selection. `Ctrl+A` selects everything. `Delete` / `Backspace` removes the selection.
- While a group is selected, wires with both endpoints in the selection keep their routed paths (moved with the parts).

### Omni-Eraser

Switch to **Omni-Eraser** and click or drag across parts, wires, pen strokes, or comments to erase them. `Esc` or right-click exits.

### Zoom and pan

- Mouse wheel zooms in/out at the cursor.
- `-` / `100%` / `+` in the toolbar zoom around the canvas centre.
- **Pan** tool, middle-mouse drag, or `Space` + left-drag pans.
- Zoom range is 25%–300%.

### Display

- **Snap: ON / OFF**: toggle grid snapping (default ON).
- **Dark Mode / Light Mode**: toggle theme.

### Annotations

- **Pen** tool: freehand drawing. **Ink** cycles colors. Right-click a stroke to delete it or clear all strokes.
- **Text Box** tool: click the canvas to add a multi-line comment. Drag to move; double-click or right-click to edit or delete.

### Signal probes

Select a single wire and press `P`, or right-click it → **Add Probe**. A small badge appears at the midpoint of the wire showing `0` or `1` and updating live. Press `P` again to remove.

### Undo / redo

`Ctrl+Z` and `Ctrl+Y`. History covers layout, wire routes, probes, junctions, comments, and strokes (100 steps).

### Copy / paste

`Ctrl+C` / `Ctrl+V` duplicates the current selection 40px down-right. Internal wires, routes, probes, comments, and strokes are rebuilt at the new position.

### Templates

**Templates** in the toolbar offers three ready-to-edit circuits:

- AND Gate Demonstration
- Half Adder
- Full Adder

Loading a template replaces the current board after confirmation.

### Truth table

**Truth Table** enumerates every combination of SWITCH states and shows the resulting LAMP values in a scrollable window. Inputs are ordered top-to-bottom by position on the canvas; the top switch is the most significant bit.

### Save / open

- **New File**, **Open File**, **Save File** operate on JSON project files.
- The circuit, layout, wire routes, strokes, comments, probes, junctions, and embedded custom-gate definitions are all saved.
- On close, unsaved changes prompt before exiting.

### Custom gates

1. Build a circuit with at least one SWITCH (becomes an input) and one LAMP (becomes an output).
2. Arrange the switches and lamps vertically to control pin order (top = first).
3. Click **Create Gate**, give it a name and a category.
4. The gate appears in the picker and behaves like a built-in part. Its definition lives in `components.json`.

## Keyboard shortcuts

| Key | Action |
|-----|--------|
| `1`–`7` | Place AND/OR/NOT/NAND/NOR/XOR/XNOR |
| `8` | Place SWITCH |
| `9` | Place BUTTON |
| `0` | Place LAMP |
| `Shift+0` | Place 7-SEGMENT |
| `Delete` / `Backspace` | Delete selection |
| `Ctrl+A` | Select all |
| `F2` | Rename selected part |
| `Ctrl+Z` / `Ctrl+Y` | Undo / Redo |
| `Ctrl+C` / `Ctrl+V` | Copy / Paste selection |
| `P` | Toggle signal probe on the selected wire |
| `Esc` | Cancel placement / clear selection / cancel wire draft |
| `Space` + drag | Pan |
| Mouse wheel | Zoom |

The **Key List** button in the toolbar shows the same list in a popup.

## File format

Circuit files are JSON. Top-level keys:

- `nodes`: list of parts with id, kind, name, input wiring, position, state (switches), and bits (parametric parts).
- `components`: embedded custom-gate definitions.
- `wire_paths` (optional): per-wire routed waypoints, keyed `"dst_id:slot"`.
- `strokes` (optional): pen annotations.
- `comments` (optional): text boxes.
- `probes` (optional): signal-probe locations.
- `junctions` (optional): branch points from wired-branch operations.

Older files without the optional keys load fine.

## Building the Windows executable

```
python -m PyInstaller --noconfirm --onefile --windowed ^
    --icon assets/icon.ico ^
    --add-data "assets/icon.ico;assets" ^
    --add-data "assets/icon.png;assets" ^
    --name LogicGateSimulator-v3 view.py
```

(Use `\` line continuations on macOS/Linux.)

The resulting `dist/LogicGateSimulator-v3.exe` is standalone. `components.json` is created next to the executable.

## Architecture notes

- **`main.py`** is pure logic. It defines `base_gate`, the built-in gate classes, `ParametricGate` and its subclasses (`HalfAdder`, `FullAdder`, `Decoder`, `Encoder`, `Mux`, `Demux`), terminal classes (`Switch`, `ButtonSwitch`, `Lamp`, `SevenSegment`), `CustomGate`, `Library`, and `Circuit`. Evaluation is memoised; feedback loops raise an error.
- **`view.py`** is pure GUI. Dialogs share a small `_Dialog` base class; node drawing is dispatched through `_draw_node` to one helper per shape; a shared `_draw_pin_dots` handles all pin indicators. The router is A\* with a bend penalty and a 2048-entry geometry-keyed cache so redraws stay fast on larger boards.
- Custom gates wrap a private copy of the defining circuit, and their SWITCH/LAMP terminals become inputs/outputs.

## Known limitations

- Truth tables are limited to 10 inputs (1024 rows) to keep the window usable.
- The bit width of adders, encoders, decoders, muxes, and demuxes can only be changed via the Set Bits dialog.
- Feedback loops are rejected at connection time; they cannot be represented.
- Pin count of parametric blocks is fixed at placement time and only changes via Set Bits.

## License

Personal / educational use. No warranty.

## Credits

Built with Python's standard library (`tkinter`, `json`, `heapq`, `math`). No third-party dependencies.