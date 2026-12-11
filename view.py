"""GUI layer of the gate simulator v2 (tkinter).

Features:
- Grid-aligned parts (gates, switches, momentary buttons, lamps, 7-segment, adders, custom ICs)
- Interactive grid-routed wire drawing (drag or click corners through the grid)
- Select Box multi-selection (drag to select, move, or delete groups of parts, wires, comments, strokes)
- Single-link deletion and Omni-Eraser (click or sweep across any part, wire, stroke, or comment)
- Part renaming (toolbar / F2 / double-click / right-click)
- Zoom in/out (mouse wheel & toolbar) and worktable panning (Pan tool / middle-drag / Space+drag)
- Dark mode toggle, snap-to-grid toggle, pen annotation tool, text box comments
- Custom logic-gate app icon
"""
import json
import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from main import (
    Circuit,
    CustomGate,
    Lamp,
    Library,
    MomentarySwitch,
    ParametricGate,
    SevenSegment,
    Switch,
)


def _app_dir():
    """Directory for user data (components.json), supporting frozen EXEs."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _resource_path(rel_path):
    """Locate bundled read-only assets in source or PyInstaller _MEIPASS."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel_path)


LIBRARY_PATH = os.path.join(_app_dir(), "components.json")

GRID_SIZE = 20
MIN_ZOOM, MAX_ZOOM = 0.25, 3.0

# Built-in gate shapes live on a 512x512 grid, mapped onto a 100x80 grid-aligned
# bounding box so all input pins (y=20, 60 or y=40) and output pin (x=100, y=40)
# sit directly on GRID_SIZE intersections when snapped.
SVG_IN_X, SVG_OUT_X, SVG_MID_Y = 16, 496, 256
SVG_PIN_Y = {1: [256], 2: [160, 352]}
SVG_TOP, SVG_BOTTOM = 105, 407
BUBBLE = (416, 256, 23)                  # inverter circle: x, y, radius

GATE_W = 100                             # 5 grid cells
GATE_H = 80                              # 4 grid cells
GATE_SCALE_X = GATE_W / (SVG_OUT_X - SVG_IN_X)
GATE_SCALE_Y = GRID_SIZE / 96

SWITCH_SIZE = (60, 40)                   # 3x2 grid cells -> output at (60, 20)
MOMENTARY_SIZE = (60, 40)                # 3x2 grid cells -> output at (60, 20)
LAMP_SIZE = (40, 40)                     # 2x2 grid cells -> input at (0, 20)
SEVENSEG_SIZE = (120, 160)               # 6x8 grid cells -> inputs at y=20..140
SEVENSEG_PIN_PITCH = GRID_SIZE
PIN_SPACING = GRID_SIZE                  # IC / custom gate pin pitch on grid
TITLE_ROW = GRID_SIZE                    # IC / custom gate title strip on grid
PORT_HIT = 9
ERASER_RADIUS = 10

PEN_COLORS = [
    ("Auto", None),
    ("Red", "#e53935"),
    ("Blue", "#1e88e5"),
    ("Green", "#43a047"),
    ("Amber", "#fb8c00"),
    ("Purple", "#8e24aa"),
]

THEMES = {
    "light": {
        "bg": "#ffffff",
        "panel_bg": "#f7f8fa",
        "tree_bg": "#ffffff",
        "tree_sel": "#d8e6ff",
        "border": "#222222",
        "text": "#111111",
        "muted": "#666666",
        "btn_bg": "#f7f8fa",
        "btn_active": "#e4e7ec",
        "btn_on": "#cfe2ff",
        "btn_danger_on": "#f8d7da",
        "grid": "#e6eaf0",
        "ink": "#222222",
        "select_box": "#1e88e5",
        "gate_fill": "#ffffff",
        "custom_fill": "#f4f8ff",
        "switch_on": "#b9efc6",
        "switch_off": "#eeeeee",
        "switch_text_on": "#0f5132",
        "switch_text_off": "#222222",
        "lamp_on": "#ffe14d",
        "lamp_off": "#eeeeee",
        "wire_on": "#1a9d3a",
        "wire_off": "#777777",
        "wire_sel": "#d93025",
        "wire_draft": "#1e88e5",
        "dot_off": "#ffffff",
        "seg_box": "#f0f2f5",
        "seg_screen": "#1d2026",
        "seg_on": "#ff3b30",
        "seg_off": "#343942",
        "seg_label_on": "#ffffff",
        "seg_label_off": "#7f8794",
        "comment_bg": "#fffbe6",
        "comment_border": "#d4b106",
        "comment_text": "#222222",
        "status_ok": "#1a7f37",
        "status_err": "#b00020",
        "table_odd": "#f3f3f3",
        "entry_bg": "#ffffff",
    },
    "dark": {
        "bg": "#181a1f",
        "panel_bg": "#21252b",
        "tree_bg": "#21252b",
        "tree_sel": "#364fc7",
        "border": "#3d4451",
        "text": "#e6edf3",
        "muted": "#9aa4b2",
        "btn_bg": "#21252b",
        "btn_active": "#2f3540",
        "btn_on": "#2b4c7e",
        "btn_danger_on": "#6b2630",
        "grid": "#252a33",
        "ink": "#d0d7de",
        "select_box": "#58a6ff",
        "gate_fill": "#282c34",
        "custom_fill": "#232a36",
        "switch_on": "#1f6f3b",
        "switch_off": "#2c313a",
        "switch_text_on": "#ffffff",
        "switch_text_off": "#e6edf3",
        "lamp_on": "#f5c518",
        "lamp_off": "#2c313a",
        "wire_on": "#3fb950",
        "wire_off": "#7d8590",
        "wire_sel": "#ff6b6b",
        "wire_draft": "#58a6ff",
        "dot_off": "#21252b",
        "seg_box": "#232730",
        "seg_screen": "#111317",
        "seg_on": "#ff453a",
        "seg_off": "#2c313b",
        "seg_label_on": "#ffffff",
        "seg_label_off": "#6f7785",
        "comment_bg": "#2b2a1f",
        "comment_border": "#9e8518",
        "comment_text": "#f0ead6",
        "status_ok": "#3fb950",
        "status_err": "#f85149",
        "table_odd": "#282c34",
        "entry_bg": "#282c34",
    },
}


# ------------------------------------------------------------- geometry

def _gx(px):
    return (px - SVG_IN_X) * GATE_SCALE_X


def _gy(py):
    return (py - SVG_MID_Y) * GATE_SCALE_Y + 40


def style(node):
    if isinstance(node, MomentarySwitch):
        return "momentary"
    if isinstance(node, Switch):
        return "switch"
    if isinstance(node, Lamp):
        return "lamp"
    if isinstance(node, SevenSegment):
        return "sevenseg"
    if isinstance(node, (CustomGate, ParametricGate)):
        return "ic"
    return "gate"


def ic_title(node):
    if isinstance(node, ParametricGate):
        return f"{node.kind} ({node.bits}-bit)"
    return node.kind


def ic_size(node):
    rows = max(len(node.inputs), node.n_outputs, 1)
    longest_in = max((len(n) for n in node.input_names), default=0)
    longest_out = max((len(n) for n in node.output_names), default=0)
    title = ic_title(node)
    w_raw = max(100, 6 * (longest_in + longest_out) + 40, 8 * len(title) + 24)
    w = ((w_raw + GRID_SIZE - 1) // GRID_SIZE) * GRID_SIZE
    h = (rows + 2) * GRID_SIZE
    return w, h


def node_size(node):
    kind = style(node)
    if kind == "switch":
        return SWITCH_SIZE
    if kind == "momentary":
        return MOMENTARY_SIZE
    if kind == "lamp":
        return LAMP_SIZE
    if kind == "sevenseg":
        return SEVENSEG_SIZE
    if kind == "ic":
        return ic_size(node)
    return GATE_W, GATE_H


def node_box(node):
    """Clickable area relative to the node's top-left: (x0, y0, x1, y1)."""
    w, h = node_size(node)
    if style(node) == "gate":
        return 0, _gy(SVG_TOP), w, _gy(SVG_BOTTOM)
    return 0, 0, w, h


def label_y(node):
    """Where the node's name is written (just under the node)."""
    if style(node) == "gate":
        return _gy(SVG_BOTTOM) + 10
    return node_size(node)[1] + 10


def ic_pin_y(count, rows, index):
    """Grid-aligned Y offset for an IC / custom gate pin."""
    start = TITLE_ROW + ((rows - count) // 2 + 1) * GRID_SIZE
    return start + index * GRID_SIZE


def input_port(node, pos, slot):
    kind = style(node)
    if kind == "gate":
        y = SVG_PIN_Y[len(node.inputs)][slot]
        return pos[0] + _gx(SVG_IN_X), pos[1] + _gy(y)
    if kind == "sevenseg":
        return pos[0], pos[1] + SEVENSEG_PIN_PITCH * (slot + 1)
    w, h = node_size(node)
    if kind == "ic":
        rows = max(len(node.inputs), node.n_outputs, 1)
        return pos[0], pos[1] + ic_pin_y(len(node.inputs), rows, slot)
    return pos[0], pos[1] + h / 2


def output_port(node, pos, pin=0):
    kind = style(node)
    if kind == "gate":
        return pos[0] + _gx(SVG_OUT_X), pos[1] + _gy(SVG_MID_Y)
    w, h = node_size(node)
    if kind == "ic":
        rows = max(len(node.inputs), node.n_outputs, 1)
        return pos[0] + w, pos[1] + ic_pin_y(node.n_outputs, rows, pin)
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


def _h_seg(x0, x1, cy, ht=5, gap=3):
    """Chamfered horizontal 7-segment polygon and its center point."""
    pts = [
        (x0 + gap, cy),
        (x0 + gap + ht, cy - ht),
        (x1 - gap - ht, cy - ht),
        (x1 - gap, cy),
        (x1 - gap - ht, cy + ht),
        (x0 + gap + ht, cy + ht),
    ]
    return pts, ((x0 + x1) / 2, cy)


def _v_seg(cx, y0, y1, ht=5, gap=3):
    """Chamfered vertical 7-segment polygon and its center point."""
    pts = [
        (cx, y0 + gap),
        (cx + ht, y0 + gap + ht),
        (cx + ht, y1 - gap - ht),
        (cx, y1 - gap),
        (cx - ht, y1 - gap - ht),
        (cx - ht, y0 + gap + ht),
    ]
    return pts, (cx, (y0 + y1) / 2)


def seven_segment_shapes():
    """Local polygons and label centers for segments A-G in an 80x136 screen."""
    lx, rx = 14, 66
    ty, my, by = 14, 68, 122
    return [
        ("A", *_h_seg(lx, rx, ty)),
        ("B", *_v_seg(rx, ty, my)),
        ("C", *_v_seg(rx, my, by)),
        ("D", *_h_seg(lx, rx, by)),
        ("E", *_v_seg(lx, my, by)),
        ("F", *_v_seg(lx, ty, my)),
        ("G", *_h_seg(lx, rx, my)),
    ]


SEVENSEG_POLYS = seven_segment_shapes()


def _point_to_segment_dist(px, py, ax, ay, bx, by):
    """Euclidean distance from point (px, py) to line segment (ax, ay)-(bx, by)."""
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _on_segment(px, py, qx, qy, rx, ry):
    return min(px, qx) <= rx <= max(px, qx) and min(py, qy) <= ry <= max(py, qy)


def _segments_intersect(a1, a2, b1, b2):
    """Return True if segment a1-a2 intersects segment b1-b2."""
    ax1, ay1 = a1
    ax2, ay2 = a2
    bx1, by1 = b1
    bx2, by2 = b2
    if max(ax1, ax2) < min(bx1, bx2) or max(bx1, bx2) < min(ax1, ax2):
        return False
    if max(ay1, ay2) < min(by1, by2) or max(by1, by2) < min(ay1, ay2):
        return False
    d1 = (bx2 - bx1) * (ay1 - by1) - (by2 - by1) * (ax1 - bx1)
    d2 = (bx2 - bx1) * (ay2 - by1) - (by2 - by1) * (ax2 - bx1)
    d3 = (ax2 - ax1) * (by1 - ay1) - (ay2 - ay1) * (bx1 - ax1)
    d4 = (ax2 - ax1) * (by2 - ay1) - (ay2 - ay1) * (bx2 - ax1)
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
        (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
    ):
        return True
    if d1 == 0 and _on_segment(bx1, by1, bx2, by2, ax1, ay1):
        return True
    if d2 == 0 and _on_segment(bx1, by1, bx2, by2, ax2, ay2):
        return True
    if d3 == 0 and _on_segment(ax1, ay1, ax2, ay2, bx1, by1):
        return True
    if d4 == 0 and _on_segment(ax1, ay1, ax2, ay2, bx2, by2):
        return True
    return False


def _segments_within(a1, a2, b1, b2, tol):
    """Return True if minimum distance between segments a1-a2 and b1-b2 is <= tol."""
    if _segments_intersect(a1, a2, b1, b2):
        return True
    return (
        _point_to_segment_dist(a1[0], a1[1], b1[0], b1[1], b2[0], b2[1]) <= tol
        or _point_to_segment_dist(a2[0], a2[1], b1[0], b1[1], b2[0], b2[1]) <= tol
        or _point_to_segment_dist(b1[0], b1[1], a1[0], a1[1], a2[0], a2[1]) <= tol
        or _point_to_segment_dist(b2[0], b2[1], a1[0], a1[1], a2[0], a2[1]) <= tol
    )


def _segment_intersects_rect(ax, ay, bx, by, rx0, ry0, rx1, ry1):
    """Liang-Barsky segment vs axis-aligned rectangle intersection."""
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - rx0), (dx, rx1 - ax),
                 (-dy, ay - ry0), (dy, ry1 - ay)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


def _rects_intersect(a, b):
    """Return True if axis-aligned rectangles (x0, y0, x1, y1) overlap."""
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def _polyline_intersects_rect(pts, rect):
    """Return True if polyline `pts` intersects `rect` (x0, y0, x1, y1)."""
    if not pts:
        return False
    if len(pts) == 1:
        x, y = pts[0]
        return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]
    return any(
        _segment_intersects_rect(ax, ay, bx, by, *rect)
        for (ax, ay), (bx, by) in zip(pts, pts[1:])
    )


