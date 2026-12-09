"""GUI layer of the gate simulator (tkinter).

Layout, matching the sketch:

    +--------------------------------------+
    | New File  Open File  Save File       |   <- menu bar
    +--------+-----------------------------+
    | [AND]  |                             |
    | [OR ]  |          canvas             |
    | [...]  |                             |
    +--------+-----------------------------+

All circuit behaviour lives in main.py. This file only draws a Circuit and
turns mouse events into calls on it. Positions are view data, so they are kept
here in `self.layout`.

Gates are drawn directly on the canvas (no extra libraries). Their shapes are
defined on the same 512x512 grid as the SVG files in assests/, so the pin
positions match those drawings.

Mouse:
    palette button, then click canvas  place a node
    drag a node                        move it
    drag from an output dot to an input dot   draw a wire
    drag from a wired input dot        pick the wire up again
    click a SWITCH                     toggle 0/1
    right-click a node                 delete it
    right-click an input dot           remove its wire
"""
import json
import tkinter as tk
from tkinter import filedialog, messagebox

from main import Circuit, GATE_KINDS, Switch, Lamp

# Gate shapes live on a 512x512 grid (same as the SVG files): input leads start at x=16, the output lead
# ends at x=496 / y=256, and two-input gates have their pins at y=160 and 352
# (NOT has a single pin at y=256). Pin positions are read from that grid.
GATE_SIZE = 100                          # on-screen size of a gate
SCALE = GATE_SIZE / 512
SVG_IN_X, SVG_OUT_X, SVG_MID_Y = 16, 496, 256
SVG_PIN_Y = {1: [256], 2: [160, 352]}
SVG_TOP, SVG_BOTTOM = 105, 407           # vertical extent of the drawn gate
BUBBLE = (416, 256, 23)                  # inverter circle: x, y, radius

SWITCH_SIZE = (50, 40)
LAMP_SIZE = (40, 40)
PORT_HIT = 9

ON, OFF, INK = "#1a9d3a", "#777777", "#222222"


# ------------------------------------------------------------- geometry

def is_gate(node):
    return not isinstance(node, (Switch, Lamp))


def node_size(node):
    if isinstance(node, Switch):
        return SWITCH_SIZE
    if isinstance(node, Lamp):
        return LAMP_SIZE
    return GATE_SIZE, GATE_SIZE


def node_box(node):
    """Clickable area relative to the node's top-left: (x0, y0, x1, y1)."""
    w, h = node_size(node)
    if is_gate(node):
        return 0, SVG_TOP * SCALE, w, SVG_BOTTOM * SCALE
    return 0, 0, w, h


def input_port(node, pos, slot):
    if is_gate(node):
        y = SVG_PIN_Y[len(node.inputs)][slot]
        return pos[0] + SVG_IN_X * SCALE, pos[1] + y * SCALE
    w, h = node_size(node)
    return pos[0], pos[1] + h / 2


def output_port(node, pos):
    if is_gate(node):
        return pos[0] + SVG_OUT_X * SCALE, pos[1] + SVG_MID_Y * SCALE
    w, h = node_size(node)
    return pos[0] + w, pos[1] + h / 2


def has_output(node):
    return not isinstance(node, Lamp)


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
    """Gate drawing on the 512 grid: (lines, body polygon, back arc or None)."""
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
        body += cubic((117, 105), (192, 105), (192, 105), (192, 105), 1)
        body += cubic((192, 105), (300, 105), (365, 190), (393, 256))
        body += cubic((393, 256), (365, 322), (300, 407), (192, 407))
        tip, lead_to = 393, 140
    lines = [((SVG_IN_X, y), (lead_to, y)) for y in pins]
    lines.append(((tip, SVG_MID_Y), (SVG_OUT_X, SVG_MID_Y)))
    back = or_back(-56) if kind in ("XOR", "XNOR") else None
    return lines, body, back, inverted


