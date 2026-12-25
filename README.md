# Logic Gate Simulator (v3)

A drag-and-wire sandbox for combinational and sequential logic circuits, written in Python with tkinter. No third-party dependencies.

```
python logic.py
```

Requires Python 3.8 or newer with tkinter.

## Files

| Path | Purpose |
|------|---------|
| `logic.py` | Entry point |
| `sim/parts.py` | Every part: gates, arithmetic, memory, buses, flip-flops, terminals |
| `sim/circuit.py` | Circuits, custom gates, saving to and from dictionaries |
| `sim/analysis.py` | Truth tables, state diagrams, K-map minimisation |
| `gui/app.py` | Main window, toolbars, shortcuts, simulation, part picker |
| `gui/canvas.py` | Mouse input, hit testing, selection |
| `gui/drawing.py` | Drawing and wire routing |
| `gui/documents.py` | Files, undo/redo, clipboard, autosave, SVG export |
| `gui/templates.py` | Example circuits |
| `gui/dialogs.py` | Editing and info dialogs |
| `gui/windows.py` | Truth table, state diagram and K-map windows |
| `gui/core.py` | Settings, themes, shapes, routing maths |
| `assets/` | Toolbar icons and optional app icon |
| `components.json` | Your custom gates, created automatically |

## Quick start

1. Pick a part in the left sidebar and click the board to place it.
2. With the **Select** tool, drag from an output dot to an input dot to wire them. You can also click to add corners along the way.
3. Use the **Input** tool to toggle switches and press buttons.
4. For clocked circuits, use **Run**, **Step** and **Reset**.

Or open **Templates** for a ready-made circuit: AND demo, half adder, full adder, D flip-flop toggle, 4-bit ripple counter, 4-stage buffer pipeline, or 7-segment counter (0–9). **Large Circuits** adds a 4×4 multiplier, a 16-bit gate-level adder and a 4-digit counter.

## Parts

| Category | Parts |
|----------|-------|
| Gates | AND, OR, NOT, NAND, NOR, XOR, XNOR |
| Adders | HALF ADDER, FULL ADDER (1–8 bits) |
| ALU | ALU (1–8 bits, default 4) |
| Encoding | ENCODER, DECODER (1–4 bits), 7SEG ENCODER, 7SEG DECODER |
| Multiplexing | MUX, DEMUX (1–4 select bits) |
| Memory | RAM (2–256 words of 4 bits) |
| Buses | BUS MERGE, BUS SPLIT (2–8 bits) |
| Sequential | CLOCK, SIGNAL GEN, BUFFER, REGISTER, COUNTER (1–8 bits) |
| Flip-flops | SR LATCH, D LATCH, SR FF, D FF, JK FF, T FF |
| Input / output | SWITCH, BUTTON, LAMP, 7-SEGMENT |

- Right-click a part and choose **Info** to see what it does and its pin values.
- Change bit width with **Set Bits** or the right-click menu.
- Double-click a CLOCK or SIGNAL GEN to set its frequency or pattern.
- The ALU selects with `S1 S0`: 00 ADD, 01 SUB, 10 AND, 11 OR. Flags are `Z` (zero), `C` (carry; 1 means no borrow on SUB), `N` (negative) and `V` (signed overflow). `C` and `V` are 0 for AND/OR.
- The 7SEG DECODER shows hex 0–F. The encoder reverses it, and its `V` output is 0 for unknown patterns.
- The COUNTER counts rising clock edges. `RST` clears it immediately.

## Tools and analysis

- **Toolbar tools:** Select, Input, Trace Connection, Pan, Omni-Eraser, Pen and Text Box.
- **K-Maps** (under **Analyze**): maps and minimal expressions for up to 4 switches.
- **Export SVG:** saves the whole board as a vector image.
- **Autosave:** unsaved work is written to `autosave.json` every 30 seconds and offered for recovery after a crash.
- **Search:** type in the box above the part list; `Enter` picks the best match.
- **RAM** writes on a rising `CLK` edge when `WE` is 1. A bus wire only connects a BUS MERGE to a BUS SPLIT of the same width.
- **Truth Table:** every SWITCH combination and the resulting LAMP values (up to 10 inputs).
- **State Diagram:** states reachable from reset, up to 6 inputs and 64 states. Edge-triggered parts need a CLOCK.
- **Create Gate:** turns the board into a reusable part. SWITCHes become inputs and LAMPs become outputs, ordered top to bottom. **Manage Gates** renames or deletes them.
- **Signal probe:** select a wire and press `P` to show its live value.

## Controls

| Input | Action |
|-------|--------|
| `1`–`7` | AND, OR, NOT, NAND, NOR, XOR, XNOR |
| `8` / `9` / `0` / `Shift+0` | SWITCH / BUTTON / LAMP / 7-SEGMENT |
| `R` / `F2` | Rotate / rename the selected part |
| `Delete` or `Backspace` | Delete selection |
| `Ctrl+A` | Select all |
| `Ctrl+C` / `Ctrl+V` | Copy / paste |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo |
| `Esc` or right-click | Cancel placement or wire |
| Mouse wheel | Zoom (25–300%) |
| `Space` + drag, or middle-drag | Pan |

Drag on empty board to box-select, and use `Shift` to add to the selection. **Snap** and **Light/Dark Mode** are in the top toolbar.

## Saving

Projects are saved as JSON, including parts, state, wire routes, annotations, probes and custom-gate definitions.

## Building a Windows executable

```
python -m PyInstaller --noconfirm --onefile --windowed ^
    --icon assets/icon.ico ^
    --add-data "assets;assets" ^
    --name LogicGateSimulator-v3 logic.py
```

On macOS/Linux, use `\` for line continuation. The result is written to `dist/`, and `components.json` is created next to the executable.

## Limitations

- Combinational feedback loops are rejected.
- While you drag parts, wires show a simplified route until you release.

## License

Personal / educational use. No warranty.
