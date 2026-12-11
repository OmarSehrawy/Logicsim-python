# Logic Gate Simulator (v2)

Isolated v2 copy of the drag-and-wire logic gate sandbox in Python and tkinter.

```
python view.py
```

Or run the standalone Windows executable at `dist/LogicGateSimulator-v2.exe`.

- `main.py`: logic only (gates, adders, encoders/decoders, mux/demux, circuit, custom gates, 7-segment display). No tkinter.
- `view.py`: GUI only.
- `assets/icon.ico` & `assets/icon.png`: custom application icon.
- `components.json`: your custom gates, created automatically next to `view.py` (or next to the `.exe`).

## Controls

- **Place**: pick a part in the list (including **HALF ADDER**, **FULL ADDER**, **ENCODER**, **DECODER**, **MUX**, **DEMUX**, **MOMENTARY**, and **7-SEGMENT**), then click the canvas (`Esc` or right-click cancels). All parts and pins align cleanly to the 20px grid.
- **Momentary Switch (`MOMENTARY`)**: outputs `1` while pressed down and returns to `0` on release.
- **Adders (`HALF ADDER`, `FULL ADDER`)**: configurable 1–8 bit arithmetic blocks (`A + B` -> `SUM`, `CARRY`; or `A + B + CIN` -> `SUM`, `COUT`).
- **Encoders / Decoders (`ENCODER`, `DECODER`) & Mux / Demux (`MUX`, `DEMUX`)**: configurable 1–4 bit blocks (`2^n`-to-`n` priority encoder with valid `V`, `n`-to-`2^n` decoder, `2^n`-to-`1` multiplexer, `1`-to-`2^n` demultiplexer).
- **Set Bits**: select an adder, encoder, decoder, mux, or demux and click **Set Bits** in the toolbar, or right-click it -> **Set Bits (...)**.
- **Rename Parts**: click a part and press **Rename** (or `F2`), double-click a part or its name label, or right-click -> **Rename**.
- **Wire (draw through grid)**:
  - **Drag** from an output dot through the grid to an input dot, OR
  - **Click** an output dot, click grid intersections to route corners, and click an input dot to connect (`Esc` or right-click cancels).
  - Drag from a wired input dot to pick a wire up.
- **Select & Select Box**:
  - Click **Select** to interact with parts, toggle switches, draw wires, or drag on empty space to box-select.
  - Click **Select Box** to drag a selection rectangle anywhere on the canvas (even over parts or wires) to select multiple parts, wires, comments, and strokes (`Shift` adds/toggles; drag any selected item to move the group; `Ctrl+A` selects all; `Delete` / `Backspace` deletes the selection).
- **Delete Link**:
  - Click a wire to select it, then click **Delete Link** (or press `Delete` / `Backspace`), OR
  - Click **Delete Link** to enter delete mode and click any wire to delete that link, OR
  - Right-click a wire or input dot and choose **Delete Link**.
- **Omni-Eraser**: switch to **Omni-Eraser** and click or drag across any parts, wires, pen strokes, or comments to erase them (`Esc` or right-click exits).
- **Zoom & Pan**:
  - Scroll mouse wheel to zoom in/out at the cursor, or use `-` / `100%` / `+` in the toolbar.
  - Drag with the **Pan** tool, middle-mouse button, or hold `Space` + left-drag to pan across the worktable.
- **Snap**: toggle **Snap: ON / OFF** in the toolbar (defaults ON).
- **Dark Mode**: toggle **Dark Mode / Light Mode** in the toolbar.
- **Pen**: switch to **Pen** to draw freehand annotations on the canvas (use **Ink** to cycle colors; right-click a stroke to delete or clear strokes).
- **Text Box**: switch to **Text Box** and click the canvas to add a multi-line comment (drag to move, double-click or right-click to edit/delete).
- **Truth Table**: every switch combination and the resulting lamps.
- **Clear Board**: empties the canvas (parts, wire routes, strokes, and comments).

## Building the Windows `.exe`

```
python -m PyInstaller --noconfirm --onefile --windowed --icon assets/icon.ico --add-data "assets/icon.ico;assets" --add-data "assets/icon.png;assets" --name LogicGateSimulator-v2 view.py
```
