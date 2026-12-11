"""GUI layer of the gate simulator (tkinter).

Layout, matching the sketch:

    +----------------------------------------------------+
    | New File  Open File  Save File  Create Gate  ...   |   <- menu bar
    +-----------------+----------------------------------+
    | v Basic Gates   |                                  |
    |     AND         |                                  |
    |     OR          |             canvas               |
    | v Custom        |                                  |
    |     HALF ADDER  |                                  |
    +-----------------+----------------------------------+

All circuit behaviour lives in main.py. This file only draws a Circuit and
turns mouse events into calls on it. Positions are view data, so they are kept
here in `self.layout`.

Gates are drawn directly on the canvas, on the same 512x512 grid as the SVG
files in assests/, so the pin positions match those drawings. Custom gates are
drawn as labelled boxes.

Mouse:
    pick a part in the list, then click the canvas   place it (Esc or right-click cancels)
    drag a node                        move it
    drag from an output dot to an input dot   draw a wire
    drag from a wired input dot        pick the wire up again
    click a SWITCH                     toggle 0/1
    right-click a node                 Rename / Delete menu (+ Set bits on adders, muxes...)
    right-click an input dot           remove its wire

Truth Table: tries every combination of the SWITCHes on the board and lists
what the LAMPs show (switches are read top to bottom, lamps likewise).

Create Gate: build a circuit out of gates, SWITCH terminals (= inputs) and
LAMP terminals (= outputs), name the terminals, then press "Create Gate". The
result shows up in the picker and can be used like any other gate.
"""
import json
import os
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from main import Circuit, Library, ParametricGate, Switch, Lamp

LIBRARY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "components.json")

# Built-in gate shapes live on a 512x512 grid (same as the SVG files): input
# leads start at x=16, the output lead ends at x=496 / y=256, and two-input
# gates have their pins at y=160 and 352 (NOT has a single pin at y=256).
GATE_SIZE = 100                          # on-screen size of a gate
SCALE = GATE_SIZE / 512
SVG_IN_X, SVG_OUT_X, SVG_MID_Y = 16, 496, 256
SVG_PIN_Y = {1: [256], 2: [160, 352]}
SVG_TOP, SVG_BOTTOM = 105, 407           # vertical extent of the drawn gate
BUBBLE = (416, 256, 23)                  # inverter circle: x, y, radius

SWITCH_SIZE = (50, 40)
LAMP_SIZE = (40, 40)
PIN_SPACING = 26                         # IC / custom gate pin pitch
TITLE_ROW = 16                           # IC / custom gate title strip
PORT_HIT = 9

ON, OFF, INK = "#1a9d3a", "#777777", "#222222"


# ------------------------------------------------------------- geometry

def style(node):
    if isinstance(node, Switch):
        return "switch"
    if isinstance(node, Lamp):
        return "lamp"
    if hasattr(node, "input_names"):         # adders, muxes, custom gates...
        return "ic"
    return "gate"


def ic_title(node):
    bits = getattr(node, "bits", None)
    return node.kind if bits is None else f"{node.kind} ({bits}-bit)"


def ic_size(node):
    rows = max(len(node.inputs), node.n_outputs, 1)
    longest_in = max((len(n) for n in node.input_names), default=0)
    longest_out = max((len(n) for n in node.output_names), default=0)
    w = max(100, 6 * (longest_in + longest_out) + 40, 8 * len(ic_title(node)) + 24)
    return w, rows * PIN_SPACING + TITLE_ROW + 14


def node_size(node):
    kind = style(node)
    if kind == "switch":
        return SWITCH_SIZE
    if kind == "lamp":
        return LAMP_SIZE
    if kind == "ic":
        return ic_size(node)
    return GATE_SIZE, GATE_SIZE


def node_box(node):
    """Clickable area relative to the node's top-left: (x0, y0, x1, y1)."""
    w, h = node_size(node)
    if style(node) == "gate":
        return 0, SVG_TOP * SCALE, w, SVG_BOTTOM * SCALE
    return 0, 0, w, h