def _simplify_orth(pts):
    """Collapse duplicate and collinear orthogonal vertices, erasing backtracks."""
    out = []
    for pt in pts:
        p = [pt[0], pt[1]]
        while True:
            if out and p == out[-1]:
                break
            if len(out) >= 2 and (
                (out[-2][0] == out[-1][0] == p[0]) or
                (out[-2][1] == out[-1][1] == p[1])
            ):
                out.pop()
                continue
            out.append(p)
            break
    return out


def _append_grid_step(path, target):
    """Extend an orthogonal polyline `path` to `target` along grid axes."""
    if not path:
        return [[target[0], target[1]]]
    lx, ly = path[-1]
    gx, gy = target
    if gx == lx and gy == ly:
        return path
    if gx == lx or gy == ly:
        return _simplify_orth(path + [[gx, gy]])
    elbow = [gx, ly] if abs(gx - lx) >= abs(gy - ly) else [lx, gy]
    return _simplify_orth(path + [elbow, [gx, gy]])


def _orth_polyline(a, waypoints, b, snap=True):
    """Build an orthogonal polyline from `a` through `waypoints` to `b`."""
    pts = [[a[0], a[1]]]
    if waypoints:
        for wp in waypoints:
            pts = _append_grid_step(pts, wp)
        pts = _append_grid_step(pts, b)
        return pts
    if a[0] == b[0] or a[1] == b[1]:
        return [list(a), list(b)]
    mid = (a[0] + b[0]) / 2
    if snap:
        mid = round(mid / GRID_SIZE) * GRID_SIZE
    return _simplify_orth([list(a), [mid, a[1]], [mid, b[1]], list(b)])


# --------------------------------------------------------------- dialogs

class ComponentDialog(tk.Toplevel):
    """Asks for the name and picker category of a new gate. Sets .result."""

    def __init__(self, parent, categories, theme):
        super().__init__(parent)
        self.title("Create Gate")
        self.transient(parent)
        self.resizable(False, False)
        self.configure(bg=theme["panel_bg"])
        self.result = None

        tk.Label(self, text="Name", bg=theme["panel_bg"], fg=theme["text"]
                 ).grid(row=0, column=0, sticky="w", padx=10, pady=(12, 2))
        self.name = tk.Entry(self, width=30, bg=theme["entry_bg"], fg=theme["text"],
                             insertbackground=theme["text"])
        self.name.grid(row=0, column=1, padx=10, pady=(12, 2))
        tk.Label(self, text="Category", bg=theme["panel_bg"], fg=theme["text"]
                 ).grid(row=1, column=0, sticky="w", padx=10, pady=2)
        self.category = ttk.Combobox(self, values=categories, width=28)
        self.category.set("Custom")
        self.category.grid(row=1, column=1, padx=10, pady=2)
        tk.Label(self, justify="left", bg=theme["panel_bg"], fg=theme["muted"],
                 text="SWITCHes on the canvas become the inputs and LAMPs the\n"
                      "outputs, ordered top to bottom. Their names label the pins."
                 ).grid(row=2, column=0, columnspan=2, padx=10, pady=8)

        buttons = tk.Frame(self, bg=theme["panel_bg"])
        buttons.grid(row=3, column=0, columnspan=2, pady=(0, 10))
        tk.Button(buttons, text="Create", width=9, command=self._ok,
                  bg=theme["btn_bg"], fg=theme["text"],
                  activebackground=theme["btn_active"]).pack(side="left", padx=4)
        tk.Button(buttons, text="Cancel", width=9, command=self.destroy,
                  bg=theme["btn_bg"], fg=theme["text"],
                  activebackground=theme["btn_active"]).pack(side="left", padx=4)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

        self.name.focus_set()
        self.grab_set()
        self.wait_window()

    def _ok(self):
        self.result = (self.name.get(), self.category.get())
        self.destroy()


class CommentDialog(tk.Toplevel):
    """Multi-line dialog to create or edit a canvas text comment."""

    def __init__(self, parent, theme, title="Comment", initial=""):
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.resizable(False, False)
        self.configure(bg=theme["panel_bg"])
        self.result = None

        tk.Label(self, text="Comment text (Ctrl+Enter to save):",
                 bg=theme["panel_bg"], fg=theme["text"]
                 ).pack(anchor="w", padx=10, pady=(10, 4))
        self.text = tk.Text(self, width=36, height=5, wrap="word",
                            bg=theme["entry_bg"], fg=theme["text"],
                            insertbackground=theme["text"],
                            font=("Helvetica", 10))
        self.text.pack(padx=10, pady=4)
        if initial:
            self.text.insert("1.0", initial)

        buttons = tk.Frame(self, bg=theme["panel_bg"])
        buttons.pack(pady=(4, 10))
        tk.Button(buttons, text="Save", width=9, command=self._ok,
                  bg=theme["btn_bg"], fg=theme["text"],
                  activebackground=theme["btn_active"]).pack(side="left", padx=4)
        tk.Button(buttons, text="Cancel", width=9, command=self.destroy,
                  bg=theme["btn_bg"], fg=theme["text"],
                  activebackground=theme["btn_active"]).pack(side="left", padx=4)
        self.text.bind("<Control-Return>", lambda e: (self._ok(), "break")[1])
        self.bind("<Escape>", lambda e: self.destroy())

        self.text.focus_set()
        self.grab_set()
        self.wait_window()

    def _ok(self):
        self.result = self.text.get("1.0", "end-1c").strip()
        self.destroy()


class BitsDialog(tk.Toplevel):
    """Dialog to change the bit width of a ParametricGate. Sets .result."""

    def __init__(self, parent, node, theme):
        super().__init__(parent)
        self.title("Set Bits")
        self.transient(parent)
        self.resizable(False, False)
        self.configure(bg=theme["panel_bg"])
        self.node = node
        self.result = None

        tk.Label(
            self, text=f"{node.kind} ({node.name})",
            font=("Helvetica", 10, "bold"),
            bg=theme["panel_bg"], fg=theme["text"],
        ).pack(anchor="w", padx=12, pady=(10, 4))

        row = tk.Frame(self, bg=theme["panel_bg"])
        row.pack(fill="x", padx=12, pady=4)
        tk.Label(
            row, text=f"{node.bits_label} ({node.min_bits}\u2013{node.max_bits}):",
            bg=theme["panel_bg"], fg=theme["text"],
        ).pack(side="left")

        self.var = tk.StringVar(value=str(node.bits))
        self.spin = tk.Spinbox(
            row, from_=node.min_bits, to=node.max_bits,
            textvariable=self.var, width=5, justify="center",
            bg=theme["entry_bg"], fg=theme["text"],
            buttonbackground=theme["btn_bg"],
            insertbackground=theme["text"],
        )
        self.spin.pack(side="right", padx=(10, 0))

        self.preview = tk.Label(
            self, text="", bg=theme["panel_bg"], fg=theme["muted"],
        )
        self.preview.pack(anchor="w", padx=12, pady=(2, 8))
        self.var.trace_add("write", lambda *_: self._update_preview())
        self._update_preview()

        buttons = tk.Frame(self, bg=theme["panel_bg"])
        buttons.pack(pady=(0, 10))
        tk.Button(buttons, text="Apply", width=9, command=self._ok,
                  bg=theme["btn_bg"], fg=theme["text"],
                  activebackground=theme["btn_active"]).pack(side="left", padx=4)
        tk.Button(buttons, text="Cancel", width=9, command=self.destroy,
                  bg=theme["btn_bg"], fg=theme["text"],
                  activebackground=theme["btn_active"]).pack(side="left", padx=4)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

        self.spin.focus_set()
        self.spin.selection_range(0, "end")
        self.grab_set()
        self.wait_window()

    def _parsed_bits(self):
        try:
            bits = int(self.var.get().strip())
        except ValueError:
            return None
        if self.node.min_bits <= bits <= self.node.max_bits:
            return bits
        return None

    def _update_preview(self):
        bits = self._parsed_bits()
        if bits is None:
            self.preview.config(
                text=f"Enter a whole number from {self.node.min_bits} to {self.node.max_bits}."
            )
            return
        in_names, out_names = self.node.pins(bits)
        kind = self.node.kind
        if kind == "DECODER":
            desc = f"{bits}-to-{2 ** bits} decoder"
        elif kind == "ENCODER":
            desc = f"{2 ** bits}-to-{bits} priority encoder"
        elif kind == "MUX":
            desc = f"{2 ** bits}-to-1 multiplexer"
        elif kind == "DEMUX":
            desc = f"1-to-{2 ** bits} demultiplexer"
        else:
            desc = f"{bits}-bit {kind.lower()}"
        self.preview.config(
            text=f"{desc} ({len(in_names)} in, {len(out_names)} out)"
        )

    def _ok(self):
        bits = self._parsed_bits()
        if bits is None:
            messagebox.showerror(
                "Set Bits",
                f"{self.node.kind} supports {self.node.min_bits} to {self.node.max_bits} bits.",
                parent=self,
            )
            return
        self.result = bits
        self.destroy()


