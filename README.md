# Logic Gate Simulator

A drag-and-wire logic gate sandbox in Python and tkinter (no extra libraries).

```
python view.py
```

- `main.py`: logic only (gates, circuit, custom gates). No tkinter.
- `view.py`: GUI only.
- `components.json`: your custom gates, created automatically.

## Controls

- **Place**: pick a part in the list, then click the canvas (`Esc` or right-click cancels).
- **Wire**: drag from an output dot to an input dot; drag from a wired input dot to pick the wire up.
- **Switch**: click to toggle.
- **Right-click** a part: rename or delete. On ADDER, DECODER, ENCODER, MUX and DEMUX it also offers **Set bits**; wires stay attached to pins that still exist. For all but ADDER the bit count is the number of address/select lines (2^n data lines); an ENCODER gives priority to the highest input. Right-click an input dot: remove its wire.
- **Truth Table**: every switch combination and the resulting lamps.
- **Clear Board**: empties the canvas.

## Custom gates

Build a circuit with a SWITCH per input and a LAMP per output, name them, then press **Create Gate** and choose a name and category. The terminal names label the pins, ordered top to bottom. To remove a custom gate, delete its entry from `components.json`.