def label_y(node):
    """Where the node's name is written (just under the node)."""
    if style(node) == "gate":
        return SVG_BOTTOM * SCALE + 10
    return node_size(node)[1] + 10


def pin_y(count, height, index):
    free = height - TITLE_ROW
    return TITLE_ROW + (free - count * PIN_SPACING) / 2 + PIN_SPACING * (index + 0.5)


def input_port(node, pos, slot):
    kind = style(node)
    if kind == "gate":
        y = SVG_PIN_Y[len(node.inputs)][slot]
        return pos[0] + SVG_IN_X * SCALE, pos[1] + y * SCALE
    w, h = node_size(node)
    if kind == "ic":
        return pos[0], pos[1] + pin_y(len(node.inputs), h, slot)
    return pos[0], pos[1] + h / 2


def output_port(node, pos, pin=0):
    kind = style(node)
    if kind == "gate":
        return pos[0] + SVG_OUT_X * SCALE, pos[1] + SVG_MID_Y * SCALE
    w, h = node_size(node)
    if kind == "ic":
        return pos[0] + w, pos[1] + pin_y(node.n_outputs, h, pin)
    return pos[0] + w, pos[1] + h / 2


def cubic(p0, c1, c2, p1, steps=16):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * p1[0],
                    u**3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * p1[1]))
    return pts


def or_back(dx=0):
    return cubic((117 + dx, 407), (200 + dx, 300), (200 + dx, 212), (117 + dx, 105))


def gate_shapes(kind):
    """Gate drawing on the 512 grid: (lines, body polygon, back arc or None, inverted)."""
    inverted = kind in ("NAND", "NOR", "XNOR", "NOT")
    pins = SVG_PIN_Y[1 if kind == "NOT" else 2]
    if kind in ("AND", "NAND"):
        body = [(105, 105), (105, 407), (256, 407)]
        body += cubic((256, 407), (404, 407), (404, 105), (256, 105))
        tip, lead_to = 367, 105
    elif kind == "NOT":
        body = [(105, 111), (105, 401), (365, 256)]
        tip, lead_to = 365, 105
    else:                                          # OR, NOR, XOR, XNOR
        body = or_back()
        body += [(192, 105)]
        body += cubic((192, 105), (300, 105), (365, 190), (393, 256))
        body += cubic((393, 256), (365, 322), (300, 407), (192, 407))
        tip, lead_to = 393, 140
    lines = [((SVG_IN_X, y), (lead_to, y)) for y in pins]
    lines.append(((tip, SVG_MID_Y), (SVG_OUT_X, SVG_MID_Y)))
    back = or_back(-56) if kind in ("XOR", "XNOR") else None
    return lines, body, back, inverted


# --------------------------------------------------------------- dialog

class ComponentDialog(tk.Toplevel):
    """Asks for the name and picker category of a new gate. Sets .result."""

    def __init__(self, parent, categories):
        super().__init__(parent)
        self.title("Create Gate")
        self.transient(parent)
        self.resizable(False, False)
        self.result = None

        tk.Label(self, text="Name").grid(row=0, column=0, sticky="w", padx=10, pady=(12, 2))
        self.name = tk.Entry(self, width=30)
        self.name.grid(row=0, column=1, padx=10, pady=(12, 2))
        tk.Label(self, text="Category").grid(row=1, column=0, sticky="w", padx=10, pady=2)
        self.category = ttk.Combobox(self, values=categories, width=28)
        self.category.set("Custom")
        self.category.grid(row=1, column=1, padx=10, pady=2)
        tk.Label(self, justify="left", fg=OFF,
                 text="SWITCHes on the canvas become the inputs and LAMPs the\n"
                      "outputs, ordered top to bottom. Their names label the pins."
                 ).grid(row=2, column=0, columnspan=2, padx=10, pady=8)

        buttons = tk.Frame(self)
        buttons.grid(row=3, column=0, columnspan=2, pady=(0, 10))
        tk.Button(buttons, text="Create", width=9, command=self._ok).pack(side="left", padx=4)
        tk.Button(buttons, text="Cancel", width=9, command=self.destroy).pack(side="left", padx=4)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

        self.name.focus_set()
        self.grab_set()
        self.wait_window()

    def _ok(self):
        self.result = (self.name.get(), self.category.get())
        self.destroy()