class TruthTableWindow(tk.Toplevel):
    """Read-only table of every switch combination and the resulting lamps."""

    def __init__(self, parent, input_names, output_names, rows, theme):
        super().__init__(parent)
        self.title("Truth Table")
        self.configure(bg=theme["panel_bg"])
        self.geometry("+%d+%d" % (parent.winfo_rootx() + 60, parent.winfo_rooty() + 60))

        n_in = len(input_names)
        headings = list(input_names) + [""] + list(output_names)
        ids = [f"c{i}" for i in range(len(headings))]
        tree = ttk.Treeview(self, columns=ids, show="headings",
                            height=min(len(rows), 16), selectmode="none")
        for i, (cid, text) in enumerate(zip(ids, headings)):
            spacer = i == n_in
            tree.heading(cid, text=text)
            tree.column(cid, width=14 if spacer else max(60, 9 * len(text) + 20),
                        anchor="center", stretch=not spacer)
        tree.tag_configure("odd", background=theme["table_odd"])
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
        self.geometry("1220x740")
        self._set_app_icon()

        self.library = Library()
        self.circuit = Circuit(self.library)
        self.layout = {}            # node id -> [wx, wy]
        self.wire_paths = {}        # (dst_id, slot) -> [[wx, wy], ...]
        self.strokes = []           # [{"points": [[wx, wy], ...], "color": str|None}]
        self.comments = []          # [{"id": int, "x": float, "y": float, "text": str}]
        self._comment_boxes = {}    # comment id -> world (x0, y0, x1, y1)
        self._next_comment_id = 1
        self.path = None
        self.placing = None         # kind waiting for a canvas click
        self.tool = "select"        # "select", "select_box", "pan", "delete_link", "omni_eraser", "pen", "text"
        self.pen_color_idx = 0
        self.snap_enabled = True
        self.dark_mode = False
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._space_down = False
        self._pan_drag = None
        self._eraser_pos = None
        self.drag = None
        self.wire_draft = None      # active click-through-grid wire draft
        self.selected_nodes = set()     # set of node ids
        self.selected_wires = set()     # set of (dst_id, slot)
        self.selected_comments = set()  # set of comment ids
        self.selected_strokes = set()   # set of id(stroke)

        self.ttk_style = ttk.Style(self)
        self.ttk_style.theme_use("clam")

        self._build_ui()
        self._apply_theme()
        self._load_library()
        self._update_title()

    def _set_app_icon(self):
        ico = _resource_path(os.path.join("assets", "icon.ico"))
        png = _resource_path(os.path.join("assets", "icon.png"))
        if os.path.exists(ico):
            try:
                self.iconbitmap(ico)
            except tk.TclError:
                pass
        if os.path.exists(png):
            try:
                self._icon_img = tk.PhotoImage(file=png)
                self.iconphoto(True, self._icon_img)
            except tk.TclError:
                pass

    @property
    def theme(self):
        return THEMES["dark" if self.dark_mode else "light"]

    @property
    def selected_node(self):
        if len(self.selected_nodes) == 1:
            return self.circuit.nodes.get(next(iter(self.selected_nodes)))
        return None

    @selected_node.setter
    def selected_node(self, node):
        self.selected_nodes.clear()
        if node is not None:
            self.selected_nodes.add(node.id)

    @property
    def selected_wire(self):
        if len(self.selected_wires) == 1:
            return next(iter(self.selected_wires))
        return None

    @selected_wire.setter
    def selected_wire(self, wire):
        self.selected_wires.clear()
        if wire is not None:
            self.selected_wires.add(wire)

    def _clear_selection(self):
        self.selected_nodes.clear()
        self.selected_wires.clear()
        self.selected_comments.clear()
        self.selected_strokes.clear()

    def _has_selection(self):
        return bool(
            self.selected_nodes or self.selected_wires
            or self.selected_comments or self.selected_strokes
        )

    def _selection_count(self):
        return (len(self.selected_nodes) + len(self.selected_wires)
                + len(self.selected_comments) + len(self.selected_strokes))

    # ---- world / screen transforms

    def w2s(self, wx, wy):
        return wx * self.zoom + self.pan_x, wy * self.zoom + self.pan_y

    def s2w(self, sx, sy):
        return (sx - self.pan_x) / self.zoom, (sy - self.pan_y) / self.zoom

    def _lw(self, base=2):
        return max(1, round(base * self.zoom))

    def _font(self, size, weight=""):
        px = max(5, round(size * self.zoom))
        return ("Helvetica", px, weight) if weight else ("Helvetica", px)

    # ---- widgets

    def _build_ui(self):
        # Row 1: File, circuit actions, toggles, status
        self.bar1 = tk.Frame(self)
        self.bar1.pack(fill="x")

        self.menu_buttons = []
        for text, cmd in (("New File", self.new_file),
                          ("Open File", self.open_file),
                          ("Save File", self.save_file),
                          ("Create Gate", self.create_gate),
                          ("Clear Board", self.clear_board),
                          ("Truth Table", self.show_truth_table)):
            btn = tk.Button(self.bar1, text=text, command=cmd, relief="flat",
                            padx=9, pady=5)
            btn.pack(side="left")
            self.menu_buttons.append(btn)

        self.sep1 = tk.Frame(self.bar1, width=1)
        self.sep1.pack(side="left", fill="y", padx=5, pady=4)

        self.snap_btn = tk.Button(self.bar1, text="Snap: ON",
                                  command=self.toggle_snap, relief="flat",
                                  padx=9, pady=5)
        self.snap_btn.pack(side="left")

        self.theme_btn = tk.Button(self.bar1, text="Dark Mode",
                                   command=self.toggle_dark_mode, relief="flat",
                                   padx=9, pady=5)
        self.theme_btn.pack(side="left")

        self.status = tk.Label(self.bar1, text="")
        self.status.pack(side="right", padx=10)

        self.mid_divider = tk.Frame(self, height=1)
        self.mid_divider.pack(fill="x")

        # Row 2: Tools, rename, pen ink, zoom controls
        self.bar2 = tk.Frame(self)
        self.bar2.pack(fill="x")

        self.tool_buttons = {}
        for key, label in (("select", "Select"),
                           ("select_box", "Select Box"),
                           ("pan", "Pan"),
                           ("delete_link", "Delete Link"),
                           ("omni_eraser", "Omni-Eraser"),
                           ("pen", "Pen"),
                           ("text", "Text Box")):
            cmd = self.on_delete_link_btn if key == "delete_link" else (
                lambda k=key: self.set_tool(k)
            )
            btn = tk.Button(self.bar2, text=label, command=cmd,
                            relief="flat", padx=9, pady=5)
            btn.pack(side="left")
            self.tool_buttons[key] = btn

        self.rename_btn = tk.Button(self.bar2, text="Rename",
                                    command=self.rename_selected,
                                    relief="flat", padx=9, pady=5)
        self.rename_btn.pack(side="left")

        self.bits_btn = tk.Button(self.bar2, text="Set Bits",
                                  command=self.set_bits_selected,
                                  relief="flat", padx=9, pady=5)
        self.bits_btn.pack(side="left")

        self.pen_color_btn = tk.Button(self.bar2, text="Ink: Auto",
                                       command=self.cycle_pen_color,
                                       relief="flat", padx=8, pady=5)
        self.pen_color_btn.pack(side="left")

        self.sep2 = tk.Frame(self.bar2, width=1)
        self.sep2.pack(side="left", fill="y", padx=5, pady=4)

        self.zoom_label = tk.Label(self.bar2, text="Zoom:")
        self.zoom_label.pack(side="left", padx=(2, 2))
        self.zoom_out_btn = tk.Button(self.bar2, text=" - ",
                                      command=lambda: self.zoom_center(1 / 1.15),
                                      relief="flat", padx=5, pady=5)
        self.zoom_out_btn.pack(side="left")
        self.zoom_reset_btn = tk.Button(self.bar2, text="100%",
                                        command=self.reset_view,
                                        relief="flat", padx=7, pady=5)
        self.zoom_reset_btn.pack(side="left")
        self.zoom_in_btn = tk.Button(self.bar2, text=" + ",
                                     command=lambda: self.zoom_center(1.15),
                                     relief="flat", padx=5, pady=5)
        self.zoom_in_btn.pack(side="left")

        self.top_divider = tk.Frame(self, height=2)
        self.top_divider.pack(fill="x")

        # Main workspace: sidebar + canvas
        self.body = tk.Frame(self)
        self.body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(self.body, width=180)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.tree = ttk.Treeview(self.sidebar, show="tree", selectmode="browse")
        self.tree.column("#0", width=160)
        scroll = ttk.Scrollbar(self.sidebar, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_pick)
        self.side_divider = tk.Frame(self.body, width=2)
        self.side_divider.pack(side="left", fill="y")

        self.canvas = tk.Canvas(self.body, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<Motion>", self.on_hover)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Double-Button-1>", self.on_double_click)
        self.canvas.bind("<ButtonPress-2>", self.on_pan_press)
        self.canvas.bind("<B2-Motion>", self.on_pan_motion)
        self.canvas.bind("<ButtonRelease-2>", self.on_pan_release)
        self.canvas.bind("<ButtonPress-3>", self.on_right_click)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self.zoom_at(e.x, e.y, 1.15))
        self.canvas.bind("<Button-5>", lambda e: self.zoom_at(e.x, e.y, 1 / 1.15))
        self.canvas.bind("<Leave>", self._on_canvas_leave)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        self.bind("<Escape>", self._on_escape)
        self.bind("<Delete>", self._on_delete_key)
        self.bind("<BackSpace>", self._on_delete_key)
        self.bind("<Control-a>", self._on_select_all)
        self.bind("<Control-A>", self._on_select_all)
        self.bind("<F2>", lambda e: self.rename_selected())
        self.bind("<KeyPress-space>", self._on_space_down)
        self.bind("<KeyRelease-space>", self._on_space_up)

    def _apply_theme(self):
        t = self.theme
        self.configure(bg=t["panel_bg"])
        for bar in (self.bar1, self.bar2):
            bar.configure(bg=t["panel_bg"])
        self.body.configure(bg=t["bg"])
        self.sidebar.configure(bg=t["panel_bg"])
        self.canvas.configure(bg=t["bg"])
        self.top_divider.configure(bg=t["border"])
        self.mid_divider.configure(bg=t["border"])
        self.side_divider.configure(bg=t["border"])
        self.sep1.configure(bg=t["border"])
        self.sep2.configure(bg=t["border"])
        self.status.configure(bg=t["panel_bg"])
        self.zoom_label.configure(bg=t["panel_bg"], fg=t["muted"])

        for btn in (self.menu_buttons + [
            self.rename_btn, self.bits_btn, self.zoom_out_btn,
            self.zoom_reset_btn, self.zoom_in_btn
        ]):
            btn.configure(bg=t["btn_bg"], fg=t["text"],
                          activebackground=t["btn_active"],
                          activeforeground=t["text"])

        for key, btn in self.tool_buttons.items():
            active = self.tool == key
            on_bg = (t["btn_danger_on"]
                     if key in ("delete_link", "omni_eraser")
                     else t["btn_on"])
            btn.configure(bg=on_bg if active else t["btn_bg"],
                          fg=t["text"],
                          activebackground=t["btn_active"],
                          activeforeground=t["text"])

        color_name, color_hex = PEN_COLORS[self.pen_color_idx]
        self.pen_color_btn.configure(
            text=f"Ink: {color_name}",
            bg=t["btn_bg"],
            fg=color_hex or t["text"],
            activebackground=t["btn_active"],
            activeforeground=color_hex or t["text"],
        )

        self.snap_btn.configure(
            text="Snap: ON" if self.snap_enabled else "Snap: OFF",
            bg=t["btn_on"] if self.snap_enabled else t["btn_bg"],
            fg=t["text"],
            activebackground=t["btn_active"],
            activeforeground=t["text"],
        )
        self.theme_btn.configure(
            text="Light Mode" if self.dark_mode else "Dark Mode",
            bg=t["btn_on"] if self.dark_mode else t["btn_bg"],
            fg=t["text"],
            activebackground=t["btn_active"],
            activeforeground=t["text"],
        )
        self._update_zoom_label()

        self.ttk_style.configure(
            "Treeview",
            background=t["tree_bg"],
            fieldbackground=t["tree_bg"],
            foreground=t["text"],
            borderwidth=0,
        )
        self.ttk_style.map(
            "Treeview",
            background=[("selected", t["tree_sel"])],
            foreground=[("selected", t["text"])],
        )
        self.ttk_style.configure(
            "Treeview.Heading",
            background=t["panel_bg"],
            foreground=t["text"],
        )
        self.ttk_style.configure(
            "TCombobox",
            fieldbackground=t["entry_bg"],
            background=t["btn_bg"],
            foreground=t["text"],
        )
        self.redraw()

    def _update_zoom_label(self):
        self.zoom_reset_btn.configure(text=f"{round(self.zoom * 100)}%")

    def _update_title(self):
        self.title(f"Logic Gates v2 - {self.path or 'untitled'}")

    def say(self, msg="", ok=False):
        t = self.theme
        self.status.config(text=msg, fg=t["status_ok"] if ok else t["status_err"])

    def _typing_in_input(self):
        return isinstance(self.focus_get(), (tk.Entry, tk.Text, ttk.Combobox))

    def _on_escape(self, _event=None):
        self.arm(None)
        self.wire_draft = None
        self.drag = None
        self._clear_selection()
        if self.tool != "select":
            self.set_tool("select")
        else:
            self.say("")
            self.redraw()

    def _on_delete_key(self, _event=None):
        if self._typing_in_input():
            return
        if self._has_selection():
            self._delete_selection()

    def _on_select_all(self, _event=None):
        if self._typing_in_input():
            return
        self._clear_selection()
        self.selected_nodes.update(self.circuit.nodes.keys())
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src:
                    self.selected_wires.add((dst.id, slot))
        self.selected_comments.update(c["id"] for c in self.comments)
        self.selected_strokes.update(id(s) for s in self.strokes)
        if self._has_selection():
            self._announce_selection()
        self.redraw()
        return "break"

    def _on_canvas_leave(self, _event=None):
        if self._eraser_pos is not None:
            self._eraser_pos = None
            self.redraw()

    def _on_space_down(self, _event=None):
        if self._typing_in_input() or self._space_down:
            return
        self._space_down = True
        self.canvas.config(cursor="fleur")

    def _on_space_up(self, _event=None):
        if not self._space_down:
            return
        self._space_down = False
        self._pan_drag = None
        self._restore_cursor()

    def _restore_cursor(self):
        cursors = {
            "select": "crosshair" if self.placing else "",
            "select_box": "crosshair",
            "pan": "fleur",
            "delete_link": "X_cursor",
            "omni_eraser": "crosshair",
            "pen": "pencil",
            "text": "xterm",
        }
        self.canvas.config(cursor=cursors[self.tool])

    # ---- zoom & pan

    def on_wheel(self, e):
        factor = 1.15 if e.delta > 0 else 1 / 1.15
        self.zoom_at(e.x, e.y, factor)

    def zoom_at(self, sx, sy, factor):
        new_zoom = max(MIN_ZOOM, min(MAX_ZOOM, round(self.zoom * factor, 4)))
        if new_zoom == self.zoom:
            return
        wx, wy = self.s2w(sx, sy)
        self.zoom = new_zoom
        self.pan_x = sx - wx * self.zoom
        self.pan_y = sy - wy * self.zoom
        self._update_zoom_label()
        self.redraw()

    def zoom_center(self, factor):
        w = max(self.canvas.winfo_width(), 200)
        h = max(self.canvas.winfo_height(), 200)
        self.zoom_at(w / 2, h / 2, factor)

    def reset_view(self):
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._update_zoom_label()
        self.redraw()

    def on_pan_press(self, e):
        self._pan_drag = {"sx": e.x, "sy": e.y, "px": self.pan_x, "py": self.pan_y}
        self.canvas.config(cursor="fleur")

    def on_pan_motion(self, e):
        if not self._pan_drag:
            return
        self.pan_x = self._pan_drag["px"] + (e.x - self._pan_drag["sx"])
        self.pan_y = self._pan_drag["py"] + (e.y - self._pan_drag["sy"])
        self.redraw()

    def on_pan_release(self, _e=None):
        self._pan_drag = None
        if not self._space_down:
            self._restore_cursor()

    # ---- toolbar toggles

    def on_delete_link_btn(self):
        """Delete the currently selected link(s), or toggle Delete Link tool mode."""
        if self.selected_wires:
            for dst_id, slot in list(self.selected_wires):
                self._delete_wire(dst_id, slot, redraw=False)
            self.say("Link deleted", ok=True)
            self.redraw()
            return
        self.set_tool("select" if self.tool == "delete_link" else "delete_link")

    def rename_selected(self):
        """Rename the currently selected part, or prompt how to select one."""
        if self._typing_in_input():
            return
        if len(self.selected_nodes) == 1:
            node = self.selected_node
            if node:
                self.rename(node)
        elif len(self.selected_nodes) > 1:
            self.say("Select a single part to rename it")
        else:
            self.say("Click a part to select it, then click Rename (or press F2)")

    def set_bits_selected(self):
        """Change bit width of the selected adder, encoder, decoder, or mux/demux."""
        if self._typing_in_input():
            return
        if len(self.selected_nodes) > 1:
            self.say("Select a single part to change its bit width")
            return
        node = self.selected_node
        if node and node.id in self.circuit.nodes:
            if isinstance(node, ParametricGate):
                self.set_bits(node)
            else:
                self.say(f"'{node.name}' does not have a configurable bit width")
        else:
            self.say("Select an adder, encoder, decoder, mux, or demux, then click Set Bits")

    def set_tool(self, tool):
        self.tool = tool
        self.wire_draft = None
        self.drag = None
        self._eraser_pos = None
        if tool != "select":
            self.arm(None)
        if tool not in ("select", "select_box"):
            self._clear_selection()
        self._restore_cursor()
        hints = {
            "select": "",
            "select_box": "Select Box: drag to select items, drag selected to move (Shift adds, Esc clears)",
            "pan": "Pan: drag anywhere to move across the worktable (Esc exits)",
            "delete_link": "Delete Link: click any wire to delete it (Esc exits)",
            "omni_eraser": "Omni-Eraser: click or drag across parts, wires, strokes, or comments to erase (Esc exits)",
            "pen": "Pen: drag to draw, right-click stroke to delete (Esc exits)",
            "text": "Text Box: click canvas to add comment (Esc exits)",
        }
        self.say(hints[tool], ok=True)
        self._apply_theme()

    def cycle_pen_color(self):
        self.pen_color_idx = (self.pen_color_idx + 1) % len(PEN_COLORS)
        self._apply_theme()

    def toggle_snap(self):
        self.snap_enabled = not self.snap_enabled
        self._apply_theme()

    def toggle_dark_mode(self):
        self.dark_mode = not self.dark_mode
        self._apply_theme()

    def _snap(self, wx, wy):
        if self.snap_enabled:
            wx = round(wx / GRID_SIZE) * GRID_SIZE
            wy = round(wy / GRID_SIZE) * GRID_SIZE
        return [wx, wy]

    def _wire_cursor(self, wx, wy):
        """Snap world cursor to nearby input port, or grid when snap is enabled."""
        port = self.port_at(wx, wy)
        if port and port[0] == "in":
            px, py = input_port(port[1], self.layout[port[1].id], port[2])
            return [px, py]
        return self._snap(wx, wy)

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
            if self.tool != "select":
                self.set_tool("select")
            self.arm(picked[0])

    def arm(self, kind):
        self.placing = kind
        if kind is None:
            self.tree.selection_remove(self.tree.selection())
        self._restore_cursor()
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
        dialog = ComponentDialog(self, list(self.library.categories()), self.theme)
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
        """Remove every part, wire route, stroke and comment from the canvas."""
        if not (self.circuit.nodes or self.strokes or self.comments):
            return
        if not messagebox.askokcancel("Clear Board",
                                      "Remove everything from the board?"):
            return
        self.circuit = Circuit(self.library)
        self.layout = {}
        self.wire_paths = {}
        self.strokes = []
        self.comments = []
        self._comment_boxes = {}
        self.wire_draft = None
        self.drag = None
        self._eraser_pos = None
        self._clear_selection()
        self.arm(None)
        self.redraw()

    def show_truth_table(self):
        """Truth table of the board: SWITCHes are the inputs, LAMPs the outputs."""
        try:
            inputs, outputs, rows = self.circuit.truth_table(self.layout)
        except ValueError as exc:
            messagebox.showinfo("Truth Table", str(exc))
            return
        TruthTableWindow(self, inputs, outputs, rows, self.theme)

    # ---- file menu

    def new_file(self):
        if (self.circuit.nodes or self.strokes or self.comments) and not messagebox.askokcancel(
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
                data = json.load(f)
            circuit, layout = Circuit.from_dict(data, self.library)
        except Exception as exc:
            messagebox.showerror("Open File", f"Could not open file:\n{exc}")
            return
        self._save_library()
        self.refresh_palette()
        wire_paths = {}
        for key, pts in data.get("wire_paths", {}).items():
            dst_str, slot_str = key.split(":")
            wire_paths[(int(dst_str), int(slot_str))] = pts
        strokes = data.get("strokes", [])
        comments = data.get("comments", [])
        self._load(circuit, layout, path, wire_paths=wire_paths,
                   strokes=strokes, comments=comments)

    def save_file(self):
        path = self.path or filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Circuit files", "*.json")])
        if not path:
            return
        data = self.circuit.to_dict(self.layout, include_library=True)
        if self.wire_paths:
            data["wire_paths"] = {
                f"{dst_id}:{slot}": pts
                for (dst_id, slot), pts in self.wire_paths.items() if pts
            }
        if self.strokes:
            data["strokes"] = self.strokes
        if self.comments:
            data["comments"] = self.comments
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        self.path = path
        self._update_title()
        self.say("")

    def _load(self, circuit, layout, path, wire_paths=None, strokes=None, comments=None):
        self.circuit, self.layout, self.path = circuit, layout, path
        self.wire_paths = dict(wire_paths or {})
        self.strokes = [dict(s) for s in (strokes or [])]
        self.comments = [dict(c) for c in (comments or [])]
        self._next_comment_id = max((c["id"] for c in self.comments), default=0) + 1
        self._comment_boxes = {}
        self.wire_draft = None
        self.drag = None
        self._eraser_pos = None
        self._clear_selection()
        self.reset_view()
        self.arm(None)
        self._update_title()
        self.redraw()

    # ---- hit testing (world coordinates)

    def node_at(self, wx, wy):
        for node in reversed(list(self.circuit.nodes.values())):
            nx, ny = self.layout[node.id]
            x0, y0, x1, y1 = node_box(node)
            if nx + x0 <= wx <= nx + x1 and ny + y0 <= wy <= ny + y1:
                return node
        return None

    def node_label_at(self, wx, wy):
        for node in reversed(list(self.circuit.nodes.values())):
            nx, ny = self.layout[node.id]
            w, _ = node_size(node)
            ly = ny + label_y(node)
            cx = nx + w / 2
            if cx - 42 <= wx <= cx + 42 and ly - 10 <= wy <= ly + 10:
                return node
        return None

    def port_at(self, wx, wy):
        """('out', node, pin) or ('in', node, slot) near world (wx, wy), else None."""
        hit = PORT_HIT / min(self.zoom, 1.5)
        for node in reversed(list(self.circuit.nodes.values())):
            pos = self.layout[node.id]
            for pin in range(node.n_outputs):
                px, py = output_port(node, pos, pin)
                if abs(px - wx) <= hit and abs(py - wy) <= hit:
                    return ("out", node, pin)
            for slot in range(len(node.inputs)):
                px, py = input_port(node, pos, slot)
                if abs(px - wx) <= hit and abs(py - wy) <= hit:
                    return ("in", node, slot)
        return None

    def _wire_points(self, dst, slot):
        src = dst.inputs[slot]
        if not src:
            return []
        pin = dst.input_pins[slot]
        a = output_port(src, self.layout[src.id], pin)
        b = input_port(dst, self.layout[dst.id], slot)
        return _orth_polyline(a, self.wire_paths.get((dst.id, slot)), b,
                              snap=self.snap_enabled)

    def wire_at(self, wx, wy, tol=8):
        """Return (dst_node, slot) for a wire within `tol` screen px, or None."""
        wtol = tol / self.zoom
        for dst in reversed(list(self.circuit.nodes.values())):
            for slot, src in enumerate(dst.inputs):
                if not src:
                    continue
                pts = self._wire_points(dst, slot)
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    if _point_to_segment_dist(wx, wy, ax, ay, bx, by) <= wtol:
                        return (dst, slot)
        return None

    def comment_at(self, wx, wy):
        for comment in reversed(self.comments):
            box = self._comment_boxes.get(comment["id"])
            if box and box[0] <= wx <= box[2] and box[1] <= wy <= box[3]:
                return comment
        return None

    def stroke_at(self, wx, wy, tol=8):
        """Return index of topmost pen stroke within `tol` screen px, or None."""
        wtol = tol / self.zoom
        for idx in range(len(self.strokes) - 1, -1, -1):
            pts = self.strokes[idx]["points"]
            if len(pts) == 1:
                if math.hypot(wx - pts[0][0], wy - pts[0][1]) <= wtol:
                    return idx
                continue
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                if _point_to_segment_dist(wx, wy, ax, ay, bx, by) <= wtol:
                    return idx
        return None

    # ---- wire, selection & eraser operations

    def _node_rect(self, node):
        nx, ny = self.layout[node.id]
        x0, y0, x1, y1 = node_box(node)
        return (nx + x0, ny + y0, nx + x1, ny + y1)

    def _items_in_box(self, x0, y0, x1, y1):
        rect = (x0, y0, x1, y1)
        nodes = {
            node.id for node in self.circuit.nodes.values()
            if _rects_intersect(self._node_rect(node), rect)
        }
        wires = set()
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src and _polyline_intersects_rect(self._wire_points(dst, slot), rect):
                    wires.add((dst.id, slot))
        comments = {
            c["id"] for c in self.comments
            if (box := self._comment_boxes.get(c["id"])) and _rects_intersect(box, rect)
        }
        strokes = {
            id(s) for s in self.strokes
            if _polyline_intersects_rect(s["points"], rect)
        }
        return nodes, wires, comments, strokes

    def _announce_selection(self):
        parts = []
        if self.selected_nodes:
            n = len(self.selected_nodes)
            parts.append(f"{n} part{'s' if n != 1 else ''}")
        if self.selected_wires:
            n = len(self.selected_wires)
            parts.append(f"{n} link{'s' if n != 1 else ''}")
        if self.selected_comments:
            n = len(self.selected_comments)
            parts.append(f"{n} comment{'s' if n != 1 else ''}")
        if self.selected_strokes:
            n = len(self.selected_strokes)
            parts.append(f"{n} stroke{'s' if n != 1 else ''}")
        if parts:
            self.say(f"Selected {', '.join(parts)} — drag to move or press Delete", ok=True)
        else:
            self.say("")

    def _start_select_box(self, wx, wy, additive):
        if not additive:
            self._clear_selection()
        self.drag = {
            "mode": "select_box",
            "start": (wx, wy),
            "end": (wx, wy),
            "press_pos": (wx, wy),
            "moved": False,
            "additive": additive,
            "base_nodes": set(self.selected_nodes),
            "base_wires": set(self.selected_wires),
            "base_comments": set(self.selected_comments),
            "base_strokes": set(self.selected_strokes),
        }

    def _start_move_group(self, wx, wy, anchor_pos, anchor_node=None):
        init_nodes = {
            nid: list(self.layout[nid])
            for nid in self.selected_nodes if nid in self.layout
        }
        init_comments = {
            c["id"]: (c["x"], c["y"])
            for c in self.comments if c["id"] in self.selected_comments
        }
        init_strokes = {
            id(s): [list(p) for p in s["points"]]
            for s in self.strokes if id(s) in self.selected_strokes
        }
        init_wire_paths = {}
        for (dst_id, slot), pts in self.wire_paths.items():
            if dst_id in self.selected_nodes and pts:
                dst = self.circuit.nodes.get(dst_id)
                if dst and 0 <= slot < len(dst.inputs):
                    src = dst.inputs[slot]
                    if src and src.id in self.selected_nodes:
                        init_wire_paths[(dst_id, slot)] = [list(p) for p in pts]
        self.drag = {
            "mode": "move_group",
            "moved": False,
            "press_pos": (wx, wy),
            "dx": wx - anchor_pos[0],
            "dy": wy - anchor_pos[1],
            "anchor_pos": tuple(anchor_pos),
            "anchor_node": anchor_node,
            "init_nodes": init_nodes,
            "init_comments": init_comments,
            "init_strokes": init_strokes,
            "init_wire_paths": init_wire_paths,
        }

    def _apply_group_move(self, d, wx, wy):
        if d["init_nodes"] or d["init_comments"]:
            tx, ty = self._snap(wx - d["dx"], wy - d["dy"])
        else:
            tx, ty = wx - d["dx"], wy - d["dy"]
        mdx = tx - d["anchor_pos"][0]
        mdy = ty - d["anchor_pos"][1]
        for nid, (ix, iy) in d["init_nodes"].items():
            self.layout[nid] = [ix + mdx, iy + mdy]
        for c in self.comments:
            if c["id"] in d["init_comments"]:
                ix, iy = d["init_comments"][c["id"]]
                c["x"], c["y"] = ix + mdx, iy + mdy
        for s in self.strokes:
            if id(s) in d["init_strokes"]:
                s["points"] = [[px + mdx, py + mdy] for px, py in d["init_strokes"][id(s)]]
        for key, pts in d["init_wire_paths"].items():
            self.wire_paths[key] = [[px + mdx, py + mdy] for px, py in pts]

    def _remove_node_no_redraw(self, node):
        self.circuit.remove(node)
        self.layout.pop(node.id, None)
        for key in [k for k in self.wire_paths if k[0] == node.id]:
            del self.wire_paths[key]
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src is None:
                    self.wire_paths.pop((dst.id, slot), None)
        self.selected_nodes.discard(node.id)
        for key in [k for k in self.selected_wires if k[0] == node.id or (
                (dst := self.circuit.nodes.get(k[0])) is None
                or not (0 <= k[1] < len(dst.inputs))
                or dst.inputs[k[1]] is None)]:
            self.selected_wires.discard(key)

    def _delete_selection(self):
        if not self._has_selection():
            return
        nodes_to_del = [self.circuit.nodes[nid] for nid in list(self.selected_nodes)
                        if nid in self.circuit.nodes]
        wires_to_del = list(self.selected_wires)
        comment_ids = set(self.selected_comments)
        stroke_ids = set(self.selected_strokes)

        for dst_id, slot in wires_to_del:
            dst = self.circuit.nodes.get(dst_id)
            if dst and 0 <= slot < len(dst.inputs) and dst.inputs[slot]:
                self.circuit.disconnect(dst, slot)
            self.wire_paths.pop((dst_id, slot), None)
        for node in nodes_to_del:
            self._remove_node_no_redraw(node)
        if comment_ids:
            self.comments = [c for c in self.comments if c["id"] not in comment_ids]
        if stroke_ids:
            self.strokes = [s for s in self.strokes if id(s) not in stroke_ids]

        self._clear_selection()
        self.say("Selection deleted", ok=True)
        self.redraw()

    def _eraser_target(self, wx, wy):
        stroke_idx = self.stroke_at(wx, wy, tol=ERASER_RADIUS)
        if stroke_idx is not None:
            return ("stroke", stroke_idx)
        comment = self.comment_at(wx, wy)
        if comment:
            return ("comment", comment)
        node = self.node_at(wx, wy)
        if node:
            return ("node", node)
        hit = self.wire_at(wx, wy, tol=ERASER_RADIUS)
        if hit:
            return ("wire", (hit[0].id, hit[1]))
        port = self.port_at(wx, wy)
        if port and port[0] == "in" and port[1].inputs[port[2]]:
            return ("wire", (port[1].id, port[2]))
        return None

    def _erase_at_point(self, wx, wy):
        target = self._eraser_target(wx, wy)
        if not target:
            return 0
        kind, obj = target
        if kind == "stroke":
            s = self.strokes.pop(obj)
            self.selected_strokes.discard(id(s))
        elif kind == "comment":
            if obj in self.comments:
                self.comments.remove(obj)
                self.selected_comments.discard(obj["id"])
        elif kind == "node":
            self._remove_node_no_redraw(obj)
        elif kind == "wire":
            self._delete_wire(obj[0], obj[1], redraw=False)
        return 1

    def _erase_along_segment(self, a, b):
        wtol = ERASER_RADIUS / self.zoom
        erased = 0

        kept_strokes = []
        for s in self.strokes:
            pts = s["points"]
            if len(pts) == 1:
                hit = _point_to_segment_dist(pts[0][0], pts[0][1], a[0], a[1], b[0], b[1]) <= wtol
            else:
                hit = any(_segments_within(a, b, p0, p1, wtol) for p0, p1 in zip(pts, pts[1:]))
            if hit:
                self.selected_strokes.discard(id(s))
                erased += 1
            else:
                kept_strokes.append(s)
        self.strokes = kept_strokes

        kept_comments = []
        for c in self.comments:
            box = self._comment_boxes.get(c["id"])
            if box and _segment_intersects_rect(a[0], a[1], b[0], b[1], *box):
                self.selected_comments.discard(c["id"])
                erased += 1
            else:
                kept_comments.append(c)
        self.comments = kept_comments

        for node in list(self.circuit.nodes.values()):
            if _segment_intersects_rect(a[0], a[1], b[0], b[1], *self._node_rect(node)):
                self._remove_node_no_redraw(node)
                erased += 1

        for dst in list(self.circuit.nodes.values()):
            for slot, src in enumerate(dst.inputs):
                if not src:
                    continue
                pts = self._wire_points(dst, slot)
                if any(_segments_within(a, b, p0, p1, wtol) for p0, p1 in zip(pts, pts[1:])):
                    self.circuit.disconnect(dst, slot)
                    self.wire_paths.pop((dst.id, slot), None)
                    self.selected_wires.discard((dst.id, slot))
                    erased += 1

        return erased

    def _finish_wire(self, src, pin, dst, slot, full_path):
        try:
            self.circuit.connect(src, dst, slot, pin)
        except ValueError as exc:
            self.say(str(exc))
            return
        simplified = _simplify_orth(full_path)
        self.wire_paths[(dst.id, slot)] = simplified[1:-1] if len(simplified) > 2 else []
        self._clear_selection()

    def _delete_wire(self, dst_id, slot, redraw=True):
        dst = self.circuit.nodes.get(dst_id)
        if dst and 0 <= slot < len(dst.inputs):
            self.circuit.disconnect(dst, slot)
        self.wire_paths.pop((dst_id, slot), None)
        self.selected_wires.discard((dst_id, slot))
        if redraw:
            self.say("Link deleted", ok=True)
            self.redraw()

    # ---- mouse

    def on_hover(self, e):
        if self.tool == "omni_eraser" and not self.drag and not self._pan_drag:
            self._eraser_pos = self.s2w(e.x, e.y)
            self.redraw()
            return
        if not self.wire_draft:
            return
        wx, wy = self.s2w(e.x, e.y)
        self.wire_draft["pos"] = self._wire_cursor(wx, wy)
        self.redraw()

    def on_press(self, e):
        if self.tool == "pan" or self._space_down:
            self.on_pan_press(e)
            return

        wx, wy = self.s2w(e.x, e.y)
        shift = bool(e.state & 0x0001)

        if self.tool == "pen":
            _, color = PEN_COLORS[self.pen_color_idx]
            self.drag = {"mode": "pen", "points": [[wx, wy]], "color": color}
            return

        if self.tool == "text":
            self._add_comment(wx, wy)
            return

        if self.tool == "delete_link":
            hit = self.wire_at(wx, wy)
            if hit:
                self._delete_wire(hit[0].id, hit[1])
                return
            port = self.port_at(wx, wy)
            if port and port[0] == "in" and port[1].inputs[port[2]]:
                self._delete_wire(port[1].id, port[2])
            return

        if self.tool == "omni_eraser":
            self._eraser_pos = (wx, wy)
            count = self._erase_at_point(wx, wy)
            self.drag = {
                "mode": "omni_eraser",
                "press_pos": (wx, wy),
                "last": (wx, wy),
                "moved": False,
                "count": count,
                "trail": [(wx, wy)],
            }
            if count:
                self.say("Erased 1 item", ok=True)
            self.redraw()
            return

        if self.tool == "select_box":
            node = self.node_at(wx, wy)
            if node and node.id in self.selected_nodes and not shift:
                self._start_move_group(wx, wy, self.layout[node.id], anchor_node=node)
            elif (comment := self.comment_at(wx, wy)) and comment["id"] in self.selected_comments and not shift:
                self._start_move_group(wx, wy, (comment["x"], comment["y"]))
            elif (sidx := self.stroke_at(wx, wy)) is not None and id(self.strokes[sidx]) in self.selected_strokes and not shift:
                self._start_move_group(wx, wy, self.strokes[sidx]["points"][0])
            else:
                self._start_select_box(wx, wy, additive=shift)
            self.redraw()
            return

        if self.wire_draft:
            port = self.port_at(wx, wy)
            if port and port[0] == "in":
                _, dst, slot = port
                end = list(input_port(dst, self.layout[dst.id], slot))
                full_path = _append_grid_step(self.wire_draft["path"], end)
                self._finish_wire(self.wire_draft["src"], self.wire_draft["pin"],
                                  dst, slot, full_path)
                self.wire_draft = None
                self.say("")
                self.redraw()
                return
            pt = self._wire_cursor(wx, wy)
            self.wire_draft["path"] = _append_grid_step(self.wire_draft["path"], pt)
            self.wire_draft["pos"] = pt
            self.redraw()
            return

        self.say()
        port = self.port_at(wx, wy)
        node = None if port else self.node_at(wx, wy)
        comment = None if (port or node) else self.comment_at(wx, wy)

        if self.placing and not port and not node and not comment:
            self._place(self.placing, wx, wy)
            self.arm(None)
            return

        if port and port[0] == "out":
            self._clear_selection()
            start = list(output_port(port[1], self.layout[port[1].id], port[2]))
            self.drag = {"mode": "wire", "src": port[1], "pin": port[2],
                         "path": [start], "press_pos": (wx, wy),
                         "pos": start, "moved": False}
        elif port:                                   # input dot
            self._clear_selection()
            _, dst, slot = port
            src = dst.inputs[slot]
            if src:                                  # pick the wire back up
                pin = dst.input_pins[slot]
                self.circuit.disconnect(dst, slot)
                self.wire_paths.pop((dst.id, slot), None)
                start = list(output_port(src, self.layout[src.id], pin))
                self.drag = {"mode": "wire", "src": src, "pin": pin,
                             "path": [start], "press_pos": (wx, wy),
                             "pos": start, "moved": False}
        elif node:
            if shift:
                if node.id in self.selected_nodes:
                    self.selected_nodes.discard(node.id)
                else:
                    self.selected_nodes.add(node.id)
                self._announce_selection()
            elif node.id in self.selected_nodes and self._selection_count() > 1:
                self._start_move_group(wx, wy, self.layout[node.id], anchor_node=node)
            else:
                self._clear_selection()
                self.selected_nodes.add(node.id)
                if isinstance(node, MomentarySwitch):
                    node.state = True
                nx, ny = self.layout[node.id]
                self.drag = {"mode": "move", "node": node, "moved": False,
                             "press_pos": (wx, wy), "dx": wx - nx, "dy": wy - ny}
        elif comment:
            if shift:
                if comment["id"] in self.selected_comments:
                    self.selected_comments.discard(comment["id"])
                else:
                    self.selected_comments.add(comment["id"])
                self._announce_selection()
            elif comment["id"] in self.selected_comments and self._selection_count() > 1:
                self._start_move_group(wx, wy, (comment["x"], comment["y"]))
            else:
                self._clear_selection()
                self.selected_comments.add(comment["id"])
                self.drag = {"mode": "move_comment", "comment": comment,
                             "dx": wx - comment["x"], "dy": wy - comment["y"]}
        else:
            hit = self.wire_at(wx, wy)
            if hit:
                key = (hit[0].id, hit[1])
                if shift:
                    if key in self.selected_wires:
                        self.selected_wires.discard(key)
                    else:
                        self.selected_wires.add(key)
                    self._announce_selection()
                else:
                    self._clear_selection()
                    self.selected_wires.add(key)
                    self.say("Link selected — click 'Delete Link' or press Delete", ok=True)
            else:
                self._start_select_box(wx, wy, additive=shift)
        self.redraw()

    def on_motion(self, e):
        if self._pan_drag:
            self.on_pan_motion(e)
            return

        d = self.drag
        if not d:
            return
        wx, wy = self.s2w(e.x, e.y)

        if d["mode"] == "pen":
            pts = d["points"]
            lx, ly = pts[-1]
            if math.hypot(wx - lx, wy - ly) >= 2 / self.zoom:
                pts.append([wx, wy])
                sx0, sy0 = self.w2s(lx, ly)
                sx1, sy1 = self.w2s(wx, wy)
                ink = d["color"] or self.theme["ink"]
                self.canvas.create_line(sx0, sy0, sx1, sy1, width=self._lw(2),
                                        fill=ink, capstyle="round", joinstyle="round")
            return
        if d["mode"] == "omni_eraser":
            self._eraser_pos = (wx, wy)
            d["trail"].append((wx, wy))
            if len(d["trail"]) > 12:
                d["trail"].pop(0)
            px0, py0 = d["press_pos"]
            if not d["moved"] and math.hypot(wx - px0, wy - py0) > 5 / self.zoom:
                d["moved"] = True
            if d["moved"]:
                d["count"] += self._erase_along_segment(d["last"], (wx, wy))
                d["last"] = (wx, wy)
                if d["count"]:
                    self.say(f"Erased {d['count']} item{'s' if d['count'] != 1 else ''}", ok=True)
        elif d["mode"] == "select_box":
            d["end"] = (wx, wy)
            px0, py0 = d["press_pos"]
            if not d["moved"] and math.hypot(wx - px0, wy - py0) > 4 / self.zoom:
                d["moved"] = True
            if d["moved"]:
                x0, x1 = sorted((d["start"][0], wx))
                y0, y1 = sorted((d["start"][1], wy))
                bn, bw, bc, bs = self._items_in_box(x0, y0, x1, y1)
                if d["additive"]:
                    self.selected_nodes = d["base_nodes"] | bn
                    self.selected_wires = d["base_wires"] | bw
                    self.selected_comments = d["base_comments"] | bc
                    self.selected_strokes = d["base_strokes"] | bs
                else:
                    self.selected_nodes = bn
                    self.selected_wires = bw
                    self.selected_comments = bc
                    self.selected_strokes = bs
        elif d["mode"] == "move_group":
            px0, py0 = d["press_pos"]
            if not d["moved"] and math.hypot(wx - px0, wy - py0) <= 5 / self.zoom:
                return
            d["moved"] = True
            self._apply_group_move(d, wx, wy)
        elif d["mode"] == "move":
            px0, py0 = d["press_pos"]
            if not d["moved"] and math.hypot(wx - px0, wy - py0) <= 5 / self.zoom:
                return
            d["moved"] = True
            if isinstance(d["node"], MomentarySwitch):
                d["node"].state = False
            self.layout[d["node"].id] = self._snap(wx - d["dx"], wy - d["dy"])
        elif d["mode"] == "move_comment":
            nx, ny = self._snap(wx - d["dx"], wy - d["dy"])
            d["comment"]["x"], d["comment"]["y"] = nx, ny
        elif d["mode"] == "wire":
            if math.hypot(wx - d["press_pos"][0], wy - d["press_pos"][1]) > 6 / self.zoom:
                d["moved"] = True
            pt = self._wire_cursor(wx, wy)
            d["path"] = _append_grid_step(d["path"], pt)
            d["pos"] = pt
        self.redraw()

    def on_release(self, e):
        if self._pan_drag:
            self.on_pan_release(e)
            return

        d, self.drag = self.drag, None
        if not d:
            return
        wx, wy = self.s2w(e.x, e.y)

        if d["mode"] == "pen":
            pts = d["points"]
            if len(pts) == 1:
                pts.append([pts[0][0] + 0.5, pts[0][1] + 0.5])
            self.strokes.append({"points": pts, "color": d["color"]})
            self.redraw()
            return
        if d["mode"] == "omni_eraser":
            self._eraser_pos = (wx, wy)
            if d["moved"]:
                d["count"] += self._erase_along_segment(d["last"], (wx, wy))
            if d["count"]:
                self.say(f"Erased {d['count']} item{'s' if d['count'] != 1 else ''}", ok=True)
        elif d["mode"] == "select_box":
            if d["moved"]:
                self._announce_selection()
            elif self.tool == "select_box":
                self._toggle_or_select_at(wx, wy, d["additive"])
        elif d["mode"] == "move_group":
            if not d["moved"] and d["anchor_node"] is not None and self.tool == "select":
                self._clear_selection()
                self.selected_nodes.add(d["anchor_node"].id)
        elif d["mode"] == "wire":
            if d["moved"]:
                port = self.port_at(wx, wy)
                if port and port[0] == "in":
                    _, dst, slot = port
                    end = list(input_port(dst, self.layout[dst.id], slot))
                    full_path = _append_grid_step(d["path"], end)
                    self._finish_wire(d["src"], d["pin"], dst, slot, full_path)
            else:
                self.wire_draft = d
                self.say("Drawing link: click grid corners to route, click input dot to finish (Esc cancels)", ok=True)
        elif d["mode"] == "move":
            node = d["node"]
            if isinstance(node, MomentarySwitch):
                node.state = False
            elif not d["moved"] and isinstance(node, Switch):
                node.toggle()
        self.redraw()

    def _toggle_or_select_at(self, wx, wy, additive):
        node = self.node_at(wx, wy)
        comment = None if node else self.comment_at(wx, wy)
        wire = None if (node or comment) else self.wire_at(wx, wy)
        sidx = None if (node or comment or wire) else self.stroke_at(wx, wy)

        if not additive:
            self._clear_selection()

        if node:
            if additive and node.id in self.selected_nodes:
                self.selected_nodes.discard(node.id)
            else:
                self.selected_nodes.add(node.id)
        elif comment:
            if additive and comment["id"] in self.selected_comments:
                self.selected_comments.discard(comment["id"])
            else:
                self.selected_comments.add(comment["id"])
        elif wire:
            key = (wire[0].id, wire[1])
            if additive and key in self.selected_wires:
                self.selected_wires.discard(key)
            else:
                self.selected_wires.add(key)
        elif sidx is not None:
            sid = id(self.strokes[sidx])
            if additive and sid in self.selected_strokes:
                self.selected_strokes.discard(sid)
            else:
                self.selected_strokes.add(sid)

        self._announce_selection()

    def on_double_click(self, e):
        if self.tool not in ("select", "select_box") or self.wire_draft:
            return
        wx, wy = self.s2w(e.x, e.y)
        comment = self.comment_at(wx, wy)
        if comment:
            self._edit_comment(comment)
            return
        lbl_node = self.node_label_at(wx, wy)
        if lbl_node:
            self.rename(lbl_node)
            return
        node = self.node_at(wx, wy)
        if node and not isinstance(node, Switch):
            self.rename(node)

    def on_right_click(self, e):
        if self.wire_draft:
            self.wire_draft = None
            self.say("")
            self.redraw()
            return

        if self.placing:
            self.arm(None)
            return

        wx, wy = self.s2w(e.x, e.y)

        if self.tool in ("select", "select_box") and self._selection_count() > 1:
            node = self.node_at(wx, wy)
            comment = None if node else self.comment_at(wx, wy)
            wire = None if (node or comment) else self.wire_at(wx, wy)
            sidx = None if (node or comment or wire) else self.stroke_at(wx, wy)
            on_sel = (
                (node and node.id in self.selected_nodes)
                or (comment and comment["id"] in self.selected_comments)
                or (wire and (wire[0].id, wire[1]) in self.selected_wires)
                or (sidx is not None and id(self.strokes[sidx]) in self.selected_strokes)
            )
            if on_sel:
                menu = tk.Menu(self, tearoff=0)
                menu.add_command(
                    label=f"Delete Selected ({self._selection_count()})",
                    command=self._delete_selection,
                )
                menu.add_command(
                    label="Clear Selection",
                    command=lambda: (self._clear_selection(), self.say(""), self.redraw()),
                )
                self._popup(menu, e)
                return

        comment = self.comment_at(wx, wy)
        if comment:
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label="Edit Comment...",
                             command=lambda: self._edit_comment(comment))
            menu.add_command(label="Delete Comment",
                             command=lambda: self._delete_comment(comment))
            self._popup(menu, e)
            return

        stroke_idx = self.stroke_at(wx, wy)
        if stroke_idx is not None:
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label="Delete Stroke",
                             command=lambda: self._delete_stroke(stroke_idx))
            menu.add_command(label="Clear All Strokes",
                             command=self._clear_strokes)
            self._popup(menu, e)
            return

        if self.tool != "select":
            self.set_tool("select")
            return

        port = self.port_at(wx, wy)
        if port and port[0] == "in":
            self._delete_wire(port[1].id, port[2])
            return

        node = self.node_at(wx, wy)
        if node:
            self.selected_node = node
            self.redraw()
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label=f"Rename '{node.name}'...",
                             command=lambda: self.rename(node))
            if isinstance(node, ParametricGate):
                menu.add_command(label=f"Set Bits ({node.bits})...",
                                 command=lambda: self.set_bits(node))
            menu.add_command(label="Delete", command=lambda: self.delete(node))
            self._popup(menu, e)
            return

        hit = self.wire_at(wx, wy)
        if hit:
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label="Delete Link",
                             command=lambda: self._delete_wire(hit[0].id, hit[1]))
            self._popup(menu, e)

    def _popup(self, menu, e):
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
        dlg = BitsDialog(self, node, self.theme)
        if dlg.result is None or dlg.result == node.bits:
            return
        old_inputs = list(zip(node.inputs, node.input_pins))
        old_paths = {
            s: self.wire_paths.pop((node.id, s), None)
            for s in range(len(node.inputs))
        }
        try:
            self.circuit.set_bits(node, dlg.result)
        except ValueError as exc:
            for s, pts in old_paths.items():
                if pts is not None:
                    self.wire_paths[(node.id, s)] = pts
            self.say(str(exc))
            return
        for slot, (src, pin) in enumerate(zip(node.inputs, node.input_pins)):
            if src is not None and slot < len(old_inputs) and old_inputs[slot] == (src, pin):
                if old_paths.get(slot):
                    self.wire_paths[(node.id, slot)] = old_paths[slot]
        for other in self.circuit.nodes.values():
            for slot, src in enumerate(other.inputs):
                if src is None:
                    self.wire_paths.pop((other.id, slot), None)
        for key in [k for k in list(self.selected_wires)]:
            dst_id, slot = key
            dst = self.circuit.nodes.get(dst_id)
            if not dst or not (0 <= slot < len(dst.inputs)) or dst.inputs[slot] is None:
                self.selected_wires.discard(key)
        self.say(f"{node.name} set to {node.bits}-bit", ok=True)
        self.redraw()

    def delete(self, node):
        self._remove_node_no_redraw(node)
        self.redraw()

    def _place(self, kind, wx, wy):
        try:
            node = self.circuit.add(kind)
        except ValueError as exc:
            self.say(str(exc))
            return
        w, h = node_size(node)
        self.layout[node.id] = self._snap(wx - w / 2, wy - h / 2)
        self._clear_selection()
        self.selected_nodes.add(node.id)
        if isinstance(node, ParametricGate):
            self.say("Right-click or click 'Set Bits' to change number of bits", ok=True)
        self.redraw()

    # ---- comments & strokes

    def _add_comment(self, wx, wy):
        dlg = CommentDialog(self, self.theme, title="Add Comment")
        if not dlg.result:
            return
        cx, cy = self._snap(wx, wy)
        self.comments.append({
            "id": self._next_comment_id,
            "x": cx,
            "y": cy,
            "text": dlg.result,
        })
        self._next_comment_id += 1
        self.redraw()

    def _edit_comment(self, comment):
        dlg = CommentDialog(self, self.theme, title="Edit Comment",
                            initial=comment["text"])
        if dlg.result is None:
            return
        if dlg.result:
            comment["text"] = dlg.result
        else:
            self.comments.remove(comment)
            self.selected_comments.discard(comment["id"])
        self.redraw()

    def _delete_comment(self, comment):
        if comment in self.comments:
            self.comments.remove(comment)
            self.selected_comments.discard(comment["id"])
        self.redraw()

    def _delete_stroke(self, idx):
        if 0 <= idx < len(self.strokes):
            s = self.strokes.pop(idx)
            self.selected_strokes.discard(id(s))
        self.redraw()

    def _clear_strokes(self):
        self.strokes.clear()
        self.selected_strokes.clear()
        self.redraw()

    # ---- drawing

    def redraw(self):
        c = self.canvas
        t = self.theme
        c.delete("all")
        prev_comment_boxes = self._comment_boxes
        self._comment_boxes = {}

        if self.snap_enabled:
            self._draw_grid()

        try:
            values = self.circuit.evaluate_all()
        except RuntimeError as exc:
            self.say(str(exc))
            values = {
                n.id: [False] * max(1, n.n_outputs,
                                    len(n.inputs) if isinstance(n, SevenSegment) else 0)
                for n in self.circuit.nodes.values()
            }

        erase_target = None
        if self.tool == "omni_eraser" and not self.drag and self._eraser_pos is not None:
            self._comment_boxes = prev_comment_boxes
            erase_target = self._eraser_target(*self._eraser_pos)
            self._comment_boxes = {}

        multi_sel = (
            self._selection_count() > 1
            or bool(self.selected_nodes or self.selected_comments or self.selected_strokes)
        )

        for dst in self.circuit.nodes.values():      # wires under nodes
            for slot, src in enumerate(dst.inputs):
                if src:
                    pin = dst.input_pins[slot]
                    pts = self._wire_points(dst, slot)
                    key = (dst.id, slot)
                    selected = key in self.selected_wires
                    hovered_erase = erase_target == ("wire", key)
                    self._wire_poly(pts, values[src.id][pin], selected=selected,
                                    multi=multi_sel, hovered_erase=hovered_erase)

        active_wire = (self.drag if (self.drag and self.drag["mode"] == "wire")
                       else self.wire_draft)
        if active_wire:
            preview = _append_grid_step(active_wire["path"], active_wire["pos"])
            self._wire_preview(preview)

        for node in self.circuit.nodes.values():
            hovered_erase = erase_target is not None and erase_target[0] == "node" and erase_target[1] is node
            self._draw_node(node, self.layout[node.id], values, hovered_erase=hovered_erase)

        for comment in self.comments:
            hovered_erase = erase_target is not None and erase_target[0] == "comment" and erase_target[1] is comment
            self._draw_comment(comment, hovered_erase=hovered_erase)

        for idx, stroke in enumerate(self.strokes):
            pts = stroke["points"]
            if len(pts) >= 2:
                flat = [v for wx, wy in pts for v in self.w2s(wx, wy)]
                if erase_target == ("stroke", idx):
                    c.create_line(*flat, width=self._lw(6), fill=t["wire_sel"],
                                  capstyle="round", joinstyle="round")
                c.create_line(*flat, width=self._lw(2),
                              fill=stroke["color"] or t["ink"],
                              capstyle="round", joinstyle="round")
            if id(stroke) in self.selected_strokes and pts:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                p = 4
                sx0, sy0 = self.w2s(min(xs) - p, min(ys) - p)
                sx1, sy1 = self.w2s(max(xs) + p, max(ys) + p)
                c.create_rectangle(sx0, sy0, sx1, sy1, outline=t["select_box"],
                                   width=max(1, round(1.5 * self.zoom)), dash=(4, 3))

        if self.drag and self.drag["mode"] == "select_box" and self.drag["moved"]:
            x0, x1 = sorted((self.drag["start"][0], self.drag["end"][0]))
            y0, y1 = sorted((self.drag["start"][1], self.drag["end"][1]))
            sx0, sy0 = self.w2s(x0, y0)
            sx1, sy1 = self.w2s(x1, y1)
            c.create_rectangle(
                sx0, sy0, sx1, sy1,
                outline=t["select_box"],
                width=max(1, round(1.5 * self.zoom)),
                dash=(5, 3),
            )

        if self.tool == "omni_eraser" and self._eraser_pos is not None:
            if self.drag and self.drag["mode"] == "omni_eraser" and len(self.drag["trail"]) >= 2:
                trail_flat = [v for wx, wy in self.drag["trail"] for v in self.w2s(wx, wy)]
                c.create_line(*trail_flat, width=2, fill=t["wire_sel"],
                              dash=(3, 3), capstyle="round", joinstyle="round")
            ex, ey = self.w2s(*self._eraser_pos)
            r = ERASER_RADIUS
            c.create_oval(ex - r, ey - r, ex + r, ey + r,
                          outline=t["wire_sel"], width=2)

    def _draw_grid(self):
        c = self.canvas
        grid_color = self.theme["grid"]
        cw = max(c.winfo_width(), 1200)
        ch = max(c.winfo_height(), 800)
        wx0, wy0 = self.s2w(0, 0)
        wx1, wy1 = self.s2w(cw, ch)
        step = GRID_SIZE
        while step * self.zoom < 10:
            step *= 2
        gx = math.floor(wx0 / step) * step
        while gx <= wx1:
            sx, _ = self.w2s(gx, 0)
            c.create_line(sx, 0, sx, ch, fill=grid_color)
            gx += step
        gy = math.floor(wy0 / step) * step
        while gy <= wy1:
            _, sy = self.w2s(0, gy)
            c.create_line(0, sy, cw, sy, fill=grid_color)
            gy += step

    def _draw_comment(self, comment, hovered_erase=False):
        c = self.canvas
        t = self.theme
        wx, wy = comment["x"], comment["y"]
        sx, sy = self.w2s(wx + 7, wy + 5)
        tid = c.create_text(sx, sy, text=comment["text"], anchor="nw",
                            width=round(220 * self.zoom),
                            font=self._font(9), fill=t["comment_text"])
        bx0, by0, bx1, by1 = c.bbox(tid)
        pad_x, pad_y = 7 * self.zoom, 5 * self.zoom
        sbox = (bx0 - pad_x, by0 - pad_y, bx1 + pad_x, by1 + pad_y)
        rid = c.create_rectangle(*sbox, fill=t["comment_bg"],
                                 outline=t["comment_border"], width=1)
        c.tag_lower(rid, tid)
        if hovered_erase or comment["id"] in self.selected_comments:
            p = 3 * self.zoom
            c.create_rectangle(
                sbox[0] - p, sbox[1] - p, sbox[2] + p, sbox[3] + p,
                outline=t["wire_sel"] if hovered_erase else t["select_box"],
                width=max(1, round(1.5 * self.zoom)),
                dash=() if hovered_erase else (4, 3),
            )
        w0, w1 = self.s2w(sbox[0], sbox[1]), self.s2w(sbox[2], sbox[3])
        self._comment_boxes[comment["id"]] = (w0[0], w0[1], w1[0], w1[1])

    def _wire_poly(self, pts, on, selected=False, multi=False, hovered_erase=False):
        if len(pts) < 2:
            return
        t = self.theme
        flat = [v for wx, wy in pts for v in self.w2s(wx, wy)]
        if hovered_erase or selected:
            hl_color = t["wire_sel"] if (hovered_erase or not multi) else t["select_box"]
            self.canvas.create_line(*flat, width=self._lw(5), fill=hl_color,
                                    joinstyle="miter")
        self.canvas.create_line(*flat, width=self._lw(2),
                                fill=t["wire_on"] if on else t["wire_off"],
                                joinstyle="miter")

    def _wire_preview(self, pts):
        if len(pts) < 2:
            return
        t = self.theme
        flat = [v for wx, wy in pts for v in self.w2s(wx, wy)]
        self.canvas.create_line(*flat, width=self._lw(2), fill=t["wire_draft"],
                                dash=(5, 3), joinstyle="miter")
        r = 3 * self.zoom
        for wx, wy in pts[1:-1]:
            sx, sy = self.w2s(wx, wy)
            self.canvas.create_oval(sx - r, sy - r, sx + r, sy + r,
                                    fill=t["wire_draft"], outline="")

    def _dot(self, p, on=False):
        t = self.theme
        sx, sy = self.w2s(p[0], p[1])
        r = 4 * self.zoom
        self.canvas.create_oval(sx - r, sy - r, sx + r, sy + r,
                                fill=t["wire_on"] if on else t["dot_off"],
                                outline=t["ink"], width=max(1, round(self.zoom)))

    def _draw_gate(self, kind, wx, wy):
        c = self.canvas
        t = self.theme
        lines, body, back, inverted = gate_shapes(kind)
        lw = self._lw(2)

        def sc(pts):
            return [v for px, py in pts for v in self.w2s(wx + _gx(px), wy + _gy(py))]

        for a, b in lines:
            c.create_line(sc([a, b]), width=lw, fill=t["ink"])
        c.create_polygon(sc(body), fill=t["gate_fill"], outline=t["ink"], width=lw)
        if back:
            c.create_line(sc(back), width=lw, fill=t["ink"])
        if inverted:
            bx, by, r = BUBBLE
            rx = r * GATE_SCALE_X * self.zoom
            ry = r * GATE_SCALE_Y * self.zoom
            cx, cy = self.w2s(wx + _gx(bx), wy + _gy(by))
            c.create_oval(cx - rx, cy - ry, cx + rx, cy + ry,
                          fill=t["gate_fill"], outline=t["ink"], width=lw)

    def _draw_ic(self, node, wx, wy):
        c = self.canvas
        t = self.theme
        w, h = node_size(node)
        rows = max(len(node.inputs), node.n_outputs, 1)
        sx0, sy0 = self.w2s(wx, wy)
        sx1, sy1 = self.w2s(wx + w, wy + h)
        _, div_y = self.w2s(wx, wy + TITLE_ROW)
        lw = self._lw(2)

        c.create_rectangle(sx0, sy0, sx1, sy1, fill=t["custom_fill"],
                           outline=t["ink"], width=lw)
        c.create_line(sx0, div_y, sx1, div_y, fill=t["ink"], width=max(1, round(self.zoom)))
        tx, ty = self.w2s(wx + w / 2, wy + TITLE_ROW / 2)
        c.create_text(tx, ty, text=ic_title(node),
                      font=self._font(9, "bold"), fill=t["text"])
        for slot, label in enumerate(node.input_names):
            px, py = self.w2s(wx + 8, wy + ic_pin_y(len(node.inputs), rows, slot))
            c.create_text(px, py, text=label, anchor="w",
                          font=self._font(8), fill=t["text"])
        for pin, label in enumerate(node.output_names):
            px, py = self.w2s(wx + w - 8, wy + ic_pin_y(node.n_outputs, rows, pin))
            c.create_text(px, py, text=label, anchor="e",
                          font=self._font(8), fill=t["text"])

    def _draw_sevenseg(self, node, wx, wy, seg_values):
        c = self.canvas
        t = self.theme
        w, h = SEVENSEG_SIZE
        sx0, sy0 = self.w2s(wx, wy)
        sx1, sy1 = self.w2s(wx + w, wy + h)
        c.create_rectangle(sx0, sy0, sx1, sy1, fill=t["seg_box"],
                           outline=t["ink"], width=self._lw(2))

        for slot, label in enumerate(node.input_names):
            lx, ly = self.w2s(wx + 10, wy + SEVENSEG_PIN_PITCH * (slot + 1))
            c.create_text(lx, ly, text=label, anchor="w",
                          font=self._font(9, "bold"), fill=t["text"])

        dx, dy = wx + 30, wy + 12
        dw, dh = 80, 136
        bx0, by0 = self.w2s(dx, dy)
        bx1, by1 = self.w2s(dx + dw, dy + dh)
        c.create_rectangle(bx0, by0, bx1, by1, fill=t["seg_screen"],
                           outline=t["border"], width=1)

        for idx, (label, pts, center) in enumerate(SEVENSEG_POLYS):
            lit = seg_values[idx] if idx < len(seg_values) else False
            poly = [v for px, py in pts for v in self.w2s(dx + px, dy + py)]
            c.create_polygon(poly,
                             fill=t["seg_on"] if lit else t["seg_off"],
                             outline="")
            cx, cy = self.w2s(dx + center[0], dy + center[1])
            c.create_text(cx, cy, text=label,
                          font=self._font(6, "bold"),
                          fill=t["seg_label_on"] if lit else t["seg_label_off"])

    def _draw_node(self, node, pos, values, hovered_erase=False):
        c, (wx, wy) = self.canvas, pos
        t = self.theme
        w, h = node_size(node)
        kind = style(node)
        lw = self._lw(2)

        if kind == "switch":
            sx0, sy0 = self.w2s(wx, wy)
            sx1, sy1 = self.w2s(wx + w, wy + h)
            cx, cy = self.w2s(wx + w / 2, wy + h / 2)
            c.create_rectangle(sx0, sy0, sx1, sy1, width=lw, outline=t["ink"],
                               fill=t["switch_on"] if node.state else t["switch_off"])
            c.create_text(cx, cy, text="1" if node.state else "0",
                          font=self._font(16, "bold"),
                          fill=t["switch_text_on"] if node.state else t["switch_text_off"])
        elif kind == "momentary":
            sx0, sy0 = self.w2s(wx, wy)
            sx1, sy1 = self.w2s(wx + w, wy + h)
            c.create_rectangle(sx0, sy0, sx1, sy1, width=lw, outline=t["ink"],
                               fill=t["switch_off"])
            cx, cy = self.w2s(wx + w / 2, wy + h / 2)
            r = 13 * self.zoom
            c.create_oval(cx - r, cy - r, cx + r, cy + r, width=lw, outline=t["ink"],
                          fill=t["switch_on"] if node.state else t["lamp_off"])
            c.create_text(cx, cy, text="1" if node.state else "0",
                          font=self._font(11, "bold"),
                          fill=t["switch_text_on"] if node.state else t["switch_text_off"])
        elif kind == "lamp":
            sx0, sy0 = self.w2s(wx, wy)
            sx1, sy1 = self.w2s(wx + w, wy + h)
            c.create_oval(sx0, sy0, sx1, sy1, width=lw, outline=t["ink"],
                          fill=t["lamp_on"] if values[node.id][0] else t["lamp_off"])
        elif kind == "sevenseg":
            self._draw_sevenseg(node, wx, wy, values[node.id])
        elif kind == "ic":
            self._draw_ic(node, wx, wy)
        else:
            self._draw_gate(node.kind, wx, wy)

        if hovered_erase or node.id in self.selected_nodes:
            bx0, by0, bx1, by1 = node_box(node)
            p = 4
            sx0, sy0 = self.w2s(wx + bx0 - p, wy + by0 - p)
            sx1, sy1 = self.w2s(wx + bx1 + p, wy + by1 + p)
            c.create_rectangle(
                sx0, sy0, sx1, sy1,
                outline=t["wire_sel"] if hovered_erase else t["select_box"],
                width=max(1, round((2 if hovered_erase else 1.5) * self.zoom)),
                dash=() if hovered_erase else (4, 3),
            )

        lx, ly = self.w2s(wx + w / 2, wy + label_y(node))
        c.create_text(lx, ly, text=node.name,
                      font=self._font(8), fill=t["muted"])

        for pin in range(node.n_outputs):
            self._dot(output_port(node, pos, pin), values[node.id][pin])
        for slot, src in enumerate(node.inputs):
            on = bool(src) and values[src.id][node.input_pins[slot]]
            self._dot(input_port(node, pos, slot), on)


if __name__ == "__main__":
    App().mainloop()