# ------------------------------------------------------------------ app

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry("960x640")
        self.circuit = Circuit()
        self.layout = {}            # node id -> [x, y]
        self.path = None
        self.placing = None         # palette kind waiting for a canvas click
        self.drag = None
        self._build_ui()
        self._update_title()

    # ---- widgets

    def _build_ui(self):
        menubar = tk.Frame(self, bg="white")
        menubar.pack(fill="x")
        for text, cmd in (("New File", self.new_file),
                          ("Open File", self.open_file),
                          ("Save File", self.save_file)):
            tk.Button(menubar, text=text, command=cmd, relief="flat",
                      bg="white", activebackground="#e6e6e6",
                      padx=10, pady=6).pack(side="left")
        self.status = tk.Label(menubar, text="", bg="white", fg="#b00020")
        self.status.pack(side="right", padx=10)
        tk.Frame(self, height=2, bg="black").pack(fill="x")

        body = tk.Frame(self)
        body.pack(fill="both", expand=True)

        sidebar = tk.Frame(body, width=110, bg="white")
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.palette = {}
        for kind in GATE_KINDS + ["SWITCH", "LAMP"]:
            b = tk.Button(sidebar, text=kind, relief="groove", bd=3,
                          bg="white", pady=6,
                          command=lambda k=kind: self.arm(k))
            b.pack(fill="x", padx=8, pady=5)
            self.palette[kind] = b
        tk.Frame(body, width=2, bg="black").pack(side="left", fill="y")

        self.canvas = tk.Canvas(body, bg="white", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<ButtonPress-3>", self.on_right_click)
        self.bind("<Escape>", lambda e: self.arm(None))

    def _update_title(self):
        self.title(f"Logic Gates - {self.path or 'untitled'}")

    def say(self, msg=""):
        self.status.config(text=msg)

    # ---- palette

    def arm(self, kind):
        self.placing = None if kind == self.placing else kind
        for k, b in self.palette.items():
            b.config(bg="#cfe8ff" if k == self.placing else "white")
        self.canvas.config(cursor="crosshair" if self.placing else "")
        self.say()

    # ---- file menu

    def new_file(self):
        if self.circuit.nodes and not messagebox.askokcancel(
                "New File", "Discard the current circuit?"):
            return
        self._load(Circuit(), {}, None)

    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Circuit files", "*.json"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path) as f:
                circuit, layout = Circuit.from_dict(json.load(f))
        except Exception as exc:
            messagebox.showerror("Open File", f"Could not open file:\n{exc}")
            return
        self._load(circuit, layout, path)

    def save_file(self):
        path = self.path or filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Circuit files", "*.json")])
        if not path:
            return
        with open(path, "w") as f:
            json.dump(self.circuit.to_dict(self.layout), f, indent=2)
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
        """Returns ('out', node) or ('in', node, slot) near (x, y), else None."""
        for node in reversed(list(self.circuit.nodes.values())):
            pos = self.layout[node.id]
            if has_output(node):
                px, py = output_port(node, pos)
                if abs(px - x) <= PORT_HIT and abs(py - y) <= PORT_HIT:
                    return ("out", node)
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
            self._place(self.placing, e.x, e.y)
            self.arm(None)
            return

        if port and port[0] == "out":
            self.drag = {"mode": "wire", "src": port[1], "pos": (e.x, e.y)}
        elif port:                                   # input dot
            _, dst, slot = port
            src = dst.inputs[slot]
            if src:                                  # pick the wire back up
                self.circuit.disconnect(dst, slot)
                self.drag = {"mode": "wire", "src": src, "pos": (e.x, e.y)}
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
                    self.circuit.connect(d["src"], port[1], port[2])
                except ValueError as exc:
                    self.say(str(exc))
        elif not d["moved"] and isinstance(d["node"], Switch):
            d["node"].toggle()
        self.redraw()

    def on_right_click(self, e):
        port = self.port_at(e.x, e.y)
        if port and port[0] == "in":
            self.circuit.disconnect(port[1], port[2])
        else:
            node = self.node_at(e.x, e.y)
            if node:
                self.circuit.remove(node)
                del self.layout[node.id]
        self.redraw()

    def _place(self, kind, x, y):
        node = self.circuit.add(kind)
        w, h = node_size(node)
        self.layout[node.id] = [max(0, x - w / 2), max(0, y - h / 2)]
        self.redraw()

    # ---- drawing

    def redraw(self):
        c = self.canvas
        c.delete("all")
        try:
            values = {n.id: n.evaluate() for n in self.circuit.nodes.values()}
        except RuntimeError as exc:
            self.say(str(exc))
            values = {n.id: False for n in self.circuit.nodes.values()}

        for dst in self.circuit.nodes.values():      # wires under nodes
            for slot, src in enumerate(dst.inputs):
                if src:
                    self._wire(output_port(src, self.layout[src.id]),
                               input_port(dst, self.layout[dst.id], slot),
                               values[src.id])
        if self.drag and self.drag["mode"] == "wire":
            src = self.drag["src"]
            self._wire(output_port(src, self.layout[src.id]),
                       self.drag["pos"], values[src.id])

        for node in self.circuit.nodes.values():
            self._draw_node(node, self.layout[node.id], values[node.id])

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

    def _draw_node(self, node, pos, value):
        c, (x, y) = self.canvas, pos
        w, h = node_size(node)

        if isinstance(node, Switch):
            c.create_rectangle(x, y, x + w, y + h, width=2, outline=INK,
                               fill="#b9efc6" if node.state else "#eeeeee")
            c.create_text(x + w / 2, y + h / 2, text="1" if node.state else "0",
                          font=("Helvetica", 16, "bold"))
        elif isinstance(node, Lamp):
            c.create_oval(x, y, x + w, y + h, width=2, outline=INK,
                          fill="#ffe14d" if value else "#eeeeee")
        else:
            self._draw_gate(node.kind, x, y)
            c.create_text(x + w / 2, y + SVG_BOTTOM * SCALE + 10, text=node.kind,
                          font=("Helvetica", 8), fill=OFF)

        if has_output(node):
            self._dot(output_port(node, pos), value)
        for slot in range(len(node.inputs)):
            src = node.inputs[slot]
            self._dot(input_port(node, pos, slot), bool(src) and src.evaluate())


if __name__ == "__main__":
    App().mainloop()