class TruthTableWindow(tk.Toplevel):
    """Read-only table of every switch combination and the resulting lamps."""

    def __init__(self, parent, input_names, output_names, rows):
        super().__init__(parent)
        self.title("Truth Table")
        self.geometry("+%d+%d" % (parent.winfo_rootx() + 60, parent.winfo_rooty() + 60))

        n_in = len(input_names)
        # one column per input, a thin spacer, then one column per output
        headings = list(input_names) + [""] + list(output_names)
        ids = [f"c{i}" for i in range(len(headings))]
        tree = ttk.Treeview(self, columns=ids, show="headings",
                            height=min(len(rows), 16), selectmode="none")
        for i, (cid, text) in enumerate(zip(ids, headings)):
            spacer = i == n_in
            tree.heading(cid, text=text)
            tree.column(cid, width=14 if spacer else max(60, 9 * len(text) + 20),
                        anchor="center", stretch=not spacer)
        tree.tag_configure("odd", background="#f3f3f3")
        for k, (ins, outs) in enumerate(rows):
            values = [int(v) for v in ins] + [""] + [int(v) for v in outs]
            tree.insert("", "end", values=values, tags=("odd",) if k % 2 else ())

        scroll = ttk.Scrollbar(self, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.bind("<Escape>", lambda e: self.destroy())


# ------------------------------------------------------------------ app

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry("1000x660")
        self.library = Library()
        self.circuit = Circuit(self.library)
        self.layout = {}            # node id -> [x, y]
        self.path = None
        self.placing = None         # kind waiting for a canvas click
        self.drag = None
        self._build_ui()
        self._load_library()
        self._update_title()

    # ---- widgets

    def _build_ui(self):
        menubar = tk.Frame(self, bg="white")
        menubar.pack(fill="x")
        for text, cmd in (("New File", self.new_file),
                          ("Open File", self.open_file),
                          ("Save File", self.save_file),
                          ("Create Gate", self.create_gate),
                          ("Clear Board", self.clear_board),
                          ("Truth Table", self.show_truth_table)):
            tk.Button(menubar, text=text, command=cmd, relief="flat",
                      bg="white", activebackground="#e6e6e6",
                      padx=10, pady=6).pack(side="left")
        self.status = tk.Label(menubar, text="", bg="white")
        self.status.pack(side="right", padx=10)
        tk.Frame(self, height=2, bg="black").pack(fill="x")

        body = tk.Frame(self)
        body.pack(fill="both", expand=True)

        sidebar = tk.Frame(body, width=170, bg="white")
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.tree = ttk.Treeview(sidebar, show="tree", selectmode="browse")
        self.tree.column("#0", width=150)
        scroll = ttk.Scrollbar(sidebar, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_pick)
        tk.Frame(body, width=2, bg="black").pack(side="left", fill="y")

        self.canvas = tk.Canvas(body, bg="white", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<ButtonPress-3>", self.on_right_click)
        self.canvas.bind("<ButtonPress-2>", self.on_right_click)   # macOS
        self.bind("<Escape>", lambda e: self.arm(None))

    def _update_title(self):
        self.title(f"Logic Gates - {self.path or 'untitled'}")

    def say(self, msg="", ok=False):
        self.status.config(text=msg, fg="#1a7f37" if ok else "#b00020")

    # ---- picker

    def refresh_palette(self):
        was_open = {i: self.tk.getboolean(self.tree.item(i, "open"))
                    for i in self.tree.get_children()}
        self.tree.delete(*self.tree.get_children())
        for category, kinds in self.library.categories().items():
            iid = "cat:" + category
            self.tree.insert("", "end", iid=iid, text=category,
                             open=was_open.get(iid, True))
            for kind in kinds:
                self.tree.insert(iid, "end", iid=kind, text=kind)

    def on_pick(self, _event=None):
        picked = self.tree.selection()
        if picked and not picked[0].startswith("cat:"):
            self.arm(picked[0])

    def arm(self, kind):
        self.placing = kind
        if kind is None:
            self.tree.selection_remove(self.tree.selection())
        self.canvas.config(cursor="crosshair" if kind else "")
        self.say()

    # ---- library

    def _load_library(self):
        if os.path.exists(LIBRARY_PATH):
            try:
                self.library.load(LIBRARY_PATH)
            except Exception as exc:
                self.say(f"Could not read components.json: {exc}")
        self.refresh_palette()

    def _save_library(self):
        try:
            self.library.save(LIBRARY_PATH)
        except OSError as exc:
            self.say(f"Could not save components.json: {exc}")

    def create_gate(self):
        dialog = ComponentDialog(self, list(self.library.categories()))
        if not dialog.result:
            return
        name, category = dialog.result
        try:
            self.library.define(name, category, self.circuit, self.layout)
        except ValueError as exc:
            messagebox.showerror("Create Gate", str(exc))
            return
        self._save_library()
        self.refresh_palette()
        self.say(f"'{name.strip()}' added to the picker", ok=True)

    def clear_board(self):
        """Remove every part from the canvas (keeps the current file name)."""
        if not self.circuit.nodes:
            return
        if not messagebox.askokcancel("Clear Board",
                                      "Remove everything from the board?"):
            return
        self.circuit, self.layout = Circuit(self.library), {}
        self.arm(None)
        self.redraw()

    def show_truth_table(self):
        """Truth table of the board: SWITCHes are the inputs, LAMPs the outputs."""
        try:
            inputs, outputs, rows = self.circuit.truth_table(self.layout)
        except ValueError as exc:
            messagebox.showinfo("Truth Table", str(exc))
            return
        TruthTableWindow(self, inputs, outputs, rows)

    # ---- file menu

    def new_file(self):
        if self.circuit.nodes and not messagebox.askokcancel(
                "New File", "Discard the current circuit?"):
            return
        self._load(Circuit(self.library), {}, None)

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Circuit files", "*.json"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path) as f:
                circuit, layout = Circuit.from_dict(json.load(f), self.library)
        except Exception as exc:
            messagebox.showerror("Open File", f"Could not open file:\n{exc}")
            return
        self._save_library()                 # the file may have brought new gates
        self.refresh_palette()
        self._load(circuit, layout, path)

    def save_file(self):
        path = self.path or filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Circuit files", "*.json")])
        if not path:
            return
        with open(path, "w") as f:
            json.dump(self.circuit.to_dict(self.layout, include_library=True),
                      f, indent=2)
        self.path = path
        self._update_title()
        self.say("")

    def _load(self, circuit, layout, path):
        self.circuit, self.layout, self.path = circuit, layout, path
        self.arm(None)
        self._update_title()
        self.redraw()

    # ---- hit testing

    def node_at(self, x, y):
        for node in reversed(list(self.circuit.nodes.values())):
            nx, ny = self.layout[node.id]
            x0, y0, x1, y1 = node_box(node)
            if nx + x0 <= x <= nx + x1 and ny + y0 <= y <= ny + y1:
                return node
        return None

    def port_at(self, x, y):
        """('out', node, pin) or ('in', node, slot) near (x, y), else None."""
        for node in reversed(list(self.circuit.nodes.values())):
            pos = self.layout[node.id]
            for pin in range(node.n_outputs):
                px, py = output_port(node, pos, pin)
                if abs(px - x) <= PORT_HIT and abs(py - y) <= PORT_HIT:
                    return ("out", node, pin)
            for slot in range(len(node.inputs)):
                px, py = input_port(node, pos, slot)
                if abs(px - x) <= PORT_HIT and abs(py - y) <= PORT_HIT:
                    return ("in", node, slot)
        return None

    # ---- mouse

    def on_press(self, e):
        self.say()
        port = self.port_at(e.x, e.y)
        node = None if port else self.node_at(e.x, e.y)

        if self.placing and not port and not node:
            placed = self._place(self.placing, e.x, e.y)
            self.arm(None)
            if isinstance(placed, ParametricGate):
                self.say("Right-click it and choose 'Set bits' to change its width",
                         ok=True)
            return

        if port and port[0] == "out":
            self.drag = {"mode": "wire", "src": port[1], "pin": port[2],
                         "pos": (e.x, e.y)}
        elif port:                                   # input dot
            _, dst, slot = port
            src = dst.inputs[slot]
            if src:                                  # pick the wire back up
                pin = dst.input_pins[slot]
                self.circuit.disconnect(dst, slot)
                self.drag = {"mode": "wire", "src": src, "pin": pin,
                             "pos": (e.x, e.y)}
        elif node:
            nx, ny = self.layout[node.id]
            self.drag = {"mode": "move", "node": node, "moved": False,
                         "dx": e.x - nx, "dy": e.y - ny}
        self.redraw()

    def on_motion(self, e):
        d = self.drag
        if not d:
            return
        if d["mode"] == "move":
            d["moved"] = True
            self.layout[d["node"].id] = [max(0, e.x - d["dx"]), max(0, e.y - d["dy"])]
        else:
            d["pos"] = (e.x, e.y)
        self.redraw()

    def on_release(self, e):
        d, self.drag = self.drag, None
        if not d:
            return
        if d["mode"] == "wire":
            port = self.port_at(e.x, e.y)
            if port and port[0] == "in":
                try:
                    self.circuit.connect(d["src"], port[1], port[2], d["pin"])
                except ValueError as exc:
                    self.say(str(exc))
        elif not d["moved"] and isinstance(d["node"], Switch):
            d["node"].toggle()
        self.redraw()

    def on_right_click(self, e):
        if self.placing:                             # cancel a pending placement
            self.arm(None)
            return
        port = self.port_at(e.x, e.y)
        if port and port[0] == "in":
            self.circuit.disconnect(port[1], port[2])
            self.redraw()
            return
        node = self.node_at(e.x, e.y)
        if not node:
            return
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label=f"Rename '{node.name}'...",
                         command=lambda: self.rename(node))
        if isinstance(node, ParametricGate):
            menu.add_command(label=f"Set bits ({node.bits})...",
                             command=lambda: self.set_bits(node))
        menu.add_command(label="Delete", command=lambda: self.delete(node))
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    def rename(self, node):
        name = simpledialog.askstring("Rename", "New name:",
                                      initialvalue=node.name, parent=self)
        if name is None:
            return
        try:
            self.circuit.rename(node, name)
        except ValueError as exc:
            self.say(str(exc))
        self.redraw()

    def set_bits(self, node):
        bits = simpledialog.askinteger(
            "Set bits", f"{node.bits_label} ({node.min_bits}-{node.max_bits}):",
            initialvalue=node.bits, minvalue=node.min_bits, maxvalue=node.max_bits,
            parent=self)
        if bits is None:
            return
        try:
            self.circuit.set_bits(node, bits)
        except ValueError as exc:
            self.say(str(exc))
        self.redraw()

    def delete(self, node):
        self.circuit.remove(node)
        del self.layout[node.id]
        self.redraw()

    def _place(self, kind, x, y):
        try:
            node = self.circuit.add(kind)
        except ValueError as exc:
            self.say(str(exc))
            return None
        w, h = node_size(node)
        self.layout[node.id] = [max(0, x - w / 2), max(0, y - h / 2)]
        self.redraw()
        return node

    # ---- drawing

    def redraw(self):
        c = self.canvas
        c.delete("all")
        try:
            values = self.circuit.evaluate_all()
        except RuntimeError as exc:
            self.say(str(exc))
            values = {n.id: [False] * max(1, n.n_outputs)
                      for n in self.circuit.nodes.values()}

        for dst in self.circuit.nodes.values():      # wires under nodes
            for slot, src in enumerate(dst.inputs):
                if src:
                    pin = dst.input_pins[slot]
                    self._wire(output_port(src, self.layout[src.id], pin),
                               input_port(dst, self.layout[dst.id], slot),
                               values[src.id][pin])
        if self.drag and self.drag["mode"] == "wire":
            src, pin = self.drag["src"], self.drag["pin"]
            self._wire(output_port(src, self.layout[src.id], pin),
                       self.drag["pos"], values[src.id][pin])

        for node in self.circuit.nodes.values():
            self._draw_node(node, self.layout[node.id], values)

    def _wire(self, a, b, on):
        mid = (a[0] + b[0]) / 2
        self.canvas.create_line(a[0], a[1], mid, a[1], mid, b[1], b[0], b[1],
                                width=2, fill=ON if on else OFF)

    def _dot(self, p, on=False):
        self.canvas.create_oval(p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4,
                                fill=ON if on else "white", outline=INK)

    def _draw_gate(self, kind, x, y):
        c = self.canvas
        lines, body, back, inverted = gate_shapes(kind)

        def sc(pts):
            return [v for px, py in pts for v in (x + px * SCALE, y + py * SCALE)]

        for a, b in lines:
            c.create_line(sc([a, b]), width=2, fill=INK)
        c.create_polygon(sc(body), fill="white", outline=INK, width=2)
        if back:
            c.create_line(sc(back), width=2, fill=INK)
        if inverted:
            bx, by, r = BUBBLE
            c.create_oval(x + (bx - r) * SCALE, y + (by - r) * SCALE,
                          x + (bx + r) * SCALE, y + (by + r) * SCALE,
                          fill="white", outline=INK, width=2)

    def _draw_ic(self, node, x, y):
        c = self.canvas
        w, h = node_size(node)
        c.create_rectangle(x, y, x + w, y + h, fill="#f4f8ff", outline=INK, width=2)
        c.create_text(x + w / 2, y + TITLE_ROW / 2 + 2, text=ic_title(node),
                      font=("Helvetica", 9, "bold"))
        for slot, label in enumerate(node.input_names):
            py = y + pin_y(len(node.inputs), h, slot)
            c.create_text(x + 8, py, text=label, anchor="w", font=("Helvetica", 8))
        for pin, label in enumerate(node.output_names):
            py = y + pin_y(node.n_outputs, h, pin)
            c.create_text(x + w - 8, py, text=label, anchor="e", font=("Helvetica", 8))

    def _draw_node(self, node, pos, values):
        c, (x, y) = self.canvas, pos
        w, h = node_size(node)
        kind = style(node)

        if kind == "switch":
            c.create_rectangle(x, y, x + w, y + h, width=2, outline=INK,
                               fill="#b9efc6" if node.state else "#eeeeee")
            c.create_text(x + w / 2, y + h / 2, text="1" if node.state else "0",
                          font=("Helvetica", 16, "bold"))
        elif kind == "lamp":
            c.create_oval(x, y, x + w, y + h, width=2, outline=INK,
                          fill="#ffe14d" if values[node.id][0] else "#eeeeee")
        elif kind == "ic":
            self._draw_ic(node, x, y)
        else:
            self._draw_gate(node.kind, x, y)

        c.create_text(x + w / 2, y + label_y(node), text=node.name,
                      font=("Helvetica", 8), fill=OFF)

        for pin in range(node.n_outputs):
            self._dot(output_port(node, pos, pin), values[node.id][pin])
        for slot, src in enumerate(node.inputs):
            on = bool(src) and values[src.id][node.input_pins[slot]]
            self._dot(input_port(node, pos, slot), on)


if __name__ == "__main__":
    App().mainloop()
