"""GUI layer of the gate simulator v3 (tkinter)."""
import base64
import contextlib
import heapq
import json
import math
import os
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from icons import TOOL_ICON_PNG, TOOLBAR_ICON_PNG
from logic import (BufferGate, ButtonSwitch, Circuit, ClockGate, CustomGate, Lamp,
                   Library, MAX_FREQ_HZ, MIN_FREQ_HZ, ParametricGate, RegisterGate,
                   SequentialGate, SevenSegment, SignalGenGate, Switch, _FlipFlop,
                   _clean_pattern)




def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


LIBRARY_PATH = os.path.join(_app_dir(), "components.json")
GRID_SIZE = 20
MIN_ZOOM, MAX_ZOOM = 0.25, 3.0

# Built-in gate shapes live on a 512x512 grid mapped onto a 100x80 grid-aligned
# bounding box so every pin sits on a GRID_SIZE intersection when snapped.
SVG_IN_X, SVG_OUT_X, SVG_MID_Y = 16, 496, 256
SVG_PIN_Y = {1: [256], 2: [160, 352]}
SVG_TOP, SVG_BOTTOM = 105, 407
BUBBLE = (416, 256, 23)

GATE_W, GATE_H = 100, 80
GATE_SCALE_X = GATE_W / (SVG_OUT_X - SVG_IN_X)
GATE_SCALE_Y = GRID_SIZE / 96

SWITCH_SIZE = BUTTON_SIZE = (60, 40)
CLOCK_SIZE = (80, 40)
SIGGEN_SIZE = (120, 40)
LAMP_SIZE = (40, 40)
SEVENSEG_SIZE = (120, 160)
SEVENSEG_PIN_PITCH = GRID_SIZE
PIN_SPACING = GRID_SIZE
TITLE_ROW = GRID_SIZE
PORT_HIT = 9
ERASER_RADIUS = 10

PEN_COLORS = [
    ("Auto", None), ("Red", "#e53935"), ("Blue", "#1e88e5"),
    ("Green", "#43a047"), ("Amber", "#fb8c00"), ("Purple", "#8e24aa"),
]

_THEME_BASE = {
    "bg": "#ffffff", "panel_bg": "#f7f8fa", "tree_bg": "#ffffff",
    "tree_sel": "#d8e6ff", "border": "#222222", "text": "#111111",
    "muted": "#666666", "btn_bg": "#f7f8fa", "btn_active": "#e4e7ec",
    "btn_on": "#cfe2ff", "btn_danger_on": "#f8d7da", "grid": "#e6eaf0",
    "ink": "#222222", "select_box": "#1e88e5", "gate_fill": "#ffffff",
    "custom_fill": "#f4f8ff", "seq_fill": "#f3f9f5", "seq_accent": "#1a7f37",
    "switch_on": "#b9efc6", "switch_off": "#eeeeee",
    "switch_text_on": "#0f5132", "switch_text_off": "#222222",
    "lamp_on": "#ffe14d", "lamp_off": "#eeeeee", "wire_on": "#1a9d3a",
    "wire_off": "#777777", "wire_sel": "#d93025", "wire_draft": "#1e88e5",
    "wire_dim": "#d0d5dd", "trace_net": "#d97706", "trace_up": "#0284c7", "trace_down": "#ea580c",
    "dot_off": "#ffffff", "seg_box": "#f0f2f5", "seg_screen": "#1d2026",
    "seg_on": "#ff3b30", "seg_off": "#343942", "seg_label_on": "#ffffff",
    "seg_label_off": "#7f8794", "comment_bg": "#fffbe6",
    "comment_border": "#d4b106", "comment_text": "#222222",
    "status_ok": "#1a7f37", "status_err": "#b00020", "table_odd": "#f3f3f3",
    "entry_bg": "#ffffff",
}
THEMES = {
    "light": _THEME_BASE,
    "dark": {
        **_THEME_BASE,
        "bg": "#181a1f", "panel_bg": "#21252b", "tree_bg": "#21252b",
        "tree_sel": "#364fc7", "border": "#3d4451", "text": "#e6edf3",
        "muted": "#9aa4b2", "btn_bg": "#21252b", "btn_active": "#2f3540",
        "btn_on": "#2b4c7e", "btn_danger_on": "#6b2630", "grid": "#252a33",
        "ink": "#d0d7de", "select_box": "#58a6ff", "gate_fill": "#282c34",
        "custom_fill": "#232a36", "seq_fill": "#1f2e26", "seq_accent": "#3fb950",
        "switch_on": "#1f6f3b", "switch_off": "#2c313a",
        "switch_text_on": "#ffffff", "switch_text_off": "#e6edf3",
        "lamp_on": "#f5c518", "lamp_off": "#2c313a", "wire_on": "#3fb950",
        "wire_off": "#7d8590", "wire_sel": "#ff6b6b", "wire_draft": "#58a6ff",
        "wire_dim": "#353b45", "trace_net": "#fbbf24", "trace_up": "#38bdf8", "trace_down": "#fb923c",
        "dot_off": "#21252b", "seg_box": "#232730", "seg_screen": "#111317",
        "seg_on": "#ff453a", "seg_off": "#2c313b", "seg_label_on": "#ffffff",
        "seg_label_off": "#6f7785", "comment_bg": "#2b2a1f",
        "comment_border": "#9e8518", "comment_text": "#f0ead6",
        "status_ok": "#3fb950", "status_err": "#f85149", "table_odd": "#282c34",
        "entry_bg": "#282c34",
    },
}


# ---------------------------------------------------------------- geometry

def _gx(px): return (px - SVG_IN_X) * GATE_SCALE_X
def _gy(py): return (py - SVG_MID_Y) * GATE_SCALE_Y + 40


def style(node):
    if isinstance(node, ButtonSwitch): return "button"
    if isinstance(node, Switch):       return "switch"
    if isinstance(node, ClockGate):    return "clock"
    if isinstance(node, SignalGenGate): return "siggen"
    if isinstance(node, Lamp):         return "lamp"
    if isinstance(node, SevenSegment): return "sevenseg"
    if isinstance(node, (CustomGate, ParametricGate, _FlipFlop)): return "ic"
    return "gate"


def ic_title(node):
    if isinstance(node, BufferGate):
        return f"BUF ({node.bits}-bit)" if node.bits > 1 else "BUFFER"
    if isinstance(node, RegisterGate):
        return f"REG ({node.bits}-bit)" if node.bits > 1 else "REGISTER"
    if isinstance(node, ParametricGate):
        return f"{node.kind} ({node.bits}-bit)"
    return node.kind


def ic_size(node):
    rows = max(len(node.inputs), node.n_outputs, 1)
    li = max((len(n) for n in node.input_names), default=0)
    lo = max((len(n) for n in node.output_names), default=0)
    w_raw = max(100, 6 * (li + lo) + 48, 8 * len(ic_title(node)) + 24)
    w = ((w_raw + GRID_SIZE - 1) // GRID_SIZE) * GRID_SIZE
    return w, (rows + 2) * GRID_SIZE


def base_node_size(node):
    k = style(node)
    if k == "switch":   return SWITCH_SIZE
    if k == "button":   return BUTTON_SIZE
    if k == "clock":    return CLOCK_SIZE
    if k == "siggen":   return SIGGEN_SIZE
    if k == "lamp":     return LAMP_SIZE
    if k == "sevenseg": return SEVENSEG_SIZE
    if k == "ic":       return ic_size(node)
    return GATE_W, GATE_H


def node_size(node):
    w, h = base_node_size(node)
    return (h, w) if getattr(node, "orientation", 0) % 180 else (w, h)


def rotate_local(node, px, py):
    w, h = base_node_size(node)
    angle = getattr(node, "orientation", 0) % 360
    if angle == 90: return h - py, px
    if angle == 180: return w - px, h - py
    if angle == 270: return py, w - px
    return px, py


def unrotated_origin(node, pos):
    x, y = pos
    w, h = base_node_size(node)
    rw, rh = node_size(node)
    return x + (rw - w) / 2, y + (rh - h) / 2


def node_box(node):
    w, h = node_size(node)
    if style(node) == "gate" and getattr(node, "orientation", 0) % 180 == 0:
        return 0, _gy(SVG_TOP), w, _gy(SVG_BOTTOM)
    return 0, 0, w, h


def label_y(node):
    return node_size(node)[1] + 10


def ic_pin_y(count, rows, index):
    start = TITLE_ROW + ((rows - count) // 2 + 1) * GRID_SIZE
    return start + index * GRID_SIZE


def input_port(node, pos, slot):
    k = style(node); w, h = base_node_size(node)
    if k == "gate": px, py = _gx(SVG_IN_X), _gy(SVG_PIN_Y[len(node.inputs)][slot])
    elif k == "sevenseg": px, py = 0, SEVENSEG_PIN_PITCH * (slot + 1)
    elif k == "ic":
        rows = max(len(node.inputs), node.n_outputs, 1)
        px, py = 0, ic_pin_y(len(node.inputs), rows, slot)
    else: px, py = 0, h / 2
    rx, ry = rotate_local(node, px, py)
    return pos[0] + rx, pos[1] + ry


def output_port(node, pos, pin=0):
    k = style(node); w, h = base_node_size(node)
    if k == "gate": px, py = _gx(SVG_OUT_X), _gy(SVG_MID_Y)
    elif k == "ic":
        rows = max(len(node.inputs), node.n_outputs, 1)
        px, py = w, ic_pin_y(node.n_outputs, rows, pin)
    else: px, py = w, h / 2
    rx, ry = rotate_local(node, px, py)
    return pos[0] + rx, pos[1] + ry


def cubic(p0, c1, c2, p1, steps=16):
    pts = []
    for i in range(steps + 1):
        t = i / steps; u = 1 - t
        pts.append((
            u**3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * p1[0],
            u**3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * p1[1],
        ))
    return pts


def or_back(dx=0):
    return cubic((117 + dx, 407), (200 + dx, 300), (200 + dx, 212), (117 + dx, 105))


def gate_shapes(kind):
    inverted = kind in ("NAND", "NOR", "XNOR", "NOT")
    pins = SVG_PIN_Y[1 if kind == "NOT" else 2]
    if kind in ("AND", "NAND"):
        body = [(105, 105), (105, 407), (256, 407)]
        body += cubic((256, 407), (404, 407), (404, 105), (256, 105))
        tip, lead_to = 367, 105
    elif kind == "NOT":
        body = [(105, 111), (105, 401), (365, 256)]
        tip, lead_to = 365, 105
    else:
        body = or_back() + [(192, 105)]
        body += cubic((192, 105), (300, 105), (365, 190), (393, 256))
        body += cubic((393, 256), (365, 322), (300, 407), (192, 407))
        tip, lead_to = 393, 140
    lines = [((SVG_IN_X, y), (lead_to, y)) for y in pins]
    lines.append(((tip, SVG_MID_Y), (SVG_OUT_X, SVG_MID_Y)))
    back = or_back(-56) if kind in ("XOR", "XNOR") else None
    return lines, body, back, inverted


def _h_seg(x0, x1, cy, ht=5, gap=3):
    return ([
        (x0 + gap, cy), (x0 + gap + ht, cy - ht), (x1 - gap - ht, cy - ht),
        (x1 - gap, cy), (x1 - gap - ht, cy + ht), (x0 + gap + ht, cy + ht),
    ], ((x0 + x1) / 2, cy))


def _v_seg(cx, y0, y1, ht=5, gap=3):
    return ([
        (cx, y0 + gap), (cx + ht, y0 + gap + ht), (cx + ht, y1 - gap - ht),
        (cx, y1 - gap), (cx - ht, y1 - gap - ht), (cx - ht, y0 + gap + ht),
    ], (cx, (y0 + y1) / 2))


def seven_segment_shapes():
    lx, rx = 14, 66
    ty, my, by = 14, 68, 122
    return [
        ("A", *_h_seg(lx, rx, ty)), ("B", *_v_seg(rx, ty, my)),
        ("C", *_v_seg(rx, my, by)), ("D", *_h_seg(lx, rx, by)),
        ("E", *_v_seg(lx, my, by)), ("F", *_v_seg(lx, ty, my)),
        ("G", *_h_seg(lx, rx, my)),
    ]


SEVENSEG_POLYS = seven_segment_shapes()


# ------------------------------------------------------- geometry utilities

def _point_to_segment_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _on_segment(px, py, qx, qy, rx, ry):
    return min(px, qx) <= rx <= max(px, qx) and min(py, qy) <= ry <= max(py, qy)


def _segments_intersect(a1, a2, b1, b2):
    ax1, ay1 = a1; ax2, ay2 = a2; bx1, by1 = b1; bx2, by2 = b2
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
    if d1 == 0 and _on_segment(bx1, by1, bx2, by2, ax1, ay1): return True
    if d2 == 0 and _on_segment(bx1, by1, bx2, by2, ax2, ay2): return True
    if d3 == 0 and _on_segment(ax1, ay1, ax2, ay2, bx1, by1): return True
    if d4 == 0 and _on_segment(ax1, ay1, ax2, ay2, bx2, by2): return True
    return False


def _segments_within(a1, a2, b1, b2, tol):
    if _segments_intersect(a1, a2, b1, b2):
        return True
    return (
        _point_to_segment_dist(a1[0], a1[1], b1[0], b1[1], b2[0], b2[1]) <= tol
        or _point_to_segment_dist(a2[0], a2[1], b1[0], b1[1], b2[0], b2[1]) <= tol
        or _point_to_segment_dist(b1[0], b1[1], a1[0], a1[1], a2[0], a2[1]) <= tol
        or _point_to_segment_dist(b2[0], b2[1], a1[0], a1[1], a2[0], a2[1]) <= tol
    )


def _segment_intersects_rect(ax, ay, bx, by, rx0, ry0, rx1, ry1):
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - rx0), (dx, rx1 - ax), (-dy, ay - ry0), (dy, ry1 - ay)):
        if p == 0:
            if q < 0: return False
        else:
            r = q / p
            if p < 0:
                if r > t1: return False
                if r > t0: t0 = r
            else:
                if r < t0: return False
                if r < t1: t1 = r
    return t0 <= t1


def _rects_intersect(a, b):
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def _polyline_intersects_rect(pts, rect):
    if not pts: return False
    if len(pts) == 1:
        x, y = pts[0]
        return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]
    return any(_segment_intersects_rect(ax, ay, bx, by, *rect)
               for (ax, ay), (bx, by) in zip(pts, pts[1:]))


def _simplify_orth(pts):
    out = []
    for pt in pts:
        p = [pt[0], pt[1]]
        while True:
            if out and p == out[-1]: break
            if len(out) >= 2 and ((out[-2][0] == out[-1][0] == p[0])
                                  or (out[-2][1] == out[-1][1] == p[1])):
                out.pop(); continue
            out.append(p); break
    return out


def _append_grid_step(path, target):
    if not path: return [[target[0], target[1]]]
    lx, ly = path[-1]
    gx, gy = target
    if gx == lx and gy == ly: return path
    if gx == lx or gy == ly: return _simplify_orth(path + [[gx, gy]])
    elbow = [gx, ly] if abs(gx - lx) >= abs(gy - ly) else [lx, gy]
    return _simplify_orth(path + [elbow, [gx, gy]])


def _orth_polyline(a, waypoints, b, snap=True):
    pts = [[a[0], a[1]]]
    if waypoints:
        for wp in waypoints:
            pts = _append_grid_step(pts, wp)
        return _append_grid_step(pts, b)
    if a[0] == b[0] or a[1] == b[1]:
        return [list(a), list(b)]
    mid = (a[0] + b[0]) / 2
    if snap: mid = round(mid / GRID_SIZE) * GRID_SIZE
    return _simplify_orth([list(a), [mid, a[1]], [mid, b[1]], list(b)])


# --------------------------------------------------------------- A* router

def _astar_orth_route(start, goal, obstacles=(), grid=GRID_SIZE):
    sx, sy = round(start[0] / grid), round(start[1] / grid)
    gx, gy = round(goal[0] / grid), round(goal[1] / grid)
    sc, gc = (sx, sy), (gx, gy)
    blocked = set()
    for x0, y0, x1, y1 in obstacles:
        ix0, ix1 = math.floor(x0 / grid), math.ceil(x1 / grid)
        iy0, iy1 = math.floor(y0 / grid), math.ceil(y1 / grid)
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                cell = (ix, iy)
                if cell not in (sc, gc): blocked.add(cell)
    margin = 12
    min_x, max_x = min(sx, gx) - margin, max(sx, gx) + margin
    min_y, max_y = min(sy, gy) - margin, max(sy, gy) + margin
    dirs = ((1, 0), (0, 1), (-1, 0), (0, -1))
    h = lambda c: abs(c[0] - gx) + abs(c[1] - gy)
    init = (sc, -1)
    queue = [(h(sc), 0.0, sc, -1)]
    costs = {init: 0.0}
    parents = {}
    final, expansions = None, 0
    while queue and expansions < 12000:
        _, g, cell, pd = heapq.heappop(queue)
        if g != costs.get((cell, pd)): continue
        if cell == gc: final = (cell, pd); break
        expansions += 1
        for direction, (dx, dy) in enumerate(dirs):
            nxt = (cell[0] + dx, cell[1] + dy)
            if nxt in blocked or not (min_x <= nxt[0] <= max_x) or not (min_y <= nxt[1] <= max_y):
                continue
            ng = g + (1.0 + (2.2 if pd not in (-1, direction) else 0.0))
            ns = (nxt, direction)
            if ng < costs.get(ns, float("inf")):
                costs[ns] = ng
                parents[ns] = (cell, pd)
                heapq.heappush(queue, (ng + h(nxt), ng, nxt, direction))
    if final is None: return None
    cells, state = [], final
    while state in parents:
        cells.append(state[0]); state = parents[state]
    cells.append(sc); cells.reverse()
    return _simplify_orth([[x * grid, y * grid] for x, y in cells])


# ------------------------------------------------------------------ dialogs

def _center(win, parent):
    """Place `win` over the middle of `parent`."""
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_reqheight()) // 2
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


class _Dialog(tk.Toplevel):
    def __init__(self, parent, title, theme):
        super().__init__(parent)
        self.title(title); self.transient(parent); self.resizable(False, False)
        self.configure(bg=theme["panel_bg"]); self.theme = theme; self.result = None
        self.bind("<Escape>", lambda e: self.destroy())

    def _buttons(self, ok_cmd=None, ok_label="OK"):
        t = self.theme
        f = tk.Frame(self, bg=t["panel_bg"])
        if self.grid_slaves():          # Tk can't mix grid and pack in one window
            columns, rows = self.grid_size()
            f.grid(row=rows, column=0, columnspan=columns, pady=(0, 10))
        else:
            f.pack(pady=(0, 10))
        if ok_cmd:
            tk.Button(f, text=ok_label, width=10, command=ok_cmd, bg=t["btn_bg"],
                      fg=t["text"], activebackground=t["btn_active"]).pack(side="left", padx=4)
        tk.Button(f, text="Cancel", width=10, command=self.destroy, bg=t["btn_bg"],
                  fg=t["text"], activebackground=t["btn_active"]).pack(side="left", padx=4)
        return f

    def _show(self, focus=None):
        if focus: focus.focus_set()
        _center(self, self.master)
        self.grab_set(); self.wait_window()


class ComponentDialog(_Dialog):
    def __init__(self, parent, categories, theme):
        super().__init__(parent, "Create Gate", theme)
        t = theme
        tk.Label(self, text="Name", bg=t["panel_bg"], fg=t["text"]
                 ).grid(row=0, column=0, sticky="w", padx=10, pady=(12, 2))
        self.name = tk.Entry(self, width=30, bg=t["entry_bg"], fg=t["text"],
                             insertbackground=t["text"])
        self.name.grid(row=0, column=1, padx=10, pady=(12, 2))
        tk.Label(self, text="Category", bg=t["panel_bg"], fg=t["text"]
                 ).grid(row=1, column=0, sticky="w", padx=10, pady=2)
        self.category = ttk.Combobox(self, values=categories, width=28)
        self.category.set("Custom"); self.category.grid(row=1, column=1, padx=10, pady=2)
        tk.Label(self, justify="left", bg=t["panel_bg"], fg=t["muted"],
                 text="SWITCHes become inputs, LAMPs become outputs, ordered top to bottom."
                 ).grid(row=2, column=0, columnspan=2, padx=10, pady=8)
        self._buttons(self._ok, "Create")
        self.bind("<Return>", lambda e: self._ok())
        self._show(self.name)

    def _ok(self):
        self.result = (self.name.get(), self.category.get()); self.destroy()


class CommentDialog(_Dialog):
    def __init__(self, parent, theme, title="Comment", initial=""):
        super().__init__(parent, title, theme)
        t = theme
        tk.Label(self, text="Comment text (Ctrl+Enter to save):",
                 bg=t["panel_bg"], fg=t["text"]
                 ).pack(anchor="w", padx=10, pady=(10, 4))
        self.text = tk.Text(self, width=36, height=5, wrap="word", bg=t["entry_bg"],
                            fg=t["text"], insertbackground=t["text"], font=("Helvetica", 10))
        self.text.pack(padx=10, pady=4)
        if initial: self.text.insert("1.0", initial)
        self._buttons(self._ok, "Save")
        self.text.bind("<Control-Return>", lambda e: (self._ok(), "break")[1])
        self._show(self.text)

    def _ok(self):
        self.result = self.text.get("1.0", "end-1c").strip(); self.destroy()


class BitsDialog(_Dialog):
    def __init__(self, parent, node, theme):
        super().__init__(parent, "Set Bits", theme)
        t = theme
        self.node = node
        tk.Label(self, text=f"{node.kind} ({node.name})", font=("Helvetica", 10, "bold"),
                 bg=t["panel_bg"], fg=t["text"]).pack(anchor="w", padx=12, pady=(10, 4))
        row = tk.Frame(self, bg=t["panel_bg"]); row.pack(fill="x", padx=12, pady=4)
        tk.Label(row, text=f"{node.bits_label} ({node.min_bits}\u2013{node.max_bits}):",
                 bg=t["panel_bg"], fg=t["text"]).pack(side="left")
        self.var = tk.StringVar(value=str(node.bits))
        self.spin = tk.Spinbox(row, from_=node.min_bits, to=node.max_bits, textvariable=self.var,
                               width=5, justify="center", bg=t["entry_bg"], fg=t["text"],
                               buttonbackground=t["btn_bg"], insertbackground=t["text"])
        self.spin.pack(side="right", padx=(10, 0))
        self.preview = tk.Label(self, text="", bg=t["panel_bg"], fg=t["muted"])
        self.preview.pack(anchor="w", padx=12, pady=(2, 8))
        self.var.trace_add("write", lambda *_: self._update_preview())
        self._update_preview()
        self._buttons(self._ok, "Apply")
        self.bind("<Return>", lambda e: self._ok())
        self.spin.selection_range(0, "end")
        self._show(self.spin)

    def _parsed_bits(self):
        try: bits = int(self.var.get().strip())
        except ValueError: return None
        return bits if self.node.min_bits <= bits <= self.node.max_bits else None

    def _update_preview(self):
        bits = self._parsed_bits()
        if bits is None:
            self.preview.config(text=f"Enter a whole number from {self.node.min_bits} to {self.node.max_bits}.")
            return
        n_in, n_out = (len(x) for x in self.node.pins(bits))
        k = self.node.kind
        desc = {"DECODER": f"{bits}-to-{2 ** bits} decoder",
                "ENCODER": f"{2 ** bits}-to-{bits} priority encoder",
                "MUX": f"{2 ** bits}-to-1 multiplexer",
                "DEMUX": f"1-to-{2 ** bits} demultiplexer"}.get(k, f"{bits}-bit {k.lower()}")
        self.preview.config(text=f"{desc} ({n_in} in, {n_out} out)")

    def _ok(self):
        bits = self._parsed_bits()
        if bits is None:
            messagebox.showerror("Set Bits",
                                 f"{self.node.kind} supports {self.node.min_bits} to {self.node.max_bits} bits.",
                                 parent=self); return
        self.result = bits; self.destroy()


def _fmt_hz(freq):
    return f"{freq:g} Hz"


class ClockDialog(_Dialog):
    def __init__(self, parent, node, theme):
        super().__init__(parent, "Configure Clock", theme)
        t = theme
        tk.Label(self, text=f"CLOCK ({node.name})", font=("Helvetica", 10, "bold"),
                 bg=t["panel_bg"], fg=t["text"]).pack(anchor="w", padx=12, pady=(10, 4))
        row = tk.Frame(self, bg=t["panel_bg"]); row.pack(fill="x", padx=12, pady=4)
        tk.Label(row, text=f"Frequency (Hz, {MIN_FREQ_HZ}\u2013{MAX_FREQ_HZ}):",
                 bg=t["panel_bg"], fg=t["text"]).pack(side="left")
        self.var = tk.StringVar(value=f"{node.frequency:g}")
        self.entry = tk.Entry(row, textvariable=self.var, width=10, justify="center",
                              bg=t["entry_bg"], fg=t["text"], insertbackground=t["text"])
        self.entry.pack(side="right", padx=(10, 0))
        presets = tk.Frame(self, bg=t["panel_bg"]); presets.pack(fill="x", padx=12, pady=2)
        tk.Label(presets, text="Presets:", bg=t["panel_bg"], fg=t["muted"]).pack(side="left")
        for hz in (0.5, 1, 2, 5, 10, 20):
            tk.Button(presets, text=f"{hz}", width=3, command=lambda v=hz: self.var.set(str(v)),
                      bg=t["btn_bg"], fg=t["text"], activebackground=t["btn_active"],
                      relief="flat", padx=4, pady=1).pack(side="left", padx=2)
        self.preview = tk.Label(self, text="", bg=t["panel_bg"], fg=t["muted"])
        self.preview.pack(anchor="w", padx=12, pady=(4, 8))
        self.var.trace_add("write", lambda *_: self._update_preview())
        self._update_preview()
        self._buttons(self._ok, "Apply")
        self.bind("<Return>", lambda e: self._ok())
        self.entry.selection_range(0, "end")
        self._show(self.entry)

    def _parsed(self):
        try:
            f = float(self.var.get().strip())
        except ValueError:
            return None
        return f if (f == f and MIN_FREQ_HZ <= f <= MAX_FREQ_HZ) else None

    def _update_preview(self):
        f = self._parsed()
        if f is None:
            self.preview.config(text=f"Enter a number between {MIN_FREQ_HZ} and {MAX_FREQ_HZ} Hz.")
        else:
            period_ms = 1000.0 / f
            self.preview.config(text=f"Period: {period_ms:.0f} ms ({period_ms / 2:.0f} ms high / low)")

    def _ok(self):
        f = self._parsed()
        if f is None:
            messagebox.showerror("Configure Clock",
                                 f"Frequency must be between {MIN_FREQ_HZ} and {MAX_FREQ_HZ} Hz.",
                                 parent=self)
            return
        self.result = f; self.destroy()


class SignalGenDialog(_Dialog):
    def __init__(self, parent, node, theme):
        super().__init__(parent, "Configure Binary Signal Generator", theme)
        t = theme
        tk.Label(self, text=f"SIGNAL GEN ({node.name})", font=("Helvetica", 10, "bold"),
                 bg=t["panel_bg"], fg=t["text"]).pack(anchor="w", padx=12, pady=(10, 4))

        p_row = tk.Frame(self, bg=t["panel_bg"]); p_row.pack(fill="x", padx=12, pady=4)
        tk.Label(p_row, text="Bit pattern (0/1):", bg=t["panel_bg"], fg=t["text"]).pack(side="left")
        self.pat_var = tk.StringVar(value=node.pattern)
        self.pat_entry = tk.Entry(p_row, textvariable=self.pat_var, width=22,
                                  bg=t["entry_bg"], fg=t["text"], insertbackground=t["text"],
                                  font=("Consolas", 10))
        self.pat_entry.pack(side="right", padx=(10, 0))

        pats = tk.Frame(self, bg=t["panel_bg"]); pats.pack(fill="x", padx=12, pady=2)
        tk.Label(pats, text="Examples:", bg=t["panel_bg"], fg=t["muted"]).pack(side="left")
        for p in ("10", "1010", "1100", "1000", "11110000"):
            tk.Button(pats, text=p, command=lambda v=p: self.pat_var.set(v),
                      bg=t["btn_bg"], fg=t["text"], activebackground=t["btn_active"],
                      relief="flat", padx=4, pady=1, font=("Consolas", 8)).pack(side="left", padx=2)

        f_row = tk.Frame(self, bg=t["panel_bg"]); f_row.pack(fill="x", padx=12, pady=4)
        tk.Label(f_row, text=f"Tick rate (Hz, {MIN_FREQ_HZ}\u2013{MAX_FREQ_HZ}):",
                 bg=t["panel_bg"], fg=t["text"]).pack(side="left")
        self.freq_var = tk.StringVar(value=f"{node.frequency:g}")
        self.freq_entry = tk.Entry(f_row, textvariable=self.freq_var, width=10, justify="center",
                                   bg=t["entry_bg"], fg=t["text"], insertbackground=t["text"])
        self.freq_entry.pack(side="right", padx=(10, 0))

        self.loop_var = tk.BooleanVar(value=node.loop)
        tk.Checkbutton(self, text="Repeat pattern continuously (Loop)",
                       variable=self.loop_var, bg=t["panel_bg"], fg=t["text"],
                       selectcolor=t["entry_bg"], activebackground=t["panel_bg"],
                       activeforeground=t["text"]).pack(anchor="w", padx=12, pady=2)

        self.preview = tk.Label(self, text="", bg=t["panel_bg"], fg=t["muted"])
        self.preview.pack(anchor="w", padx=12, pady=(2, 8))
        self.pat_var.trace_add("write", lambda *_: self._update_preview())
        self.freq_var.trace_add("write", lambda *_: self._update_preview())
        self._update_preview()
        self._buttons(self._ok, "Apply")
        self.bind("<Return>", lambda e: self._ok())
        self.pat_entry.selection_range(0, "end")
        self._show(self.pat_entry)

    def _parsed(self):
        try:
            pat = _clean_pattern(self.pat_var.get())
        except ValueError as exc:
            return None, None, str(exc)
        try:
            freq = float(self.freq_var.get().strip())
        except ValueError:
            return None, None, "Enter a valid number for Hz."
        if not (freq == freq and MIN_FREQ_HZ <= freq <= MAX_FREQ_HZ):
            return None, None, f"Tick rate must be between {MIN_FREQ_HZ} and {MAX_FREQ_HZ} Hz."
        return pat, freq, None

    def _update_preview(self):
        pat, freq, err = self._parsed()
        if err:
            self.preview.config(text=err)
        else:
            step_ms = 1000.0 / freq
            self.preview.config(text=f"{len(pat)} bits \u00b7 {step_ms:.0f} ms/bit \u00b7 cycle {len(pat) * step_ms / 1000:.2f} s")

    def _ok(self):
        pat, freq, err = self._parsed()
        if err:
            messagebox.showerror("Configure Signal Generator", err, parent=self)
            return
        self.result = (pat, freq, self.loop_var.get())
        self.destroy()


class TruthTableWindow(tk.Toplevel):
    def __init__(self, parent, input_names, output_names, rows, theme):
        super().__init__(parent)
        self.title("Truth Table"); self.configure(bg=theme["panel_bg"])
        self.geometry("+%d+%d" % (parent.winfo_rootx() + 60, parent.winfo_rooty() + 60))
        n_in = len(input_names)
        headings = list(input_names) + [""] + list(output_names)
        ids = [f"c{i}" for i in range(len(headings))]
        tree = ttk.Treeview(self, columns=ids, show="headings",
                            height=min(len(rows), 16), selectmode="none")
        for i, (cid, text) in enumerate(zip(ids, headings)):
            tree.heading(cid, text=text)
            tree.column(cid, width=14 if i == n_in else max(60, 9 * len(text) + 20),
                        anchor="center", stretch=(i != n_in))
        tree.tag_configure("odd", background=theme["table_odd"])
        for k, (ins, outs) in enumerate(rows):
            tree.insert("", "end",
                        values=[int(v) for v in ins] + [""] + [int(v) for v in outs],
                        tags=("odd",) if k % 2 else ())
        scroll = ttk.Scrollbar(self, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
        self.bind("<Escape>", lambda e: self.destroy())


# -------------------------------------------------------------------- app

def _cached_frame(method):
    def wrapper(self, *args, **kwargs):
        with self._frame_cache():
            return method(self, *args, **kwargs)
    return wrapper


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.geometry("1220x740")
        self._set_app_icon()

        self.library = Library()
        self.circuit = Circuit(self.library)
        self.layout = {}
        self.wire_paths = {}
        self._route_cache = {}
        self._frame = None
        self._redraw_pending = False
        self.strokes = []
        self.comments = []
        self._comment_boxes = {}
        self._next_comment_id = 1
        self.path = None
        self._saved_snapshot = None
        self.placing = None
        self.tool = "select"
        self.pen_color_idx = 0
        self.snap_enabled = True
        self.dark_mode = True
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0
        self._space_down = False
        self._pan_drag = None
        self._eraser_pos = None
        self.drag = None
        self.wire_draft = None
        self.selected_nodes = set()
        self.selected_wires = set()
        self.selected_comments = set()
        self.selected_strokes = set()
        self.probes = []
        self.junctions = []
        self._undo_stack = []
        self._redo_stack = []
        self._history_before = None
        self._clipboard = None
        self._trace = None
        self.sim_running = False
        self.sim_cycle_hz = 1.0
        self.sim_cycle_count = 0
        self._sim_after_id = None
        self._sim_deadlines = {}
        self._buffer_deadline = None

        self.ttk_style = ttk.Style(self); self.ttk_style.theme_use("clam")
        self._build_ui(); self._apply_theme(); self._load_library()
        self._update_title()
        self._saved_snapshot = self._current_snapshot()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---- properties (compat with old call sites) ----------------------

    @property
    def theme(self): return THEMES["dark" if self.dark_mode else "light"]

    @property
    def selected_node(self):
        if len(self.selected_nodes) == 1:
            return self.circuit.nodes.get(next(iter(self.selected_nodes)))
        return None

    @selected_node.setter
    def selected_node(self, node):
        self.selected_nodes.clear()
        if node is not None: self.selected_nodes.add(node.id)

    @property
    def selected_wire(self):
        return next(iter(self.selected_wires)) if len(self.selected_wires) == 1 else None

    @selected_wire.setter
    def selected_wire(self, wire):
        self.selected_wires.clear()
        if wire is not None: self.selected_wires.add(wire)

    # ---- transforms ---------------------------------------------------

    def w2s(self, wx, wy): return wx * self.zoom + self.pan_x, wy * self.zoom + self.pan_y
    def s2w(self, sx, sy): return (sx - self.pan_x) / self.zoom, (sy - self.pan_y) / self.zoom
    def _lw(self, base=2): return max(1, round(base * self.zoom))
    def _font(self, size, weight=""):
        px = max(5, round(size * self.zoom))
        return ("Helvetica", px, weight) if weight else ("Helvetica", px)

    # ---- UI construction ---------------------------------------------

    def _set_app_icon(self):
        ico = _resource_path(os.path.join("assets", "icon.ico"))
        png = _resource_path(os.path.join("assets", "icon.png"))
        if os.path.exists(ico):
            try: self.iconbitmap(ico)
            except tk.TclError: pass
        if os.path.exists(png):
            try:
                self._icon_img = tk.PhotoImage(file=png)
                self.iconphoto(True, self._icon_img)
            except tk.TclError: pass

    def _toolbar_icon(self, key):
        icon_theme = "dark" if self.dark_mode else "light"
        cache_key = (icon_theme, key)
        image = self.toolbar_icon_images.get(cache_key)
        if image is None:
            image = tk.PhotoImage(data=TOOLBAR_ICON_PNG[cache_key])
            self.toolbar_icon_images[cache_key] = image
        return image

    def _build_ui(self):
        self.bar1 = tk.Frame(self); self.bar1.pack(fill="x")
        self.menu_buttons = []
        self.toolbar_icon_images = {}
        self.toolbar_icon_buttons = {}
        for key, label, cmd in (("new", "New file", self.new_file),
                                ("open", "Open file", self.open_file),
                                ("save", "Save file", self.save_file),
                                ("undo", "Undo", self.undo),
                                ("redo", "Redo", self.redo)):
            image = self._toolbar_icon(key)
            b = tk.Button(self.bar1, image=image, text="", command=cmd, relief="flat",
                          bd=0, padx=5, pady=3, width=34, height=32)
            b.pack(side="left"); self.toolbar_icon_buttons[key] = b
            b.bind("<Enter>", lambda _e, tip=label: self.status.configure(text=tip))
            b.bind("<Leave>", lambda _e: self.status.configure(text=getattr(self, "_tool_hint", "")))
            self.menu_buttons.append(b)
        for text, cmd in (("Templates", self.show_templates),
                          ("Key List", self.show_key_list), ("Create Gate", self.create_gate),
                          ("Manage Gates", self.manage_gates),
                          ("Clear Board", self.clear_board), ("Truth Table", self.show_truth_table)):
            b = tk.Button(self.bar1, text=text, command=cmd, relief="flat", padx=9, pady=5)
            b.pack(side="left"); self.menu_buttons.append(b)

        self.sep1 = tk.Frame(self.bar1, width=1)
        self.sep1.pack(side="left", fill="y", padx=5, pady=4)

        self.snap_btn = tk.Button(self.bar1, text="Snap: ON", command=self.toggle_snap,
                                  relief="flat", padx=9, pady=5)
        self.snap_btn.pack(side="left")
        self.theme_btn = tk.Button(self.bar1, text="Dark Mode",
                                   command=self.toggle_dark_mode, relief="flat", padx=9, pady=5)
        self.theme_btn.pack(side="left")
        self.status = tk.Label(self.bar1, text=""); self.status.pack(side="right", padx=10)

        self.mid_divider = tk.Frame(self, height=1); self.mid_divider.pack(fill="x")

        self.bar2 = tk.Frame(self); self.bar2.pack(fill="x")
        self.tool_buttons = {}
        self.tool_icon_images = {}
        tool_names = {"select": "Select", "input": "Input", "trace": "Trace Connection",
                      "pan": "Pan", "omni_eraser": "Omni-Eraser", "pen": "Pen", "text": "Text Box"}
        self.tool_names = tool_names
        for key in ("select", "input", "trace", "pan", "omni_eraser", "pen", "text"):
            icon_data = TOOL_ICON_PNG[("light", key)]
            image = tk.PhotoImage(data=icon_data)
            self.tool_icon_images[("light", key)] = image
            b = tk.Button(self.bar2, image=image, text="", command=lambda k=key: self.set_tool(k),
                          relief="flat", bd=0, padx=7, pady=5, width=38, height=34,
                          takefocus=True)
            b.pack(side="left"); self.tool_buttons[key] = b
            b.bind("<Enter>", lambda _e, k=key: self.status.configure(text=f"{tool_names[k]} tool"))
            b.bind("<Leave>", lambda _e: self.status.configure(text=getattr(self, "_tool_hint", "")))

        self.rename_btn = tk.Button(self.bar2, text="Rename", command=self.rename_selected,
                                    relief="flat", padx=9, pady=5); self.rename_btn.pack(side="left")
        self.rotate_btn = tk.Button(self.bar2, image=self._toolbar_icon("rotate"), command=self.rotate_selected,
                                     relief="flat", bd=0, padx=5, pady=3, width=34, height=32)
        self.rotate_btn.pack(side="left")
        self.rotate_btn.bind("<Enter>", lambda _e: self.status.configure(text="Rotate selected component 90° clockwise (R)"))
        self.rotate_btn.bind("<Leave>", lambda _e: self.status.configure(text=getattr(self, "_tool_hint", "")))
        self.bits_btn = tk.Button(self.bar2, text="Set Bits", command=self.set_bits_selected,
                                  relief="flat", padx=9, pady=5); self.bits_btn.pack(side="left")
        self.config_btn = tk.Button(self.bar2, text="Config Hz", command=self.configure_selected,
                                    relief="flat", padx=9, pady=5); self.config_btn.pack(side="left")
        self.pen_color_btn = tk.Button(self.bar2, text="Ink: Auto", command=self.cycle_pen_color,
                                       relief="flat", padx=8, pady=5)
        self.pen_color_btn.pack(side="left")
        self.sep2 = tk.Frame(self.bar2, width=1); self.sep2.pack(side="left", fill="y", padx=5, pady=4)

        self.zoom_label = tk.Label(self.bar2, text=""); self.zoom_label.pack(side="left", padx=(2, 0))
        self.zoom_icon_buttons = {}
        for key, tip, cmd in (("zoom_out", "Zoom out", lambda: self.zoom_center(1 / 1.15)),
                              ("zoom_reset", "Reset zoom", self.reset_view),
                              ("zoom_in", "Zoom in", lambda: self.zoom_center(1.15))):
            b = tk.Button(self.bar2, image=self._toolbar_icon(key), command=cmd,
                          relief="flat", bd=0, padx=4, pady=3, width=34, height=32)
            b.pack(side="left")
            self.zoom_icon_buttons[key] = b
            b.bind("<Enter>", lambda _e, label=tip: self.status.configure(text=label))
            b.bind("<Leave>", lambda _e: self.status.configure(text=getattr(self, "_tool_hint", "")))
            if key == "zoom_reset": self.zoom_reset_btn = b

        self.sep3 = tk.Frame(self.bar2, width=1); self.sep3.pack(side="left", fill="y", padx=6, pady=4)
        self.sim_run_btn = tk.Button(self.bar2, text="\u25b6 Run", command=self.toggle_sim,
                                     relief="flat", padx=9, pady=5)
        self.sim_run_btn.pack(side="left")
        self.sim_step_btn = tk.Button(self.bar2, text="\u23ed Step", command=self.step_simulation,
                                      relief="flat", padx=8, pady=5)
        self.sim_step_btn.pack(side="left")
        self.sim_reset_btn = tk.Button(self.bar2, text="\u21ba Reset", command=self.reset_simulation,
                                       relief="flat", padx=8, pady=5)
        self.sim_reset_btn.pack(side="left")
        self.sim_rate_label = tk.Label(self.bar2, text="Cycle Hz:")
        self.sim_rate_label.pack(side="left", padx=(6, 2))
        self.sim_rate_var = tk.StringVar(value=f"{self.sim_cycle_hz:g}")
        self.sim_rate_spin = tk.Spinbox(self.bar2, from_=0.1, to=MAX_FREQ_HZ, increment=0.5,
                                        width=5, textvariable=self.sim_rate_var, justify="center",
                                        command=self._on_sim_rate_change)
        self.sim_rate_spin.pack(side="left")
        self.sim_rate_spin.bind("<Return>", lambda _e: (self._on_sim_rate_change(), self.canvas.focus_set()))
        self.sim_rate_spin.bind("<FocusOut>", lambda _e: self._on_sim_rate_change())
        self.sim_cycle_label = tk.Label(self.bar2, text="C: 0")
        self.sim_cycle_label.pack(side="left", padx=(8, 4))

        self.top_divider = tk.Frame(self, height=2); self.top_divider.pack(fill="x")

        self.body = tk.Frame(self); self.body.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(self.body, width=180); self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.tree = ttk.Treeview(self.sidebar, show="tree", selectmode="browse")
        self.tree.column("#0", width=160)
        scroll = ttk.Scrollbar(self.sidebar, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_pick)
        self.side_divider = tk.Frame(self.body, width=2); self.side_divider.pack(side="left", fill="y")

        self.canvas = tk.Canvas(self.body, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        for seq, fn in (
            ("<ButtonPress-1>", self.on_press), ("<B1-Motion>", self.on_motion),
            ("<ButtonRelease-1>", self.on_release), ("<Motion>", self.on_hover),
            ("<Double-Button-1>", self.on_double_click), ("<ButtonPress-2>", self.on_pan_press),
            ("<B2-Motion>", self.on_pan_motion), ("<ButtonRelease-2>", self.on_pan_release),
            ("<ButtonPress-3>", self.on_right_click), ("<MouseWheel>", self.on_wheel),
            ("<Button-4>", lambda e: self.zoom_at(e.x, e.y, 1.15)),
            ("<Button-5>", lambda e: self.zoom_at(e.x, e.y, 1 / 1.15)),
            ("<Leave>", self._on_canvas_leave), ("<Configure>", lambda e: self.redraw()),
        ):
            self.canvas.bind(seq, fn)

        for seq, fn in (
            ("<Escape>", self._on_escape), ("<Delete>", self._on_delete_key),
            ("<BackSpace>", self._on_delete_key), ("<Control-a>", self._on_select_all),
            ("<Control-A>", self._on_select_all), ("<Control-z>", self.undo),
            ("<Control-Z>", self.undo), ("<Control-y>", self.redo),
            ("<Control-Y>", self.redo), ("<Control-c>", self.copy_selection),
            ("<Control-C>", self.copy_selection), ("<Control-v>", self.paste_selection),
            ("<Control-V>", self.paste_selection), ("<KeyPress-p>", self.toggle_signal_probe),
            ("<KeyPress-P>", self.toggle_signal_probe), ("<KeyPress-r>", lambda e: self.rotate_selected()),
            ("<KeyPress-R>", lambda e: self.rotate_selected()), ("<F2>", lambda e: self.rename_selected()),
            ("<KeyPress-space>", self._on_space_down),
            ("<KeyRelease-space>", self._on_space_up),
        ):
            self.bind(seq, fn)
        for key in "1234567890":
            self.bind(f"<KeyPress-{key}>", self._on_number_shortcut)
        self.bind("<KeyPress-parenright>", self._on_number_shortcut)

    def _apply_theme(self):
        t = self.theme
        self.configure(bg=t["panel_bg"])
        for w in (self.bar1, self.bar2, self.sidebar): w.configure(bg=t["panel_bg"])
        self.body.configure(bg=t["bg"]); self.canvas.configure(bg=t["bg"])
        for w in (self.top_divider, self.mid_divider, self.side_divider, self.sep1, self.sep2, self.sep3):
            w.configure(bg=t["border"])
        self.status.configure(bg=t["panel_bg"])
        self.zoom_label.configure(bg=t["panel_bg"], fg=t["muted"])
        self.sim_rate_label.configure(bg=t["panel_bg"], fg=t["muted"])
        self.sim_cycle_label.configure(bg=t["panel_bg"], fg=t["text"])
        self.sim_rate_spin.configure(bg=t["entry_bg"], fg=t["text"],
                                     buttonbackground=t["btn_bg"], insertbackground=t["text"])
        for b in self.menu_buttons + [self.rename_btn, self.bits_btn, self.config_btn,
                                      self.rotate_btn, self.sim_step_btn, self.sim_reset_btn,
                                      *self.zoom_icon_buttons.values()]:
            b.configure(bg=t["btn_bg"], fg=t["text"],
                        activebackground=t["btn_active"], activeforeground=t["text"])
        self.sim_run_btn.configure(
            text="\u23f8 Pause" if self.sim_running else "\u25b6 Run",
            bg=t["btn_on"] if self.sim_running else t["btn_bg"],
            fg=t["text"], activebackground=t["btn_active"], activeforeground=t["text"])
        # Refresh every toolbar image when the theme changes; keep image references alive.
        for key, b in self.toolbar_icon_buttons.items():
            b.configure(image=self._toolbar_icon(key))
        self.rotate_btn.configure(image=self._toolbar_icon("rotate"))
        for key, b in getattr(self, "zoom_icon_buttons", {}).items():
            b.configure(image=self._toolbar_icon(key))
        for key, b in self.tool_buttons.items():
            on_bg = t["btn_danger_on"] if key == "omni_eraser" else t["btn_on"]
            icon_theme = "dark" if self.dark_mode else "light"
            image = self.tool_icon_images.get((icon_theme, key))
            if image is None:
                image = tk.PhotoImage(data=TOOL_ICON_PNG[(icon_theme, key)])
                self.tool_icon_images[(icon_theme, key)] = image
            b.configure(image=image, bg=on_bg if self.tool == key else t["btn_bg"],
                        activebackground=t["btn_active"])
        name, hexc = PEN_COLORS[self.pen_color_idx]
        self.pen_color_btn.configure(text=f"Ink: {name}", bg=t["btn_bg"],
                                     fg=hexc or t["text"], activebackground=t["btn_active"],
                                     activeforeground=hexc or t["text"])
        self.snap_btn.configure(text="Snap: ON" if self.snap_enabled else "Snap: OFF",
                                bg=t["btn_on"] if self.snap_enabled else t["btn_bg"],
                                fg=t["text"], activebackground=t["btn_active"], activeforeground=t["text"])
        self.theme_btn.configure(text="Light Mode" if self.dark_mode else "Dark Mode",
                                 bg=t["btn_on"] if self.dark_mode else t["btn_bg"],
                                 fg=t["text"], activebackground=t["btn_active"], activeforeground=t["text"])
        self._update_zoom_label()
        self.ttk_style.configure("Treeview", background=t["tree_bg"], fieldbackground=t["tree_bg"],
                                 foreground=t["text"], borderwidth=0)
        self.ttk_style.map("Treeview", background=[("selected", t["tree_sel"])],
                           foreground=[("selected", t["text"])])
        self.ttk_style.configure("Treeview.Heading", background=t["panel_bg"], foreground=t["text"])
        self.ttk_style.configure("TCombobox", fieldbackground=t["entry_bg"],
                                 background=t["btn_bg"], foreground=t["text"])
        self.redraw()

    def _update_zoom_label(self):
        self.zoom_reset_btn.configure(image=self._toolbar_icon("zoom_reset"))
        self.zoom_reset_btn.bind("<Enter>", lambda _e: self.status.configure(text=f"Reset zoom (currently {round(self.zoom * 100)}%)"))

    def _update_title(self):
        self.title(f"Logic Gates v3 - {self.path or 'untitled'}")

    def say(self, msg="", ok=False):
        self.status.config(text=msg, fg=self.theme["status_ok"] if ok else self.theme["status_err"])

    def _typing_in_input(self):
        return isinstance(self.focus_get(), (tk.Entry, tk.Text, ttk.Combobox, tk.Spinbox))

    # ---- shortcuts ----------------------------------------------------

    def _on_number_shortcut(self, event):
        if self._typing_in_input(): return
        mapping = {"1": "AND", "2": "OR", "3": "NOT", "4": "NAND", "5": "NOR",
                   "6": "XOR", "7": "XNOR", "8": "SWITCH", "9": "BUTTON", "0": "LAMP"}
        kind = "7-SEGMENT" if (event.keysym == "parenright"
                               or (event.keysym == "0" and (event.state & 0x0001))) \
            else mapping.get(event.keysym)
        if not kind: return
        available = {k for kinds in self.library.categories().values() for k in kinds}
        if kind not in available: return
        self.set_tool("select"); self.arm(kind)
        self.say(f"{kind}: click the board to place it", ok=True)
        return "break"

    def _on_escape(self, _event=None):
        self.arm(None); self.wire_draft = None; self.drag = None; self._trace = None
        self._commit_history(); self._clear_selection()
        if self.tool != "select": self.set_tool("select")
        else: self.say(""); self.redraw()

    def _on_delete_key(self, _event=None):
        if self._typing_in_input() or not self._has_selection(): return
        self._begin_history(); self._delete_selection(); self._commit_history()

    def _on_select_all(self, _event=None):
        if self._typing_in_input(): return
        self._clear_selection()
        self.selected_nodes.update(self.circuit.nodes.keys())
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src: self.selected_wires.add((dst.id, slot))
        self.selected_comments.update(c["id"] for c in self.comments)
        self.selected_strokes.update(id(s) for s in self.strokes)
        if self._has_selection(): self._announce_selection()
        self.redraw(); return "break"

    def _on_canvas_leave(self, _event=None):
        if self._eraser_pos is not None:
            self._eraser_pos = None; self.redraw()

    def _on_space_down(self, _event=None):
        if self._typing_in_input() or self._space_down: return
        self._space_down = True; self.canvas.config(cursor="fleur")

    def _on_space_up(self, _event=None):
        if not self._space_down: return
        self._space_down = False; self._pan_drag = None; self._restore_cursor()

    def _restore_cursor(self):
        cursors = {"select": "crosshair" if self.placing else "", "input": "hand2",
                   "trace": "crosshair", "pan": "fleur", "omni_eraser": "crosshair",
                   "pen": "pencil", "text": "xterm"}
        self.canvas.config(cursor=cursors[self.tool])

    # ---- zoom & pan ---------------------------------------------------

    def on_wheel(self, e): self.zoom_at(e.x, e.y, 1.15 if e.delta > 0 else 1 / 1.15)

    def zoom_at(self, sx, sy, factor):
        nz = max(MIN_ZOOM, min(MAX_ZOOM, round(self.zoom * factor, 4)))
        if nz == self.zoom: return
        wx, wy = self.s2w(sx, sy)
        self.zoom = nz; self.pan_x = sx - wx * nz; self.pan_y = sy - wy * nz
        self._update_zoom_label(); self.redraw()

    def zoom_center(self, factor):
        w, h = max(self.canvas.winfo_width(), 200), max(self.canvas.winfo_height(), 200)
        self.zoom_at(w / 2, h / 2, factor)

    def reset_view(self):
        self.zoom = 1.0; self.pan_x = self.pan_y = 0.0
        self._update_zoom_label(); self.redraw()

    def on_pan_press(self, e):
        self._pan_drag = {"sx": e.x, "sy": e.y, "px": self.pan_x, "py": self.pan_y}
        self.canvas.config(cursor="fleur")

    def on_pan_motion(self, e):
        if not self._pan_drag: return
        self.pan_x = self._pan_drag["px"] + (e.x - self._pan_drag["sx"])
        self.pan_y = self._pan_drag["py"] + (e.y - self._pan_drag["sy"])
        self._request_redraw()

    def on_pan_release(self, _e=None):
        self._pan_drag = None
        if not self._space_down: self._restore_cursor()

    # ---- toolbar actions ---------------------------------------------

    def rename_selected(self):
        if self._typing_in_input(): return
        if len(self.selected_nodes) == 1:
            node = self.selected_node
            if node: self.rename(node)
        elif len(self.selected_nodes) > 1:
            self.say("Select a single part to rename it")
        else:
            self.say("Click a part to select it, then click Rename (or press F2)")

    def set_bits_selected(self):
        if self._typing_in_input(): return
        if len(self.selected_nodes) > 1:
            self.say("Select a single part to change its bit width"); return
        node = self.selected_node
        if node and node.id in self.circuit.nodes:
            if isinstance(node, ParametricGate): self.set_bits(node)
            else: self.say(f"'{node.name}' does not have a configurable bit width")
        else:
            self.say("Select an adder, encoder, decoder, mux, demux, buffer, or register, then click Set Bits")

    def configure_selected(self):
        if self._typing_in_input(): return
        if len(self.selected_nodes) > 1:
            self.say("Select a single clock or signal generator to configure"); return
        node = self.selected_node
        if node and node.id in self.circuit.nodes:
            if isinstance(node, (ClockGate, SignalGenGate)):
                self.configure_node(node)
            elif isinstance(node, ParametricGate):
                self.set_bits(node)
            else:
                self.say(f"'{node.name}' has no frequency or pattern settings")
        else:
            self.say("Select a CLOCK or SIGNAL GEN, then click Config Hz")

    def configure_node(self, node):
        if isinstance(node, ClockGate):
            d = ClockDialog(self, node, self.theme)
            if d.result is None: return
            self._begin_history()
            node.set_frequency(d.result)
            if self.sim_running:
                self._sim_deadlines[node.id] = time.monotonic() + node.half_period()
            self._commit_history()
            self.say(f"{node.name}: {_fmt_hz(node.frequency)}", ok=True)
            self.redraw()
        elif isinstance(node, SignalGenGate):
            d = SignalGenDialog(self, node, self.theme)
            if d.result is None: return
            pat, freq, loop = d.result
            self._begin_history()
            node.set_config(pat, freq, loop)
            self.circuit.settle()
            if self.sim_running:
                self._sim_deadlines[node.id] = time.monotonic() + node.period()
            self._commit_history()
            self.say(f"{node.name}: {pat} @ {_fmt_hz(freq)}", ok=True)
            self.redraw()

    # ---- sequential simulation ---------------------------------------

    def _on_sim_rate_change(self):
        try:
            val = float(self.sim_rate_var.get().strip())
        except ValueError:
            self.sim_rate_var.set(f"{self.sim_cycle_hz:g}")
            return
        if not (val == val and MIN_FREQ_HZ <= val <= MAX_FREQ_HZ):
            self.sim_rate_var.set(f"{self.sim_cycle_hz:g}")
            self.say(f"Cycle rate must be {MIN_FREQ_HZ}–{MAX_FREQ_HZ} Hz")
            return
        self.sim_cycle_hz = val
        if self.sim_running:
            self._buffer_deadline = time.monotonic() + 1.0 / self.sim_cycle_hz
        self.say(f"Buffer cycle rate: {_fmt_hz(self.sim_cycle_hz)}", ok=True)

    def _update_cycle_label(self):
        self.sim_cycle_label.config(text=f"C: {self.sim_cycle_count}")

    def _stop_sim(self):
        self.sim_running = False
        if self._sim_after_id is not None:
            try: self.after_cancel(self._sim_after_id)
            except tk.TclError: pass
            self._sim_after_id = None
        self._sim_deadlines.clear()
        self._buffer_deadline = None
        if hasattr(self, "sim_run_btn"):
            t = self.theme
            self.sim_run_btn.configure(text="\u25b6 Run", bg=t["btn_bg"])

    def toggle_sim(self):
        if self.sim_running:
            self._stop_sim()
            self.say("Simulation paused", ok=True)
            return
        self._on_sim_rate_change()
        now = time.monotonic()
        self._sim_deadlines = {}
        for node in self.circuit.nodes.values():
            if isinstance(node, ClockGate):
                self._sim_deadlines[node.id] = now + node.half_period()
            elif isinstance(node, SignalGenGate):
                self._sim_deadlines[node.id] = now + node.period()
        self._buffer_deadline = now + 1.0 / self.sim_cycle_hz
        self.sim_running = True
        t = self.theme
        self.sim_run_btn.configure(text="\u23f8 Pause", bg=t["btn_on"])
        self.say("Simulation running", ok=True)
        self._sim_tick()

    def _sim_tick(self):
        if not self.sim_running:
            return
        now = time.monotonic()
        changed = False
        live_ids = set(self.circuit.nodes)
        for nid in [k for k in self._sim_deadlines if k not in live_ids]:
            del self._sim_deadlines[nid]

        next_wakeup = now + 0.05
        has_buffers = any(isinstance(n, BufferGate) for n in self.circuit.nodes.values())

        for node in self.circuit.nodes.values():
            if isinstance(node, ClockGate):
                due = self._sim_deadlines.get(node.id)
                if due is None:
                    due = now + node.half_period()
                    self._sim_deadlines[node.id] = due
                if now >= due:
                    node.toggle()
                    changed = True
                    due = max(due + node.half_period(), now + 0.005)
                    self._sim_deadlines[node.id] = due
                next_wakeup = min(next_wakeup, due)
            elif isinstance(node, SignalGenGate):
                due = self._sim_deadlines.get(node.id)
                if due is None:
                    due = now + node.period()
                    self._sim_deadlines[node.id] = due
                if now >= due:
                    if node.step():
                        changed = True
                    else:
                        # Still redraw so active bit index highlight advances.
                        changed = True
                    due = max(due + node.period(), now + 0.005)
                    self._sim_deadlines[node.id] = due
                next_wakeup = min(next_wakeup, due)

        if has_buffers:
            if self._buffer_deadline is None:
                self._buffer_deadline = now + 1.0 / self.sim_cycle_hz
            if now >= self._buffer_deadline:
                self.circuit.step_buffers()
                self.sim_cycle_count += 1
                self._update_cycle_label()
                changed = True
                self._buffer_deadline = max(self._buffer_deadline + 1.0 / self.sim_cycle_hz, now + 0.005)
            next_wakeup = min(next_wakeup, self._buffer_deadline)

        if changed:
            self.circuit.settle()
            self.redraw()

        delay_ms = max(12, min(50, int((next_wakeup - time.monotonic()) * 1000)))
        self._sim_after_id = self.after(delay_ms, self._sim_tick)

    def step_simulation(self):
        self.circuit.step_all()
        self.sim_cycle_count += 1
        self._update_cycle_label()
        self.redraw()
        self.say(f"Stepped to cycle {self.sim_cycle_count}", ok=True)

    def reset_simulation(self):
        self.circuit.reset_state()
        self.sim_cycle_count = 0
        self._update_cycle_label()
        if self.sim_running:
            now = time.monotonic()
            for node in self.circuit.nodes.values():
                if isinstance(node, ClockGate):
                    self._sim_deadlines[node.id] = now + node.half_period()
                elif isinstance(node, SignalGenGate):
                    self._sim_deadlines[node.id] = now + node.period()
            self._buffer_deadline = now + 1.0 / self.sim_cycle_hz
        self.redraw()
        self.say("Sequential state reset", ok=True)

    def set_tool(self, tool):
        self.tool = tool; self.wire_draft = None; self.drag = None; self._eraser_pos = None
        if tool != "trace": self._trace = None
        if tool != "select": self.arm(None); self._clear_selection()
        self._restore_cursor()
        hints = {
            "select": "Select: click items to select them; drag selected items to move them; use output pins to wire",
            "input": "Input: click switches/clocks/signal gens to toggle or step; hold buttons to activate",
            "trace": "Trace: click a wire, pin, or part to highlight its connected net, upstream (blue) and downstream (orange)",
            "pan": "Pan: drag anywhere to move across the worktable (Esc exits)",
            "omni_eraser": "Omni-Eraser: click or drag across items to erase (Esc exits)",
            "pen": "Pen: drag to draw, right-click stroke to delete (Esc exits)",
            "text": "Text Box: click canvas to add comment (Esc exits)",
        }
        self._tool_hint = hints[tool]
        self.say(hints[tool], ok=True); self._apply_theme()

    # ---- trace connection tool ---------------------------------------

    def _pin_label(self, node, slot, is_output=False):
        if is_output:
            names = getattr(node, "output_names", None)
            if names and slot < len(names): return f"{node.name}.{names[slot]}"
            return node.name if node.n_outputs == 1 else f"{node.name}.OUT{slot}"
        names = getattr(node, "input_names", None)
        if names and slot < len(names): return f"{node.name}.{names[slot]}"
        return node.name if len(node.inputs) == 1 else f"{node.name}.IN{slot}"

    def _outgoing_wires(self, node_id, pin=None):
        out = []
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src and src.id == node_id and (pin is None or dst.input_pins[slot] == pin):
                    out.append((dst, slot))
        return out

    def _trace_upstream(self, start_node):
        up_wires, up_nodes = set(), set()
        seen = {start_node.id}
        stack = [start_node]
        while stack:
            curr = stack.pop()
            if curr is not start_node and curr.is_sequential:
                continue
            for slot, src in enumerate(curr.inputs):
                if not src:
                    continue
                up_wires.add((curr.id, slot))
                up_nodes.add(src.id)
                if not src.is_sequential and src.id not in seen:
                    seen.add(src.id)
                    stack.append(src)
        return up_wires, up_nodes

    def _trace_downstream(self, start_nodes):
        down_wires, down_nodes = set(), set()
        seen = set()
        stack = list(start_nodes)
        while stack:
            curr = stack.pop()
            if curr.id in seen:
                continue
            seen.add(curr.id)
            if curr.is_sequential:
                continue
            for dst, slot in self._outgoing_wires(curr.id):
                down_wires.add((dst.id, slot))
                down_nodes.add(dst.id)
                if not dst.is_sequential and dst.id not in seen:
                    stack.append(dst)
        return down_wires, down_nodes

    def _trace_net(self, src, pin):
        fanout = self._outgoing_wires(src.id, pin)
        net = {(dst.id, slot) for dst, slot in fanout}
        focus_nodes = {src.id} | {dst.id for dst, _ in fanout}
        up_wires, up_nodes = self._trace_upstream(src)
        down_wires, down_nodes = self._trace_downstream([dst for dst, _ in fanout])
        up_wires -= net
        down_wires -= net
        vals = self.circuit.evaluate_all()
        bit = int(bool(vals.get(src.id, [False])[pin])) if pin < src.n_outputs else 0
        loads = [self._pin_label(dst, slot, False) for dst, slot in fanout]
        load_str = ", ".join(loads[:4]) + (f" (+{len(loads) - 4} more)" if len(loads) > 4 else "")
        msg = f"Trace: {self._pin_label(src, pin, True)} = {bit} \u2192 {len(loads)} load(s)"
        if load_str: msg += f" ({load_str})"
        self._trace = {
            "net": net, "up_wires": up_wires, "down_wires": down_wires,
            "focus_nodes": focus_nodes,
            "up_nodes": up_nodes - focus_nodes,
            "down_nodes": down_nodes - focus_nodes,
        }
        self.say(msg, ok=True)

    def _trace_node(self, node):
        up_wires, up_nodes = self._trace_upstream(node)
        down_wires, down_nodes = set(), set()
        # Direct outputs from this node always trace even if node is sequential.
        fanout = self._outgoing_wires(node.id)
        for dst, slot in fanout:
            down_wires.add((dst.id, slot))
            down_nodes.add(dst.id)
        extra_w, extra_n = self._trace_downstream([dst for dst, _ in fanout])
        down_wires |= extra_w
        down_nodes |= extra_n
        focus = {node.id}
        n_in = sum(1 for s in node.inputs if s)
        msg = f"Trace: {node.name} ({node.kind}) \u00b7 {n_in} input(s) upstream, {len(fanout)} output wire(s) downstream"
        self._trace = {
            "net": set(), "up_wires": up_wires, "down_wires": down_wires,
            "focus_nodes": focus,
            "up_nodes": up_nodes - focus,
            "down_nodes": down_nodes - focus,
        }
        self.say(msg, ok=True)

    def _handle_trace_click(self, wx, wy):
        port = self.port_at(wx, wy)
        if port:
            if port[0] == "out":
                self._trace_net(port[1], port[2])
            else:
                dst, slot = port[1], port[2]
                src = dst.inputs[slot]
                if src:
                    self._trace_net(src, dst.input_pins[slot])
                else:
                    self._trace_node(dst)
            self.redraw(); return
        hit = self.wire_at(wx, wy)
        if hit:
            dst, slot = hit
            src = dst.inputs[slot]
            if src:
                self._trace_net(src, dst.input_pins[slot])
                self.redraw(); return
        node = self.node_at(wx, wy) or self.node_label_at(wx, wy)
        if node:
            self._trace_node(node)
            self.redraw(); return
        self._trace = None
        self.say("Trace cleared — click a wire, pin, or part to trace", ok=True)
        self.redraw()

    def cycle_pen_color(self):
        self.pen_color_idx = (self.pen_color_idx + 1) % len(PEN_COLORS); self._apply_theme()

    def toggle_snap(self): self.snap_enabled = not self.snap_enabled; self._apply_theme()
    def toggle_dark_mode(self): self.dark_mode = not self.dark_mode; self._apply_theme()

    def _snap(self, wx, wy):
        if self.snap_enabled:
            wx = round(wx / GRID_SIZE) * GRID_SIZE
            wy = round(wy / GRID_SIZE) * GRID_SIZE
        return [wx, wy]

    def _wire_cursor(self, wx, wy):
        port = self.port_at(wx, wy)
        if port and port[0] == "in":
            px, py = input_port(port[1], self.layout[port[1].id], port[2])
            return [px, py]
        return self._snap(wx, wy)

    # ---- picker ------------------------------------------------------

    def refresh_palette(self):
        was_open = {i: self.tk.getboolean(self.tree.item(i, "open"))
                    for i in self.tree.get_children()}
        self.tree.delete(*self.tree.get_children())
        for cat, kinds in self.library.categories().items():
            iid = "cat:" + cat
            self.tree.insert("", "end", iid=iid, text=cat, open=was_open.get(iid, True))
            for kind in kinds:
                self.tree.insert(iid, "end", iid=kind, text=kind)

    def on_pick(self, _event=None):
        picked = self.tree.selection()
        if picked and not picked[0].startswith("cat:"):
            if self.tool != "select": self.set_tool("select")
            self.arm(picked[0])

    def arm(self, kind):
        self.placing = kind
        if kind is None: self.tree.selection_remove(self.tree.selection())
        self._restore_cursor(); self.say()

    # ---- library -----------------------------------------------------

    def _load_library(self):
        if os.path.exists(LIBRARY_PATH):
            try: self.library.load(LIBRARY_PATH)
            except Exception as exc: self.say(f"Could not read components.json: {exc}")
        self.refresh_palette()

    def _save_library(self):
        try: self.library.save(LIBRARY_PATH)
        except OSError as exc: self.say(f"Could not save components.json: {exc}")

    def create_gate(self):
        d = ComponentDialog(self, list(self.library.categories()), self.theme)
        if not d.result: return
        name, category = d.result
        try: self.library.define(name, category, self.circuit, self.layout)
        except ValueError as exc: messagebox.showerror("Create Gate", str(exc)); return
        self._save_library(); self.refresh_palette()
        self.say(f"'{name.strip()}' added to the picker", ok=True)

    def rotate_selected(self):
        nodes = [self.circuit.nodes[i] for i in self.selected_nodes if i in self.circuit.nodes]
        if not nodes: return
        self._begin_history()
        for node in nodes:
            x, y = self.layout[node.id]; old_w, old_h = node_size(node)
            node.orientation = (getattr(node, "orientation", 0) + 90) % 360
            new_w, new_h = node_size(node)
            nx, ny = x + (old_w - new_w) / 2, y + (old_h - new_h) / 2
            self.layout[node.id] = list(self._snap(nx, ny)) if self.snap_enabled else [nx, ny]
        self.wire_paths.clear()
        if hasattr(self, "_route_cache"): self._route_cache.clear()
        self._commit_history(); self.redraw()
        self.say(f"Rotated {len(nodes)} component(s) 90° clockwise.", ok=True)

    def _rotate_one(self, node):
        self._clear_selection(); self.selected_nodes.add(node.id)
        self.rotate_selected()

    def manage_gates(self):
        if not self.library.defs:
            messagebox.showinfo("Manage Custom Gates", "No saved custom gates to manage.", parent=self)
            return
        win = tk.Toplevel(self); win.title("Manage Custom Gates")
        win.transient(self); win.resizable(False, False); win.configure(bg=self.theme["panel_bg"])
        t = self.theme
        left = tk.Frame(win, bg=t["panel_bg"]); left.pack(side="left", padx=12, pady=12)
        right = tk.Frame(win, bg=t["panel_bg"]); right.pack(side="left", padx=(0, 12), pady=12)
        tk.Label(left, text="Saved gates", bg=t["panel_bg"], fg=t["text"]).pack(anchor="w")
        lb = tk.Listbox(left, width=24, height=10, exportselection=False,
                        bg=t["entry_bg"], fg=t["text"], selectbackground=t["tree_sel"])
        lb.pack()
        tk.Label(right, text="Name", bg=t["panel_bg"], fg=t["text"]).pack(anchor="w")
        name_var = tk.StringVar(); name_entry = tk.Entry(right, textvariable=name_var, width=25)
        name_entry.pack(anchor="w", pady=(2, 8))
        tk.Label(right, text="Category", bg=t["panel_bg"], fg=t["text"]).pack(anchor="w")
        cat_var = tk.StringVar(); cat_entry = tk.Entry(right, textvariable=cat_var, width=25)
        cat_entry.pack(anchor="w", pady=(2, 8))
        names = []
        def refresh(selected=None):
            nonlocal names
            names = sorted(self.library.defs, key=str.casefold)
            lb.delete(0, "end")
            for name in names: lb.insert("end", name)
            if selected in names:
                idx = names.index(selected); lb.selection_set(idx); lb.activate(idx); load()
        def current():
            sel = lb.curselection()
            return names[sel[0]] if sel else None
        def load(_event=None):
            key = current()
            if key:
                name_var.set(key); cat_var.set(self.library.defs[key].get("category", "Custom"))
        def save_edit():
            old = current()
            if not old: return
            new = name_var.get().strip(); category = cat_var.get().strip() or "Custom"
            if not new:
                messagebox.showerror("Manage Custom Gates", "Name cannot be empty.", parent=win); return
            if new.casefold() != old.casefold() and (new.casefold() in {k.casefold() for k in self.library.defs} or
                    new.upper() in __import__("logic").NODE_TYPES):
                messagebox.showerror("Manage Custom Gates", "That component name is already in use.", parent=win); return
            definition = self.library.defs.pop(old)
            definition["name"] = new; definition["category"] = category
            self.library.defs[new] = definition
            for node in self.circuit.nodes.values():
                if isinstance(node, CustomGate) and node.kind == old:
                    node.kind = new
                    node.sub, _ = Circuit.from_dict(definition["circuit"], self.library)
                    node.in_nodes = [node.sub.nodes[i] for i in definition["input_ids"]]
                    node.out_nodes = [node.sub.nodes[i] for i in definition["output_ids"]]
                    node.input_names = [n.name for n in node.in_nodes]
                    node.output_names = [n.name for n in node.out_nodes]
            self._save_library(); self.refresh_palette(); self.redraw(); refresh(new)
            self.say(f"Updated custom gate '{new}'.", ok=True)
        def delete_gate():
            key = current()
            if not key: return
            instances = [n for n in self.circuit.nodes.values() if isinstance(n, CustomGate) and n.kind == key]
            msg = f"Delete '{key}' from components.json?"
            if instances: msg += f"\n\nAlso remove {len(instances)} instance(s) from this board?"
            if not messagebox.askyesno("Delete Custom Gate", msg, parent=win): return
            for node in instances:
                self.circuit.remove(node); self.layout.pop(node.id, None)
            del self.library.defs[key]
            self._save_library(); self.refresh_palette(); self._clear_selection(); self.redraw(); refresh()
            self.say(f"Deleted custom gate '{key}'.", ok=True)
        lb.bind("<<ListboxSelect>>", load)
        buttons = tk.Frame(right, bg=t["panel_bg"]); buttons.pack(anchor="w", pady=8)
        tk.Button(buttons, text="Save Changes", command=save_edit).pack(side="left", padx=(0, 4))
        tk.Button(buttons, text="Delete", command=delete_gate).pack(side="left", padx=4)
        tk.Button(right, text="Close", command=win.destroy).pack(anchor="e")
        refresh(names[0] if names else None); win.grab_set()
        _center(win, self)

    def clear_board(self):
        if not (self.circuit.nodes or self.strokes or self.comments): return
        if not messagebox.askokcancel("Clear Board", "Remove everything from the board?"): return
        self._stop_sim()
        self._begin_history()
        self.circuit = Circuit(self.library); self.layout = {}; self.wire_paths = {}
        self.strokes = []; self.comments = []; self.probes = []; self.junctions = []
        self._comment_boxes = {}; self.wire_draft = None; self.drag = None
        self._eraser_pos = None; self._clear_selection(); self.arm(None)
        self._trace = None
        self.sim_cycle_count = 0; self._update_cycle_label()
        self._commit_history(); self.redraw()

    # ---- info windows ------------------------------------------------

    def show_key_list(self):
        t = self.theme
        w = tk.Toplevel(self); w.title("Keyboard Shortcuts"); w.transient(self)
        w.resizable(False, False); w.configure(bg=t["panel_bg"])
        outer = tk.Frame(w, bg=t["panel_bg"], padx=18, pady=14); outer.pack(fill="both", expand=True)
        tk.Label(outer, text="Keyboard Shortcuts", font=("Helvetica", 14, "bold"),
                 bg=t["panel_bg"], fg=t["text"]).pack(anchor="w", pady=(0, 10))
        shortcuts = [
            ("1", "AND gate"), ("2", "OR gate"), ("3", "NOT gate"), ("4", "NAND gate"),
            ("5", "NOR gate"), ("6", "XOR gate"), ("7", "XNOR gate"), ("8", "Switch input"),
            ("9", "Button input"), ("0", "Lamp output"), ("Shift + 0", "7-Segment display"),
            ("Delete / Backspace", "Delete selected items or wires"), ("Ctrl + A", "Select all"),
            ("F2", "Rename selected component"), ("R", "Rotate selected component 90° clockwise"),
            ("Ctrl + Z / Ctrl + Y", "Undo / Redo"),
            ("Ctrl + C / Ctrl + V", "Copy / Paste selection"),
            ("P", "Toggle a probe on the selected wire"),
            ("Ctrl + click wire", "Start a branch from an existing wire"),
            ("Esc", "Cancel placement / clear selection"),
            ("Space + drag", "Pan the worktable"), ("Mouse wheel", "Zoom in / out"),
        ]
        table = tk.Frame(outer, bg=t["panel_bg"]); table.pack(fill="x")
        for i, (k, d) in enumerate(shortcuts):
            bg = t["table_odd"] if i % 2 else t["panel_bg"]
            tk.Label(table, text=k, width=20, anchor="w", padx=8, pady=4, bg=bg, fg=t["text"],
                     font=("Helvetica", 9, "bold")).grid(row=i, column=0, sticky="ew")
            tk.Label(table, text=d, anchor="w", padx=8, pady=4, bg=bg, fg=t["text"]
                     ).grid(row=i, column=1, sticky="ew")
        table.grid_columnconfigure(1, weight=1)
        tk.Button(outer, text="Close", command=w.destroy, relief="flat", padx=16, pady=5,
                  bg=t["btn_bg"], fg=t["text"], activebackground=t["btn_active"],
                  activeforeground=t["text"]).pack(anchor="e", pady=(12, 0))
        w.bind("<Escape>", lambda _e: w.destroy()); w.bind("<Return>", lambda _e: w.destroy())
        w.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - w.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - w.winfo_height()) // 2
        w.geometry(f"+{max(0, x)}+{max(0, y)}")

    def show_templates(self):
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="AND Gate Demonstration", command=lambda: self.load_template("and"))
        menu.add_command(label="Half Adder", command=lambda: self.load_template("half_adder"))
        menu.add_command(label="Full Adder", command=lambda: self.load_template("full_adder"))
        menu.add_separator()
        menu.add_command(label="D Flip-Flop Toggle (\u00f72)", command=lambda: self.load_template("dff_toggle"))
        menu.add_command(label="4-Bit Ripple Counter (JK FF)", command=lambda: self.load_template("ripple_counter"))
        menu.add_command(label="4-Stage Buffer Pipeline", command=lambda: self.load_template("buffer_pipeline"))
        menu.add_command(label="7-Segment Counter (0\u20139)", command=lambda: self.load_template("bcd_7seg"))
        try: menu.tk_popup(self.winfo_pointerx(), self.winfo_pointery())
        finally: menu.grab_release()

    def load_template(self, template):
        if (self.circuit.nodes or self.strokes or self.comments) and not messagebox.askokcancel(
                "Load Template", "Replace the current board with this template?"): return
        circuit, layout = Circuit(self.library), {}

        def add(kind, x, y):
            node = circuit.add(kind); w, h = node_size(node)
            sx = round((x - w / 2) / GRID_SIZE) * GRID_SIZE
            sy = round((y - h / 2) / GRID_SIZE) * GRID_SIZE
            layout[node.id] = [sx, sy]; return node

        try:
            if template == "and":
                a, b = add("SWITCH", 100, 100), add("SWITCH", 100, 220)
                g, o = add("AND", 300, 160), add("LAMP", 500, 160)
                circuit.connect(a, g, 0); circuit.connect(b, g, 1); circuit.connect(g, o, 0)
            elif template == "half_adder":
                a, b = add("SWITCH", 100, 120), add("SWITCH", 100, 240)
                blk = add("HALF ADDER", 330, 180)
                s, c = add("LAMP", 590, 140), add("LAMP", 590, 260)
                circuit.connect(a, blk, 0); circuit.connect(b, blk, 1)
                circuit.connect(blk, s, 0, 0); circuit.connect(blk, c, 0, 1)
            elif template == "full_adder":
                a, b, ci = add("SWITCH", 100, 80), add("SWITCH", 100, 180), add("SWITCH", 100, 280)
                blk = add("FULL ADDER", 350, 180)
                s, c = add("LAMP", 650, 140), add("LAMP", 650, 260)
                circuit.connect(a, blk, 0); circuit.connect(b, blk, 1); circuit.connect(ci, blk, 2)
                circuit.connect(blk, s, 0, 0); circuit.connect(blk, c, 0, 1)
            elif template == "dff_toggle":
                clk = add("CLOCK", 120, 200)
                clk.set_frequency(1.0)
                ff = add("D FF", 340, 180)
                lamp = add("LAMP", 540, 180)
                circuit.connect(clk, ff, 1, 0)   # CLK
                circuit.connect(ff, ff, 0, 1)    # ~Q -> D
                circuit.connect(ff, lamp, 0, 0)  # Q -> LAMP
            elif template == "ripple_counter":
                clk = add("CLOCK", 100, 220)
                clk.set_frequency(2.0)
                en = add("SWITCH", 100, 120)
                en.name = "EN"; en.state = True
                ffs = [add("JK FF", 280 + i * 180, 200) for i in range(4)]
                lamps = [add("LAMP", 280 + i * 180, 80) for i in range(4)]
                for i, ff in enumerate(ffs):
                    ff.name = f"B{i}"
                    circuit.connect(en, ff, 0, 0)     # J = 1
                    circuit.connect(en, ff, 2, 0)     # K = 1
                    circuit.connect(clk if i == 0 else ffs[i - 1], ff, 1, 0 if i == 0 else 1)  # ripple on ~Q rising edge
                    circuit.connect(ff, lamps[i], 0, 0)
                circuit.reset_state()
            elif template == "buffer_pipeline":
                gen = add("SIGNAL GEN", 120, 180)
                gen.set_config("1000", 1.0, True)
                bufs = [add("BUFFER", 290 + i * 150, 180) for i in range(4)]
                lamps = [add("LAMP", 290 + i * 150, 80) for i in range(4)]
                prev = gen
                for i, buf in enumerate(bufs):
                    buf.name = f"REG{i + 1}"
                    circuit.connect(prev, buf, 0, 0)
                    circuit.connect(buf, lamps[i], 0, 0)
                    prev = buf
            elif template == "bcd_7seg":
                # --- 1. Mod-10 BCD counter (0..9 -> 0) ---
                one = add("SWITCH", 100, 140); one.name = "+1"; one.state = True
                clk = add("CLOCK", 100, 260); clk.set_frequency(1.0)
                fa = add("FULL ADDER", 280, 260)
                circuit.set_bits(fa, 4); fa.name = "INC"
                reg = add("REGISTER", 480, 260)
                circuit.set_bits(reg, 4); reg.name = "BCD"
                # Reposition after resizing to 4-bit
                for nd, (cx, cy) in ((fa, (280, 280)), (reg, (480, 280))):
                    w, h = node_size(nd)
                    layout[nd.id] = [round((cx - w / 2) / GRID_SIZE) * GRID_SIZE,
                                     round((cy - h / 2) / GRID_SIZE) * GRID_SIZE]
                rst10 = add("AND", 480, 480); rst10.name = "RST10"
                q_lamps = [add("LAMP", 240 + i * 80, 80) for i in range(4)]
                for i, l in enumerate(q_lamps): l.name = f"Q{i}"

                circuit.connect(one, fa, 0, 0)          # A0 = 1 (+1)
                for i in range(4):
                    circuit.connect(reg, fa, 4 + i, i)  # B_i = Q_i
                    circuit.connect(fa, reg, i, i)      # D_i = S_i
                    circuit.connect(reg, q_lamps[i], 0, i)
                circuit.connect(clk, reg, 4, 0)         # CLK
                circuit.connect(reg, rst10, 0, 3)       # Q3 (8)
                circuit.connect(reg, rst10, 1, 1)       # Q1 (2) -> 1010 resets to 0000
                circuit.connect(rst10, reg, 5, 0)       # async RST

                # --- 2. BCD -> 7-Segment Decoder (D=Q3, C=Q2, B=Q1, A=Q0) ---
                def bcd_not(name, bit, x, y):
                    g = add("NOT", x, y); g.name = name
                    circuit.connect(reg, g, 0, bit)
                    return g

                def bcd_gate(kind, name, src_a, pin_a, src_b, pin_b, x, y):
                    g = add(kind, x, y); g.name = name
                    circuit.connect(src_a, g, 0, pin_a)
                    circuit.connect(src_b, g, 1, pin_b)
                    return g

                nA = bcd_not("nA", 0, 680, 60)
                nB = bcd_not("nB", 1, 680, 150)
                nC = bcd_not("nC", 2, 680, 240)

                xnor_ca = bcd_gate("XNOR", "C=A", reg, 2, reg, 0, 860, 60)
                xnor_ba = bcd_gate("XNOR", "B=A", reg, 1, reg, 0, 860, 150)
                nC_nA = bcd_gate("AND", "nCnA", nC, 0, nA, 0, 860, 240)
                nC_B = bcd_gate("AND", "nCB", nC, 0, reg, 1, 860, 330)
                B_nA = bcd_gate("AND", "BnA", reg, 1, nA, 0, 860, 420)
                nB_nA = bcd_gate("AND", "nBnA", nB, 0, nA, 0, 860, 510)
                C_nB = bcd_gate("AND", "CnB", reg, 2, nB, 0, 860, 600)
                C_nA = bcd_gate("AND", "CnA", reg, 2, nA, 0, 860, 690)

                # Segment A = D + B + XNOR(C, A)
                a1 = bcd_gate("OR", "a1", reg, 3, reg, 1, 1060, 60)
                seg_a = bcd_gate("OR", "segA", a1, 0, xnor_ca, 0, 1220, 60)
                # Segment B = nC + XNOR(B, A)
                seg_b = bcd_gate("OR", "segB", nC, 0, xnor_ba, 0, 1220, 150)
                # Segment C = C + nB + A
                c1 = bcd_gate("OR", "c1", reg, 2, nB, 0, 1060, 240)
                seg_c = bcd_gate("OR", "segC", c1, 0, reg, 0, 1220, 240)
                # Segment D = D + nC_nA + nC_B + B_nA + (C_nB & A)
                d_cba = bcd_gate("AND", "CnBA", C_nB, 0, reg, 0, 1060, 330)
                d1 = bcd_gate("OR", "d1", reg, 3, nC_nA, 0, 1060, 420)
                d2 = bcd_gate("OR", "d2", nC_B, 0, B_nA, 0, 1060, 510)
                d3 = bcd_gate("OR", "d3", d1, 0, d2, 0, 1220, 420)
                seg_d = bcd_gate("OR", "segD", d3, 0, d_cba, 0, 1380, 330)
                # Segment E = nC_nA + B_nA
                seg_e = bcd_gate("OR", "segE", nC_nA, 0, B_nA, 0, 1220, 510)
                # Segment F = D + nB_nA + C_nB + C_nA
                f1 = bcd_gate("OR", "f1", reg, 3, nB_nA, 0, 1060, 600)
                f2 = bcd_gate("OR", "f2", C_nB, 0, C_nA, 0, 1060, 690)
                seg_f = bcd_gate("OR", "segF", f1, 0, f2, 0, 1220, 600)
                # Segment G = D + nC_B + C_nB + C_nA
                g1 = bcd_gate("OR", "g1", reg, 3, nC_B, 0, 1060, 780)
                seg_g = bcd_gate("OR", "segG", g1, 0, f2, 0, 1220, 720)

                disp = add("7-SEGMENT", 1560, 360); disp.name = "DIGIT"
                for slot, sg in enumerate((seg_a, seg_b, seg_c, seg_d, seg_e, seg_f, seg_g)):
                    circuit.connect(sg, disp, slot, 0)
                circuit.reset_state()
        except (KeyError, ValueError, IndexError) as exc:
            messagebox.showerror("Template", f"Could not build template:\n{exc}"); return

        self._begin_history()
        prev = self._current_snapshot(); prev_undo = list(self._undo_stack)
        self._load(circuit, layout, None)
        if template == "bcd_7seg":
            self.comments = [
                {"id": 1, "x": 40, "y": 16, "text": "Mod-10 BCD Counter (0\u20139 \u2192 0)\nClick Run to cycle!"},
                {"id": 2, "x": 630, "y": 16, "text": "BCD to 7-Segment Decoder (built-in gates)"},
            ]
            self._next_comment_id = 3
            self.zoom = 0.62; self.pan_x = 12; self.pan_y = 12
            self._update_zoom_label(); self.redraw()
        self._undo_stack = prev_undo + [prev]; self._redo_stack.clear()
        self._saved_snapshot = None
        if template in ("dff_toggle", "ripple_counter", "buffer_pipeline", "bcd_7seg"):
            self.say("Template loaded — click Run or Step to animate", ok=True)
        else:
            self.say("Template loaded — save it as a project when ready", ok=True)

    def show_truth_table(self):
        try: inputs, outputs, rows = self.circuit.truth_table(self.layout)
        except ValueError as exc: messagebox.showinfo("Truth Table", str(exc)); return
        TruthTableWindow(self, inputs, outputs, rows, self.theme)

    # ---- file / history ----------------------------------------------

    def new_file(self):
        if (self.circuit.nodes or self.strokes or self.comments) and not messagebox.askokcancel(
                "New File", "Discard the current circuit?"): return
        self._load(Circuit(self.library), {}, None)

    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("Circuit files", "*.json"),
                                                      ("All files", "*.*")])
        if not path: return
        try:
            with open(path) as f: data = json.load(f)
            circuit, layout = Circuit.from_dict(data, self.library)
        except Exception as exc:
            messagebox.showerror("Open File", f"Could not open file:\n{exc}"); return
        self._save_library(); self.refresh_palette()
        wire_paths = {}
        for key, pts in data.get("wire_paths", {}).items():
            d, s = key.split(":"); wire_paths[(int(d), int(s))] = pts
        self._load(circuit, layout, path, wire_paths=wire_paths,
                   strokes=data.get("strokes", []), comments=data.get("comments", []))
        self.probes = [dict(x) for x in data.get("probes", [])]
        self.junctions = [list(x) for x in data.get("junctions", [])]
        self._saved_snapshot = self._current_snapshot(); self.redraw()

    def _begin_history(self):
        if self._history_before is None: self._history_before = self._current_snapshot()

    def _commit_history(self):
        before, self._history_before = self._history_before, None
        if before is None: return
        after = self._current_snapshot()
        if before != after:
            self._undo_stack.append(before)
            if len(self._undo_stack) > 100: self._undo_stack.pop(0)
            self._redo_stack.clear()

    def _restore_history(self, snapshot):
        data = json.loads(snapshot)
        circuit, layout = Circuit.from_dict(data, self.library)
        self.circuit, self.layout = circuit, layout
        self.wire_paths = {}
        for key, pts in data.get("wire_paths", {}).items():
            d, s = key.split(":"); self.wire_paths[(int(d), int(s))] = pts
        self.strokes = [dict(x) for x in data.get("strokes", [])]
        self.comments = [dict(x) for x in data.get("comments", [])]
        self.probes = [dict(x) for x in data.get("probes", [])]
        self.junctions = [list(x) for x in data.get("junctions", [])]
        self._next_comment_id = max((c["id"] for c in self.comments), default=0) + 1
        self._comment_boxes = {}; self._clear_selection(); self._trace = None
        self.wire_draft = None; self.drag = None; self._history_before = None
        self.redraw(); self._update_title()

    def undo(self, _event=None):
        if self._typing_in_input() or not self._undo_stack: return "break"
        self._redo_stack.append(self._current_snapshot())
        self._restore_history(self._undo_stack.pop()); self.say("Undo", ok=True); return "break"

    def redo(self, _event=None):
        if self._typing_in_input() or not self._redo_stack: return "break"
        self._undo_stack.append(self._current_snapshot())
        self._restore_history(self._redo_stack.pop()); self.say("Redo", ok=True); return "break"

    # ---- clipboard ---------------------------------------------------

    def copy_selection(self, _event=None):
        if self._typing_in_input(): return
        ids = set(self.selected_nodes)
        for dst_id, slot in self.selected_wires:
            dst = self.circuit.nodes.get(dst_id)
            if dst and 0 <= slot < len(dst.inputs) and dst.inputs[slot]:
                ids.add(dst_id); ids.add(dst.inputs[slot].id)
        if not ids and not self.selected_comments and not self.selected_strokes:
            self.say("Select components or annotations to copy"); return "break"
        data = self.circuit.to_dict(self.layout, include_library=True)
        copied_nodes = [dict(n) for n in data["nodes"] if n["id"] in ids]
        for e in copied_nodes:
            e["inputs"] = [r if r and r[0] in ids else None for r in e["inputs"]]
        node_ids = {n["id"] for n in copied_nodes}
        self._clipboard = {
            "nodes": copied_nodes, "components": data.get("components", {}),
            "wire_paths": {f"{d}:{s}": pts for (d, s), pts in self.wire_paths.items()
                           if d in node_ids and self.circuit.nodes[d].inputs[s]
                           and self.circuit.nodes[d].inputs[s].id in node_ids},
            "comments": [dict(c) for c in self.comments if c["id"] in self.selected_comments],
            "strokes": [dict(st) for st in self.strokes if id(st) in self.selected_strokes],
            "probes": [dict(p) for p in self.probes if p["dst_id"] in node_ids
                       and self.circuit.nodes[p["dst_id"]].inputs[p["slot"]]
                       and self.circuit.nodes[p["dst_id"]].inputs[p["slot"]].id in node_ids],
        }
        self.say(f"Copied {len(copied_nodes) + len(self._clipboard['comments']) + len(self._clipboard['strokes'])} item(s)",
                 ok=True)
        return "break"

    def paste_selection(self, _event=None):
        if self._typing_in_input() or not self._clipboard: return "break"
        self._begin_history(); clip = self._clipboard; offset = 40; id_map = {}; new_nodes = []
        for e in clip["nodes"]:
            node = self.circuit.add(e["kind"])
            if "bits" in e and isinstance(node, ParametricGate): self.circuit.set_bits(node, e["bits"])
            if isinstance(node, Switch): node.state = bool(e.get("state", False))
            if isinstance(node, ClockGate):
                if "frequency" in e: node.set_frequency(e["frequency"])
                node.state = bool(e.get("state", False))
            elif isinstance(node, SignalGenGate):
                node.set_config(e.get("pattern", node.pattern), e.get("frequency", node.frequency),
                                e.get("loop", node.loop))
                node.index = max(0, min(int(e.get("index", 0)), len(node.pattern) - 1))
                node.done = bool(e.get("done", False))
                node.state = bool(e.get("state", node.pattern[node.index] == "1"))
            elif isinstance(node, BufferGate) and isinstance(e.get("state"), list):
                saved = [bool(v) for v in e["state"]]
                node.state = [saved[i] if i < len(saved) else False for i in range(node.bits)]
            elif isinstance(node, RegisterGate):
                if isinstance(e.get("state"), list):
                    saved = [bool(v) for v in e["state"]]
                    node.state = [saved[i] if i < len(saved) else False for i in range(node.bits)]
                node.prev_clk = bool(e.get("prev_clk", False))
            elif isinstance(node, _FlipFlop):
                node.q = bool(e.get("q", False))
                node.q_bar = bool(e.get("q_bar", not node.q))
                node.prev_clk = bool(e.get("prev_clk", False))
            id_map[e["id"]] = node.id
            self.layout[node.id] = [e["x"] + offset, e["y"] + offset]; new_nodes.append(node)
        for e in clip["nodes"]:
            dst = self.circuit.nodes[id_map[e["id"]]]
            for slot, ref in enumerate(e["inputs"]):
                if ref and ref[0] in id_map:
                    self.circuit.connect(self.circuit.nodes[id_map[ref[0]]], dst, slot, ref[1])
        for key, pts in clip.get("wire_paths", {}).items():
            od, os_ = map(int, key.split(":"))
            if od in id_map:
                self.wire_paths[(id_map[od], os_)] = [[x + offset, y + offset] for x, y in pts]
        for p in clip.get("probes", []):
            if p["dst_id"] in id_map:
                self.probes.append({"dst_id": id_map[p["dst_id"]], "slot": p["slot"]})
        self._clear_selection(); self.selected_nodes.update(n.id for n in new_nodes)
        for c in clip.get("comments", []):
            item = dict(c, id=self._next_comment_id, x=c["x"] + offset, y=c["y"] + offset)
            self._next_comment_id += 1; self.comments.append(item)
            self.selected_comments.add(item["id"])
        for st in clip.get("strokes", []):
            item = dict(st, points=[[x + offset, y + offset] for x, y in st["points"]])
            self.strokes.append(item); self.selected_strokes.add(id(item))
        self._commit_history(); self.redraw(); self.say("Pasted selection", ok=True); return "break"

    # ---- probes ------------------------------------------------------

    def _probe_wire(self, key):
        self.selected_wires.clear(); self.selected_wires.add(key)
        return self.toggle_signal_probe()

    def toggle_signal_probe(self, _event=None):
        if self._typing_in_input(): return
        if len(self.selected_wires) != 1:
            self.say("Select one wire, then press P to add or remove its probe"); return "break"
        key = next(iter(self.selected_wires)); self._begin_history()
        existing = next((p for p in self.probes if (p["dst_id"], p["slot"]) == key), None)
        if existing: self.probes.remove(existing); self.say("Signal probe removed", ok=True)
        else: self.probes.append({"dst_id": key[0], "slot": key[1]})
        self._commit_history(); self.redraw(); return "break"

    # ---- persistence -------------------------------------------------

    def _document_data(self):
        data = self.circuit.to_dict(self.layout, include_library=True)
        if self.wire_paths:
            data["wire_paths"] = {f"{d}:{s}": pts for (d, s), pts in self.wire_paths.items() if pts}
        if self.strokes:    data["strokes"] = self.strokes
        if self.comments:   data["comments"] = self.comments
        if self.probes:     data["probes"] = self.probes
        if self.junctions:  data["junctions"] = self.junctions
        return data

    def _current_snapshot(self):
        return json.dumps(self._document_data(), sort_keys=True, separators=(",", ":"))

    def is_unsaved(self):
        return self._saved_snapshot is None or self._current_snapshot() != self._saved_snapshot

    def save_file(self):
        path = self.path or filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Circuit files", "*.json")])
        if not path: return False
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._document_data(), f, indent=2)
        except OSError as exc:
            messagebox.showerror("Save File", f"Could not save file:\n{exc}"); return False
        self.path = path; self._saved_snapshot = self._current_snapshot()
        self._update_title(); self.say(""); return True

    def on_close(self):
        if self.is_unsaved():
            choice = messagebox.askyesnocancel("Unsaved Project",
                                               "This project has unsaved changes.\n\nSave before closing?")
            if choice is None: return
            if choice and not self.save_file(): return
        self._stop_sim()
        self.destroy()

    def _load(self, circuit, layout, path, wire_paths=None, strokes=None, comments=None):
        self._stop_sim()
        self.circuit, self.layout, self.path = circuit, layout, path
        self.wire_paths = dict(wire_paths or {})
        self.strokes = [dict(s) for s in (strokes or [])]
        self.comments = [dict(c) for c in (comments or [])]
        self.probes = []; self.junctions = []
        self.sim_cycle_count = 0; self._update_cycle_label()
        self._next_comment_id = max((c["id"] for c in self.comments), default=0) + 1
        self._comment_boxes = {}; self.wire_draft = None; self.drag = None
        self._eraser_pos = None; self._clear_selection(); self.reset_view(); self.arm(None)
        self._trace = None
        self._update_title(); self._saved_snapshot = self._current_snapshot()
        self._undo_stack.clear(); self._redo_stack.clear(); self._history_before = None
        self.redraw()

    # ---- hit testing -------------------------------------------------

    def node_at(self, wx, wy):
        for node in reversed(list(self.circuit.nodes.values())):
            nx, ny = self.layout[node.id]; x0, y0, x1, y1 = node_box(node)
            if nx + x0 <= wx <= nx + x1 and ny + y0 <= wy <= ny + y1: return node
        return None

    def node_label_at(self, wx, wy):
        for node in reversed(list(self.circuit.nodes.values())):
            nx, ny = self.layout[node.id]; w, _ = node_size(node)
            ly = ny + label_y(node); cx = nx + w / 2
            if cx - 42 <= wx <= cx + 42 and ly - 10 <= wy <= ly + 10: return node
        return None

    def port_at(self, wx, wy):
        hit = PORT_HIT / min(self.zoom, 1.5)
        for node in reversed(list(self.circuit.nodes.values())):
            pos = self.layout[node.id]
            for pin in range(node.n_outputs):
                px, py = output_port(node, pos, pin)
                if abs(px - wx) <= hit and abs(py - wy) <= hit: return ("out", node, pin)
            for slot in range(len(node.inputs)):
                px, py = input_port(node, pos, slot)
                if abs(px - wx) <= hit and abs(py - wy) <= hit: return ("in", node, slot)
        return None

    @_cached_frame
    def wire_at(self, wx, wy, tol=8):
        wtol = tol / self.zoom
        for dst in reversed(list(self.circuit.nodes.values())):
            for slot, src in enumerate(dst.inputs):
                if not src: continue
                pts = self._wire_points(dst, slot)
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    if _point_to_segment_dist(wx, wy, ax, ay, bx, by) <= wtol:
                        return (dst, slot)
        return None

    def comment_at(self, wx, wy):
        for c in reversed(self.comments):
            box = self._comment_boxes.get(c["id"])
            if box and box[0] <= wx <= box[2] and box[1] <= wy <= box[3]: return c
        return None

    def stroke_at(self, wx, wy, tol=8):
        wtol = tol / self.zoom
        for idx in range(len(self.strokes) - 1, -1, -1):
            pts = self.strokes[idx]["points"]
            if len(pts) == 1:
                if math.hypot(wx - pts[0][0], wy - pts[0][1]) <= wtol: return idx
                continue
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                if _point_to_segment_dist(wx, wy, ax, ay, bx, by) <= wtol: return idx
        return None

    # ---- selection & eraser helpers ----------------------------------

    def _node_rect(self, node):
        nx, ny = self.layout[node.id]; x0, y0, x1, y1 = node_box(node)
        return (nx + x0, ny + y0, nx + x1, ny + y1)

    @_cached_frame
    def _items_in_box(self, x0, y0, x1, y1):
        rect = (x0, y0, x1, y1)
        nodes = {n.id for n in self.circuit.nodes.values()
                 if _rects_intersect(self._node_rect(n), rect)}
        wires = set()
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src and _polyline_intersects_rect(self._wire_points(dst, slot), rect):
                    wires.add((dst.id, slot))
        comments = {c["id"] for c in self.comments
                    if (box := self._comment_boxes.get(c["id"])) and _rects_intersect(box, rect)}
        strokes = {id(s) for s in self.strokes
                   if _polyline_intersects_rect(s["points"], rect)}
        return nodes, wires, comments, strokes

    def _announce_selection(self):
        parts = []
        for label, n in (("part", len(self.selected_nodes)), ("link", len(self.selected_wires)),
                         ("comment", len(self.selected_comments)), ("stroke", len(self.selected_strokes))):
            if n: parts.append(f"{n} {label}{'s' if n != 1 else ''}")
        if parts: self.say(f"Selected {', '.join(parts)} — drag to move or press Delete", ok=True)
        else: self.say("")

    def _start_select_box(self, wx, wy, additive):
        if not additive: self._clear_selection()
        self.drag = {"mode": "select_box", "start": (wx, wy), "end": (wx, wy),
                     "press_pos": (wx, wy), "moved": False, "additive": additive,
                     "base_nodes": set(self.selected_nodes),
                     "base_wires": set(self.selected_wires),
                     "base_comments": set(self.selected_comments),
                     "base_strokes": set(self.selected_strokes)}

    def _start_move_group(self, wx, wy, anchor_pos, anchor_node=None):
        init_nodes = {nid: list(self.layout[nid]) for nid in self.selected_nodes if nid in self.layout}
        init_comments = {c["id"]: (c["x"], c["y"]) for c in self.comments
                         if c["id"] in self.selected_comments}
        init_strokes = {id(s): [list(p) for p in s["points"]] for s in self.strokes
                        if id(s) in self.selected_strokes}
        init_wire_paths = {}
        for (dst_id, slot), pts in self.wire_paths.items():
            if dst_id in self.selected_nodes and pts:
                dst = self.circuit.nodes.get(dst_id)
                if dst and 0 <= slot < len(dst.inputs):
                    src = dst.inputs[slot]
                    if src and src.id in self.selected_nodes:
                        init_wire_paths[(dst_id, slot)] = [list(p) for p in pts]
        self.drag = {"mode": "move_group", "moved": False, "press_pos": (wx, wy),
                     "dx": wx - anchor_pos[0], "dy": wy - anchor_pos[1],
                     "anchor_pos": tuple(anchor_pos), "anchor_node": anchor_node,
                     "init_nodes": init_nodes, "init_comments": init_comments,
                     "init_strokes": init_strokes, "init_wire_paths": init_wire_paths}

    def _apply_group_move(self, d, wx, wy):
        if d["init_nodes"] or d["init_comments"]:
            tx, ty = self._snap(wx - d["dx"], wy - d["dy"])
        else:
            tx, ty = wx - d["dx"], wy - d["dy"]
        mdx = tx - d["anchor_pos"][0]; mdy = ty - d["anchor_pos"][1]
        for nid, (ix, iy) in d["init_nodes"].items():
            self.layout[nid] = [ix + mdx, iy + mdy]
        for c in self.comments:
            if c["id"] in d["init_comments"]:
                ix, iy = d["init_comments"][c["id"]]; c["x"], c["y"] = ix + mdx, iy + mdy
        for s in self.strokes:
            if id(s) in d["init_strokes"]:
                s["points"] = [[px + mdx, py + mdy] for px, py in d["init_strokes"][id(s)]]
        for key, pts in d["init_wire_paths"].items():
            self.wire_paths[key] = [[px + mdx, py + mdy] for px, py in pts]

    def _remove_node_no_redraw(self, node):
        self.circuit.remove(node); self.layout.pop(node.id, None)
        self.probes = [p for p in self.probes if p["dst_id"] != node.id]
        for key in [k for k in self.wire_paths if k[0] == node.id]:
            del self.wire_paths[key]
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src is None: self.wire_paths.pop((dst.id, slot), None)
        self.selected_nodes.discard(node.id)
        for key in [k for k in self.selected_wires if k[0] == node.id]:
            self.selected_wires.discard(key)

    def _delete_selection(self):
        if not self._has_selection(): return
        own = self._history_before is None; self._begin_history()
        nodes_to_del = [self.circuit.nodes[nid] for nid in list(self.selected_nodes)
                        if nid in self.circuit.nodes]
        wires_to_del = list(self.selected_wires)
        comment_ids = set(self.selected_comments); stroke_ids = set(self.selected_strokes)
        for dst_id, slot in wires_to_del:
            dst = self.circuit.nodes.get(dst_id)
            if dst and 0 <= slot < len(dst.inputs) and dst.inputs[slot]:
                self.circuit.disconnect(dst, slot)
            self.wire_paths.pop((dst_id, slot), None)
        for node in nodes_to_del: self._remove_node_no_redraw(node)
        if comment_ids: self.comments = [c for c in self.comments if c["id"] not in comment_ids]
        if stroke_ids: self.strokes = [s for s in self.strokes if id(s) not in stroke_ids]
        self._clear_selection(); self.say("Selection deleted", ok=True)
        if own: self._commit_history()
        self.redraw()

    def _eraser_target(self, wx, wy):
        idx = self.stroke_at(wx, wy, tol=ERASER_RADIUS)
        if idx is not None: return ("stroke", idx)
        c = self.comment_at(wx, wy)
        if c: return ("comment", c)
        node = self.node_at(wx, wy)
        if node: return ("node", node)
        hit = self.wire_at(wx, wy, tol=ERASER_RADIUS)
        if hit: return ("wire", (hit[0].id, hit[1]))
        port = self.port_at(wx, wy)
        if port and port[0] == "in" and port[1].inputs[port[2]]:
            return ("wire", (port[1].id, port[2]))
        return None

    def _erase_at_point(self, wx, wy):
        target = self._eraser_target(wx, wy)
        if not target: return 0
        kind, obj = target
        if kind == "stroke":
            s = self.strokes.pop(obj); self.selected_strokes.discard(id(s))
        elif kind == "comment":
            self.comments.remove(obj); self.selected_comments.discard(obj["id"])
        elif kind == "node":
            self._remove_node_no_redraw(obj)
        elif kind == "wire":
            self._delete_wire(obj[0], obj[1], redraw=False)
        return 1

    def _erase_along_segment(self, a, b):
        wtol = ERASER_RADIUS / self.zoom; erased = 0
        kept = []
        for s in self.strokes:
            pts = s["points"]
            hit = (_point_to_segment_dist(pts[0][0], pts[0][1], a[0], a[1], b[0], b[1]) <= wtol
                   if len(pts) == 1
                   else any(_segments_within(a, b, p0, p1, wtol) for p0, p1 in zip(pts, pts[1:])))
            if hit: self.selected_strokes.discard(id(s)); erased += 1
            else: kept.append(s)
        self.strokes = kept
        kept_comments = []
        for c in self.comments:
            box = self._comment_boxes.get(c["id"])
            if box and _segment_intersects_rect(a[0], a[1], b[0], b[1], *box):
                self.selected_comments.discard(c["id"]); erased += 1
            else: kept_comments.append(c)
        self.comments = kept_comments
        for node in list(self.circuit.nodes.values()):
            if _segment_intersects_rect(a[0], a[1], b[0], b[1], *self._node_rect(node)):
                self._remove_node_no_redraw(node); erased += 1
        for dst in list(self.circuit.nodes.values()):
            for slot, src in enumerate(dst.inputs):
                if not src: continue
                pts = self._wire_points(dst, slot)
                if any(_segments_within(a, b, p0, p1, wtol) for p0, p1 in zip(pts, pts[1:])):
                    self.circuit.disconnect(dst, slot)
                    self.wire_paths.pop((dst.id, slot), None)
                    self.probes = [p for p in self.probes
                                   if (p["dst_id"], p["slot"]) != (dst.id, slot)]
                    self.selected_wires.discard((dst.id, slot)); erased += 1
        return erased

    # ---- rename / set_bits / comments --------------------------------

    def rename(self, node):
        new = simpledialog.askstring("Rename", "New name:", initialvalue=node.name, parent=self)
        if not new: return
        try: self._begin_history(); self.circuit.rename(node, new); self._commit_history()
        except ValueError as exc: self.say(str(exc))
        self.redraw()

    def set_bits(self, node):
        d = BitsDialog(self, node, self.theme)
        if d.result is None: return
        self._begin_history()
        try: self.circuit.set_bits(node, d.result)
        except ValueError as exc: messagebox.showerror("Set Bits", str(exc))
        self._commit_history(); self.redraw()

    def _add_comment(self, wx, wy):
        d = CommentDialog(self, self.theme, "New Comment", "")
        if not d.result: return
        self._begin_history()
        self.comments.append({"id": self._next_comment_id, "x": wx, "y": wy, "text": d.result})
        self._next_comment_id += 1
        self._commit_history(); self.redraw()

    def _edit_comment(self, comment):
        d = CommentDialog(self, self.theme, "Edit Comment", comment["text"])
        if d.result is None: return
        self._begin_history(); comment["text"] = d.result
        self._commit_history(); self.redraw()

    def _delete_stroke(self, stroke):
        self._begin_history()
        if stroke in self.strokes:
            self.strokes.remove(stroke); self.selected_strokes.discard(id(stroke))
        self._commit_history(); self.redraw()

    def _clear_strokes(self):
        self._begin_history(); self.strokes.clear(); self.selected_strokes.clear()
        self._commit_history(); self.redraw()

    # ---- routing -----------------------------------------------------

    def _waypoints_on_frame(self, wps):
        """Drop waypoints that sit on/inside any node body (they hug the frame)."""
        rects, _ = self._obstacles()
        clean = []
        for wp in wps:
            x, y = wp
            if any(x0 - 0.5 <= x <= x1 + 0.5 and y0 - 0.5 <= y <= y1 + 0.5
                   for x0, y0, x1, y1 in rects):
                continue
            clean.append([x, y])
        return clean

    def _fallback_route(self, s, t, obstacles):
        """Pick the least-colliding orthogonal route when A* can't find one."""
        mx = round(((s[0] + t[0]) / 2) / GRID_SIZE) * GRID_SIZE
        my = round(((s[1] + t[1]) / 2) / GRID_SIZE) * GRID_SIZE
        cands = [
            [s, [t[0], s[1]], t],
            [s, [s[0], t[1]], t],
            [s, [mx, s[1]], [mx, t[1]], t],
            [s, [s[0], my], [t[0], my], t],
        ]
        best, best_score = None, None
        for c in cands:
            c = _simplify_orth(c)
            score = 0
            for (ax, ay), (bx, by) in zip(c, c[1:]):
                for (x0, y0, x1, y1) in obstacles:
                    if _segment_intersects_rect(ax, ay, bx, by, x0, y0, x1, y1):
                        score += 1000
            score += max(0, len(c) - 2)
            if best_score is None or score < best_score:
                best_score, best = score, c
        return best or [s, t]

    def _auto_route(self, a, b):
        """Route output port `a` to input port `b` with one-cell clearance."""
        obstacles, ob_key = self._obstacles()

        # Leave/enter each port perpendicular to the part, one grid cell out.
        a_stub = [a[0] + GRID_SIZE, a[1]]
        b_stub = [b[0] - GRID_SIZE, b[1]]

        key = (tuple(round(v, 2) for v in a), tuple(round(v, 2) for v in b), ob_key)
        cached = self._route_cache.get(key)
        if cached is not None:
            return [list(pt) for pt in cached]

        routed = _astar_orth_route(a_stub, b_stub, obstacles)
        if not routed:
            routed = self._fallback_route(a_stub, b_stub, obstacles)
        full = _simplify_orth([list(a)] + [list(p) for p in routed] + [list(b)])

        if len(self._route_cache) >= 2048:
            self._route_cache.clear()
        self._route_cache[key] = tuple(tuple(pt) for pt in full)
        return full

    @contextlib.contextmanager
    def _frame_cache(self):
        """Compute obstacles and wire paths once while no geometry changes."""
        if self._frame is not None:
            yield
            return
        self._frame = {"obstacles": None, "wires": {}}
        try:
            yield
        finally:
            self._frame = None

    def _obstacles(self):
        """(node rects, hashable key for the route cache)."""
        if self._frame and self._frame["obstacles"]:
            return self._frame["obstacles"]
        rects = [self._node_rect(n) for n in self.circuit.nodes.values()
                 if n.id in self.layout]
        result = rects, tuple(sorted(tuple(round(v, 2) for v in r) for r in rects))
        if self._frame is not None:
            self._frame["obstacles"] = result
        return result

    def _wire_points(self, dst, slot):
        if self._frame is None:
            return self._compute_wire_points(dst, slot)
        wires, key = self._frame["wires"], (dst.id, slot)
        if key not in wires:
            wires[key] = self._compute_wire_points(dst, slot)
        return wires[key]

    def _compute_wire_points(self, dst, slot):
        src = dst.inputs[slot]
        if not src:
            return []
        pin = dst.input_pins[slot]
        a = output_port(src, self.layout[src.id], pin)
        b = input_port(dst, self.layout[dst.id], slot)
        waypoints = self.wire_paths.get((dst.id, slot))
        if waypoints:
            clean = self._waypoints_on_frame(waypoints)
            if not clean:
                return self._auto_route(a, b)
            a_stub = [a[0] + GRID_SIZE, a[1]]
            b_stub = [b[0] - GRID_SIZE, b[1]]
            poly = _orth_polyline(a_stub, clean, b_stub, snap=self.snap_enabled)
            return _simplify_orth([list(a)] + poly + [list(b)])
        return self._auto_route(a, b)

    def _finish_wire(self, src, pin, dst, slot, full_path, branch=None):
        try:
            self.circuit.connect(src, dst, slot, pin)
        except ValueError as exc:
            self.say(str(exc))
            return
        self.circuit.settle()
        if len(full_path) <= 2:
            pin = dst.input_pins[slot]
            s0 = output_port(src, self.layout[src.id], pin)
            s1 = input_port(dst, self.layout[dst.id], slot)
            full_path = self._auto_route(s0, s1)
        else:
            interior = self._waypoints_on_frame(full_path[1:-1])
            if interior:
                a, b = full_path[0], full_path[-1]
                a_stub = [a[0] + GRID_SIZE, a[1]]
                b_stub = [b[0] - GRID_SIZE, b[1]]
                poly = _orth_polyline(a_stub, interior, b_stub, snap=self.snap_enabled)
                full_path = _simplify_orth([list(a)] + poly + [list(b)])
            else:
                pin = dst.input_pins[slot]
                s0 = output_port(src, self.layout[src.id], pin)
                s1 = input_port(dst, self.layout[dst.id], slot)
                full_path = self._auto_route(s0, s1)
        simplified = _simplify_orth(full_path)
        self.wire_paths[(dst.id, slot)] = simplified[1:-1] if len(simplified) > 2 else []
        if branch is not None and branch not in self.junctions:
            self.junctions.append(list(branch))
        self._clear_selection()

    def _delete_wire(self, dst_id, slot, redraw=True):
        own = self._history_before is None; self._begin_history()
        dst = self.circuit.nodes.get(dst_id)
        if dst and 0 <= slot < len(dst.inputs): self.circuit.disconnect(dst, slot)
        self.wire_paths.pop((dst_id, slot), None)
        self.probes = [p for p in self.probes if (p["dst_id"], p["slot"]) != (dst_id, slot)]
        self.selected_wires.discard((dst_id, slot))
        if own: self._commit_history()
        if redraw: self.say("Link deleted", ok=True); self.redraw()

    # ---- mouse press / motion / release ------------------------------

    def on_hover(self, e):
        if self.tool == "omni_eraser" and not self.drag and not self._pan_drag:
            self._eraser_pos = self.s2w(e.x, e.y); self._request_redraw(); return
        if not self.wire_draft: return
        wx, wy = self.s2w(e.x, e.y)
        self.wire_draft["pos"] = self._wire_cursor(wx, wy); self._request_redraw()

    def on_press(self, e):
        if self.tool == "pan" or self._space_down: self.on_pan_press(e); return
        self._begin_history()
        wx, wy = self.s2w(e.x, e.y); shift = bool(e.state & 0x0001)

        if self.tool == "pen":
            _, color = PEN_COLORS[self.pen_color_idx]
            self.drag = {"mode": "pen", "points": [[wx, wy]], "color": color}; return
        if self.tool == "text": self._add_comment(wx, wy); return
        if self.tool == "omni_eraser":
            self.drag = {"mode": "eraser", "last": (wx, wy)}
            self._erase_at_point(wx, wy); self.redraw(); return
        if self.tool == "trace":
            self._handle_trace_click(wx, wy); return

        # --- input tool: operate input components without selecting/moving them ---
        if self.tool == "input":
            node = self.node_at(wx, wy) or self.node_label_at(wx, wy)
            if isinstance(node, ButtonSwitch):
                node.state = True
                self.circuit.settle()
                self.drag = {"mode": "button", "node": node}
                self.redraw(); return
            if isinstance(node, Switch):
                node.toggle(); self.circuit.settle(); self._commit_history(); self.redraw(); return
            if isinstance(node, ClockGate):
                node.toggle(); self.circuit.settle(); self.redraw(); return
            if isinstance(node, SignalGenGate):
                node.step(); self.circuit.settle(); self.redraw(); return
            self.say("Input: click a switch, button, clock, or signal generator")
            return

        # --- select tool ---
        if self.placing:
            self._place_at(wx, wy); return

        if self.wire_draft:
            port = self.port_at(wx, wy)
            if port and port[0] == "in":
                src, pin = self.wire_draft["src"], self.wire_draft["pin"]
                cursor = self._wire_cursor(wx, wy)
                full = list(self.wire_draft["points"]) + [cursor]
                self._finish_wire(src, pin, port[1], port[2], full,
                                  branch=self.wire_draft.get("branch"))
                self.wire_draft = None; self._commit_history(); self.redraw(); return
            self.wire_draft["points"].append(self._wire_cursor(wx, wy))
            self.redraw(); return

        port = self.port_at(wx, wy)
        if port and port[0] == "out":
            self.wire_draft = {"src": port[1], "pin": port[2],
                               "points": [output_port(port[1], self.layout[port[1].id], port[2])],
                               "pos": None, "press": (wx, wy)}
            self.redraw(); return
        if port and port[0] == "in" and port[1].inputs[port[2]]:
            dst, slot = port[1], port[2]
            src, pin = dst.inputs[slot], dst.input_pins[slot]
            self.circuit.disconnect(dst, slot)
            self.wire_paths.pop((dst.id, slot), None)
            self.probes = [p for p in self.probes if (p["dst_id"], p["slot"]) != (dst.id, slot)]
            self.wire_draft = {"src": src, "pin": pin,
                               "points": [output_port(src, self.layout[src.id], pin)],
                               "pos": None, "press": (wx, wy)}
            self.redraw(); return

        node = self.node_at(wx, wy) or self.node_label_at(wx, wy)
        if node:
            if shift:
                (self.selected_nodes.discard(node.id) if node.id in self.selected_nodes
                 else self.selected_nodes.add(node.id))
            elif node.id not in self.selected_nodes:
                self._clear_selection(); self.selected_nodes.add(node.id)
            self._start_move_group(wx, wy, self.layout[node.id], node)
            self._announce_selection(); self.redraw(); return

        c = self.comment_at(wx, wy)
        if c:
            if shift:
                (self.selected_comments.discard(c["id"]) if c["id"] in self.selected_comments
                 else self.selected_comments.add(c["id"]))
            elif c["id"] not in self.selected_comments:
                self._clear_selection(); self.selected_comments.add(c["id"])
            self._start_move_group(wx, wy, (c["x"], c["y"]))
            self._announce_selection(); self.redraw(); return

        idx = self.stroke_at(wx, wy)
        if idx is not None:
            st = self.strokes[idx]
            if shift:
                (self.selected_strokes.discard(id(st)) if id(st) in self.selected_strokes
                 else self.selected_strokes.add(id(st)))
            elif id(st) not in self.selected_strokes:
                self._clear_selection(); self.selected_strokes.add(id(st))
            self._start_move_group(wx, wy, st["points"][0])
            self._announce_selection(); self.redraw(); return

        hit = self.wire_at(wx, wy)
        if hit:
            key = (hit[0].id, hit[1])
            if shift:
                (self.selected_wires.discard(key) if key in self.selected_wires
                 else self.selected_wires.add(key))
            elif key not in self.selected_wires:
                self._clear_selection(); self.selected_wires.add(key)
            self._announce_selection(); self.redraw(); return

        self._start_select_box(wx, wy, shift); self.redraw()

    def _place_at(self, wx, wy):
        kind = self.placing
        if not kind: return
        node = self.circuit.add(kind)
        w, h = node_size(node)
        sx, sy = self._snap(wx - w / 2, wy - h / 2)
        self.layout[node.id] = [sx, sy]
        self._clear_selection(); self.selected_nodes.add(node.id)
        self.arm(None); self._commit_history(); self.redraw()

    def on_motion(self, e):
        if self._pan_drag: self.on_pan_motion(e); return
        wx, wy = self.s2w(e.x, e.y); d = self.drag
        if d:
            m = d["mode"]
            if m == "pen":
                d["points"].append([wx, wy]); self._request_redraw(); return
            if m == "move_group":
                d["moved"] = True; self._apply_group_move(d, wx, wy); self._request_redraw(); return
            if m == "select_box":
                d["end"] = (wx, wy); d["moved"] = True; self._request_redraw(); return
            if m == "eraser":
                self._erase_along_segment(d["last"], (wx, wy)); d["last"] = (wx, wy)
                self._request_redraw(); return
            if m == "button": return
        if self.wire_draft: return
        if self.tool == "omni_eraser":
            self._eraser_pos = (wx, wy); self._request_redraw()

    def on_release(self, e):
        if self._pan_drag: self.on_pan_release(e); return
        wx, wy = self.s2w(e.x, e.y)
        if self.wire_draft and self.wire_draft.get("press") is not None:
            port = self.port_at(wx, wy)
            if port and port[0] == "in":
                src, pin = self.wire_draft["src"], self.wire_draft["pin"]
                cursor = self._wire_cursor(wx, wy)
                full = list(self.wire_draft["points"]) + [cursor]
                self._finish_wire(src, pin, port[1], port[2], full,
                                  branch=self.wire_draft.get("branch"))
                self.wire_draft = None; self._commit_history(); self.redraw(); return
            px, py = self.wire_draft["press"]
            if math.hypot(wx - px, wy - py) > 15 / self.zoom:
                self.wire_draft = None; self._commit_history(); self.redraw(); return
            self.wire_draft["press"] = None

        d = self.drag
        if not d: return
        m = d["mode"]
        if m == "button":
            d["node"].state = False; self.circuit.settle(); self.drag = None; self._commit_history(); self.redraw(); return
        if m == "pen":
            if len(d["points"]) > 1:
                self.strokes.append({"points": d["points"], "color": d["color"]})
            self.drag = None; self._commit_history(); self.redraw(); return
        if m == "select_box":
            x0, y0 = d["start"]; x1, y1 = d["end"]
            rect = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            nodes, wires, comments, strokes = self._items_in_box(*rect)
            if d["additive"]:
                self.selected_nodes = d["base_nodes"] | nodes
                self.selected_wires = d["base_wires"] | wires
                self.selected_comments = d["base_comments"] | comments
                self.selected_strokes = d["base_strokes"] | strokes
            else:
                self.selected_nodes, self.selected_wires = nodes, wires
                self.selected_comments, self.selected_strokes = comments, strokes
            self.drag = None; self._announce_selection(); self.redraw(); return
        if m == "move_group":
            self.drag = None; self._commit_history(); self.redraw(); return
        if m == "eraser":
            self.drag = None; self._commit_history(); self.redraw(); return
        self.drag = None; self._commit_history(); self.redraw()

    def on_double_click(self, e):
        if self._typing_in_input(): return
        wx, wy = self.s2w(e.x, e.y)
        node = self.node_at(wx, wy) or self.node_label_at(wx, wy)
        if node:
            if isinstance(node, (ClockGate, SignalGenGate)):
                self.configure_node(node)
            else:
                self.rename(node)
            return
        c = self.comment_at(wx, wy)
        if c: self._edit_comment(c)

    def on_right_click(self, e):
        if self.placing or self.wire_draft:
            self.arm(None); self.wire_draft = None; self.redraw(); return
        self._show_context_menu(*self.s2w(e.x, e.y), e.x_root, e.y_root)

    def _show_context_menu(self, wx, wy, x_root, y_root):
        menu = tk.Menu(self, tearoff=False)
        node = self.node_at(wx, wy) or self.node_label_at(wx, wy)
        if node:
            self._clear_selection(); self.selected_nodes.add(node.id)
            menu.add_command(label="Rotate 90° clockwise", command=lambda: self._rotate_one(node))
            menu.add_command(label="Rename", command=lambda: self.rename(node))
            if isinstance(node, ClockGate):
                menu.add_command(label=f"Set Frequency ({_fmt_hz(node.frequency)})...",
                                 command=lambda: self.configure_node(node))
                menu.add_command(label="Toggle Output",
                                 command=lambda: (node.toggle(), self.circuit.settle(), self.redraw()))
            elif isinstance(node, SignalGenGate):
                menu.add_command(label=f"Configure Signal ({_fmt_hz(node.frequency)})...",
                                 command=lambda: self.configure_node(node))
                menu.add_command(label="Step Next Bit",
                                 command=lambda: (node.step(), self.circuit.settle(), self.redraw()))
                menu.add_command(label="Reset Pattern",
                                 command=lambda: (node.reset(), self.circuit.settle(), self.redraw()))
            if isinstance(node, ParametricGate):
                menu.add_command(label=f"Set Bits ({node.bits}-bit)...",
                                 command=lambda: self.set_bits(node))
            if isinstance(node, (BufferGate, RegisterGate, _FlipFlop)):
                menu.add_command(label="Reset State",
                                 command=lambda: (node.reset(), self.circuit.settle(), self.redraw()))
            menu.add_separator()
            menu.add_command(label="Delete", command=self._delete_selection)
        else:
            c = self.comment_at(wx, wy)
            if c:
                self._clear_selection(); self.selected_comments.add(c["id"])
                menu.add_command(label="Edit", command=lambda: self._edit_comment(c))
                menu.add_command(label="Delete", command=self._delete_selection)
            else:
                idx = self.stroke_at(wx, wy)
                if idx is not None:
                    st = self.strokes[idx]
                    menu.add_command(label="Delete Stroke", command=lambda: self._delete_stroke(st))
                    menu.add_command(label="Clear All Strokes", command=self._clear_strokes)
                else:
                    hit = self.wire_at(wx, wy)
                    if hit:
                        dst, slot = hit; key = (dst.id, slot)
                        has = any((p["dst_id"], p["slot"]) == key for p in self.probes)
                        menu.add_command(label="Delete Link",
                                         command=lambda: self._delete_wire(dst.id, slot))
                        menu.add_command(label="Remove Probe" if has else "Add Probe",
                                         command=lambda: self._probe_wire(key))
                    else:
                        menu.add_command(label="Paste", command=self.paste_selection,
                                         state="normal" if self._clipboard else "disabled")
                        menu.add_command(label="Select All", command=self._on_select_all)
        if menu.index("end") is not None:
            try: menu.tk_popup(x_root, y_root)
            finally: menu.grab_release()
        self.redraw()

    def _clear_selection(self):
        self.selected_nodes.clear(); self.selected_wires.clear()
        self.selected_comments.clear(); self.selected_strokes.clear()

    def _has_selection(self):
        return bool(self.selected_nodes or self.selected_wires
                    or self.selected_comments or self.selected_strokes)

    # ---- drawing -----------------------------------------------------

    def _request_redraw(self):
        """Merge bursts of mouse events into one redraw."""
        if not self._redraw_pending:
            self._redraw_pending = True
            self.after_idle(self._run_pending_redraw)

    def _run_pending_redraw(self):
        self._redraw_pending = False
        self.redraw()

    @_cached_frame
    def redraw(self):
        c = self.canvas
        c.delete("all")
        self._draw_grid()
        for s in self.strokes: self._draw_stroke(s)
        # Render the in-progress pen stroke as it is being drawn, rather than
        # waiting until mouse release to add it to the saved stroke list.
        if self.drag and self.drag.get("mode") == "pen":
            self._draw_stroke(self.drag)
        values = self.circuit.evaluate_all()
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src:
                    self._draw_wire(dst, slot, (dst.id, slot) in self.selected_wires, values)
        for jx, jy in self.junctions: self._draw_junction(jx, jy)
        for comment in self.comments:
            self._draw_comment(comment, comment["id"] in self.selected_comments)
        for node in self.circuit.nodes.values():
            if node.id not in self.layout: continue
            self._draw_node(node, node.id in self.selected_nodes, values)
        for probe in self.probes: self._draw_probe(probe, values)
        if self.wire_draft: self._draw_wire_draft()
        if self.drag and self.drag.get("mode") == "select_box": self._draw_select_box(self.drag)
        if self._eraser_pos: self._draw_eraser_cursor()

    def _draw_grid(self):
        c = self.canvas; t = self.theme
        w, h = c.winfo_width(), c.winfo_height()
        if w <= 1 or h <= 1: return
        wx0, wy0 = self.s2w(0, 0); wx1, wy1 = self.s2w(w, h)
        x = math.floor(wx0 / GRID_SIZE) * GRID_SIZE
        while x <= wx1:
            sx, _ = self.w2s(x, 0); c.create_line(sx, 0, sx, h, fill=t["grid"], width=1); x += GRID_SIZE
        y = math.floor(wy0 / GRID_SIZE) * GRID_SIZE
        while y <= wy1:
            _, sy = self.w2s(0, y); c.create_line(0, sy, w, sy, fill=t["grid"], width=1); y += GRID_SIZE

    def _draw_stroke(self, stroke):
        if not stroke["points"]: return
        color = stroke.get("color") or self.theme["ink"]
        screen = [self.w2s(x, y) for x, y in stroke["points"]]
        if len(screen) == 1:
            x, y = screen[0]; r = self._lw(2)
            self.canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline=color)
            return
        flat = [c for pt in screen for c in pt]
        self.canvas.create_line(*flat, fill=color, width=self._lw(2), capstyle="round", joinstyle="round")

    def _draw_wire(self, dst, slot, selected, values):
        src = dst.inputs[slot]
        if not src: return
        pts = self._wire_points(dst, slot)
        if len(pts) < 2: return
        pin = dst.input_pins[slot]
        on = src.id in values and values[src.id][pin]
        t = self.theme
        key = (dst.id, slot)
        tr = self._trace
        if tr is not None:
            if key in tr["net"]:
                color, width = t["trace_net"], self._lw(4)
            elif key in tr["up_wires"]:
                color, width = t["trace_up"], self._lw(3)
            elif key in tr["down_wires"]:
                color, width = t["trace_down"], self._lw(3)
            else:
                color, width = t["wire_dim"], self._lw(1)
        else:
            color = t["wire_sel"] if selected else (t["wire_on"] if on else t["wire_off"])
            width = self._lw(3 if selected else 2)
        screen = [self.w2s(x, y) for x, y in pts]
        for a, b in zip(screen, screen[1:]):
            self.canvas.create_line(a[0], a[1], b[0], b[1], fill=color, width=width, capstyle="round")

    def _draw_junction(self, x, y):
        cx, cy = self.w2s(x, y); r = max(2, 4 * self.zoom)
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                fill=self.theme["wire_on"], outline=self.theme["wire_on"])

    def _draw_comment(self, comment, selected):
        t = self.theme
        sx, sy = self.w2s(comment["x"], comment["y"])
        text = comment["text"] or "(empty)"
        tid = self.canvas.create_text(sx + 8, sy + 6, anchor="nw", text=text,
                                      fill=t["comment_text"], font=self._font(10))
        bbox = self.canvas.bbox(tid)
        if not bbox: return
        x0, y0, x1, y1 = bbox
        bg = self.canvas.create_rectangle(x0 - 8, y0 - 6, x1 + 8, y1 + 6, fill=t["comment_bg"],
                                          outline=t["wire_sel"] if selected else t["comment_border"])
        self.canvas.tag_lower(bg, tid)
        wx0, wy0 = self.s2w(x0 - 8, y0 - 6); wx1, wy1 = self.s2w(x1 + 8, y1 + 6)
        self._comment_boxes[comment["id"]] = (wx0, wy0, wx1, wy1)

    def _draw_probe(self, probe, values):
        dst = self.circuit.nodes.get(probe["dst_id"])
        if not dst or not (0 <= probe["slot"] < len(dst.inputs)): return
        src = dst.inputs[probe["slot"]]
        if not src: return
        pin = dst.input_pins[probe["slot"]]
        on = src.id in values and values[src.id][pin]
        pts = self._wire_points(dst, probe["slot"])
        if len(pts) < 2: return
        total = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        if total == 0: return
        half, acc = total / 2, 0
        for a, b in zip(pts, pts[1:]):
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            if acc + seg >= half:
                t_ = (half - acc) / seg if seg else 0
                mid = (a[0] + t_ * (b[0] - a[0]), a[1] + t_ * (b[1] - a[1])); break
            acc += seg
        else:
            mid = pts[-1]
        cx, cy = self.w2s(*mid); r = 10 * self.zoom
        t = self.theme
        fill = t["wire_on"] if on else t["wire_off"]
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=t["bg"],
                                outline=fill, width=self._lw(2))
        self.canvas.create_text(cx, cy, text="1" if on else "0", fill=fill,
                                font=self._font(9, "bold"))

    def _draw_wire_draft(self):
        d = self.wire_draft
        src, pin = d["src"], d["pin"]
        start = output_port(src, self.layout[src.id], pin)
        cursor = d["pos"] if d.get("pos") else start
        waypoints = self._waypoints_on_frame(d["points"][1:])
        a_stub = [start[0] + GRID_SIZE, start[1]]
        poly = _orth_polyline(a_stub, waypoints, cursor, snap=self.snap_enabled)
        pts = _simplify_orth([list(start)] + poly)
        screen = [self.w2s(x, y) for x, y in pts]
        for a, b in zip(screen, screen[1:]):
            self.canvas.create_line(a[0], a[1], b[0], b[1], fill=self.theme["wire_draft"],
                                    width=self._lw(2), dash=(4, 3))
        for wp in waypoints:
            sx, sy = self.w2s(wp[0], wp[1])
            r = max(2, 4 * self.zoom)
            self.canvas.create_oval(sx - r, sy - r, sx + r, sy + r,
                                    fill=self.theme["wire_draft"], outline="")

    def _draw_select_box(self, d):
        x0, y0 = self.w2s(*d["start"]); x1, y1 = self.w2s(*d["end"])
        self.canvas.create_rectangle(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1),
                                     outline=self.theme["select_box"], width=self._lw(2), dash=(5, 3))

    def _draw_eraser_cursor(self):
        cx, cy = self.w2s(*self._eraser_pos); r = ERASER_RADIUS * self.zoom
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                outline=self.theme["wire_sel"], width=self._lw(2))

    def _draw_node(self, node, selected, values):
        x, y = self.layout[node.id]
        w, h = base_node_size(node); rw, rh = node_size(node)
        bx, by = x + (rw - w) / 2, y + (rh - h) / 2
        if self._trace is not None:
            tr = self._trace
            t = self.theme
            tc = (t["trace_net"] if node.id in tr["focus_nodes"]
                  else t["trace_up"] if node.id in tr["up_nodes"]
                  else t["trace_down"] if node.id in tr["down_nodes"] else None)
            if tc:
                pad = 5
                sx0, sy0 = self.w2s(x - pad, y - pad)
                sx1, sy1 = self.w2s(x + rw + pad, y + rh + pad)
                self.canvas.create_rectangle(sx0, sy0, sx1, sy1, outline=tc,
                                             width=self._lw(2), dash=(5, 3))
        angle = getattr(node, "orientation", 0) % 360
        # Canvas ids are sequential, so two markers bracket this node's items.
        start = self.canvas.create_line(0, 0, 0, 0) if angle else None
        k = style(node)
        if k == "gate":      self._draw_gate(node, bx, by, selected)
        elif k == "switch":  self._draw_switch(node, bx, by, selected)
        elif k == "button":  self._draw_button(node, bx, by, selected)
        elif k == "clock":   self._draw_clock(node, bx, by, selected)
        elif k == "siggen":  self._draw_siggen(node, bx, by, selected)
        elif k == "lamp":    self._draw_lamp(node, bx, by, selected, values)
        elif k == "sevenseg":self._draw_sevenseg(node, bx, by, selected, values)
        else:                self._draw_ic(node, bx, by, selected, values)
        if angle:
            end = self.canvas.create_line(0, 0, 0, 0)
            cx, cy = self.w2s(x + rw / 2, y + rh / 2)
            for item in range(start + 1, end):
                coords = self.canvas.coords(item); out = []
                for px, py in zip(coords[::2], coords[1::2]):
                    dx, dy = px - cx, py - cy
                    if angle == 90: nx, ny = -dy, dx
                    elif angle == 180: nx, ny = -dx, -dy
                    else: nx, ny = dy, -dx
                    out.extend((cx + nx, cy + ny))
                if out: self.canvas.coords(item, *out)
                if self.canvas.type(item) == "text":
                    self.canvas.itemconfigure(item, angle=(angle + float(self.canvas.itemcget(item, "angle") or 0)) % 360)
            self.canvas.delete(start, end)
        self._draw_pin_dots(node, values)
        self.canvas.create_text(*self.w2s(x + rw / 2, y + rh + 10), text=node.name,
                                fill=self.theme["text"], font=self._font(11), anchor="n")

    def _draw_pin_dots(self, node, values):
        t = self.theme; r = max(2, 3 * self.zoom)
        for slot in range(len(node.inputs)):
            px, py = input_port(node, self.layout[node.id], slot)
            spx, spy = self.w2s(px, py)
            self.canvas.create_oval(spx - r, spy - r, spx + r, spy + r,
                                    fill=t["dot_off"], outline=t["border"], width=self._lw(1))
        for pin in range(node.n_outputs):
            px, py = output_port(node, self.layout[node.id], pin)
            spx, spy = self.w2s(px, py)
            on = node.id in values and values[node.id][pin]
            self.canvas.create_oval(spx - r, spy - r, spx + r, spy + r,
                                    fill=t["wire_on"] if on else t["dot_off"],
                                    outline=t["border"], width=self._lw(1))

    def _flat(self, pts):
        out = []
        for x, y in pts:
            sx, sy = self.w2s(x, y); out.extend((sx, sy))
        return out

    def _draw_gate(self, node, x, y, selected):
        t = self.theme
        lines, body, back, inverted = gate_shapes(node.kind)
        def w(pts): return [(x + _gx(px), y + _gy(py)) for px, py in pts]
        outline = t["wire_sel"] if selected else t["border"]
        self.canvas.create_polygon(self._flat(w(body)), fill=t["gate_fill"],
                                   outline=outline, width=self._lw(2))
        if back:
            self.canvas.create_line(self._flat(w(back)), fill=t["border"], width=self._lw(2))
        for (sx, sy), (ex, ey) in lines[:-1]:
            self.canvas.create_line(*self._flat(w([(sx, sy), (ex, ey)])),
                                    fill=t["border"], width=self._lw(2))
        (sx, sy), (ex, ey) = lines[-1]
        self.canvas.create_line(*self._flat(w([(sx, sy), (ex, ey)])),
                                fill=t["border"], width=self._lw(2))
        if inverted:
            bx, by = self.w2s(x + _gx(BUBBLE[0]), y + _gy(BUBBLE[1]))
            br = BUBBLE[2] * GATE_SCALE_Y * self.zoom
            self.canvas.create_oval(bx - br, by - br, bx + br, by + br,
                                    fill=t["gate_fill"], outline=t["border"], width=self._lw(2))

    def _draw_ic(self, node, x, y, selected, values):
        t = self.theme; w, h = ic_size(node)
        outline = t["wire_sel"] if selected else t["border"]
        fill = t["seq_fill"] if isinstance(node, SequentialGate) else t["custom_fill"]
        self._rect(x, y, w, h, fill, outline)
        self.canvas.create_text(*self.w2s(x + w / 2, y + GRID_SIZE / 2),
                                text=ic_title(node), fill=t["text"],
                                font=self._font(9, "bold"), anchor="center")
        if isinstance(node, BufferGate):
            self.canvas.create_text(*self.w2s(x + w / 2, y + h / 2 + 6),
                                    text="z\u207b\u00b9" if node.bits == 1 else "NEXT",
                                    fill=t["muted"], font=self._font(9, "bold"), anchor="center")
        rows = max(len(node.inputs), node.n_outputs, 1)
        for slot, name in enumerate(node.input_names):
            py = ic_pin_y(len(node.inputs), rows, slot)
            if name == "CLK":
                tri = [(x + 1, y + py - 5), (x + 8, y + py), (x + 1, y + py + 5)]
                self.canvas.create_line(self._flat(tri), fill=t["border"], width=self._lw(1))
                tx = x + 10
            else:
                tx = x + 4
            self.canvas.create_text(*self.w2s(tx, y + py), text=name, fill=t["text"],
                                    font=self._font(8), anchor="w")
        for pin, name in enumerate(node.output_names):
            py = ic_pin_y(node.n_outputs, rows, pin)
            self.canvas.create_text(*self.w2s(x + w - 4, y + py), text=name, fill=t["text"],
                                    font=self._font(8), anchor="e")

    def _draw_clock(self, node, x, y, selected):
        t = self.theme; w, h = base_node_size(node); on = node.state
        self._rect(x, y, w, h, t["switch_on"] if on else t["switch_off"],
                   t["wire_sel"] if selected else t["border"])
        fg = t["switch_text_on"] if on else t["switch_text_off"]
        wave = [(x + 10, y + 18), (x + 16, y + 18), (x + 16, y + 8),
                (x + 28, y + 8), (x + 28, y + 18), (x + 40, y + 18),
                (x + 40, y + 8), (x + 52, y + 8), (x + 52, y + 18), (x + 58, y + 18)]
        self.canvas.create_line(self._flat(wave), fill=fg, width=self._lw(2))
        self.canvas.create_text(*self.w2s(x + w - 11, y + 13), text="1" if on else "0",
                                fill=fg, font=self._font(10, "bold"), anchor="center")
        self.canvas.create_text(*self.w2s(x + w / 2, y + h - 10), text=_fmt_hz(node.frequency),
                                fill=fg, font=self._font(8, "bold"), anchor="center")

    def _draw_siggen(self, node, x, y, selected):
        t = self.theme; w, h = base_node_size(node); on = node.state
        self._rect(x, y, w, h, t["seq_fill"] if on else t["switch_off"],
                   t["wire_sel"] if selected else t["border"])
        header_fg = t["seq_accent"] if on else t["text"]
        mode = "\u21bb" if node.loop else "\u2192"
        self.canvas.create_text(*self.w2s(x + 6, y + 10),
                                text=f"{_fmt_hz(node.frequency)} {mode}",
                                fill=header_fg, font=self._font(8, "bold"), anchor="w")
        self.canvas.create_text(*self.w2s(x + w - 6, y + 10),
                                text="DONE" if node.done else ("1" if on else "0"),
                                fill=t["muted"] if node.done else header_fg,
                                font=self._font(8, "bold"), anchor="e")
        # Draw compact scrolling window of up to 7 bits around current index.
        pat = node.pattern
        n = len(pat)
        win = min(7, n)
        start = max(0, min(node.index - win // 2, n - win))
        cell_w = (w - 12) / win
        for k in range(win):
            idx = start + k
            bit = pat[idx]
            active = (not node.done) and idx == node.index
            cx0 = x + 6 + k * cell_w
            cx = cx0 + cell_w / 2
            if active:
                sx0, sy0 = self.w2s(cx0 + 1, y + 20)
                sx1, sy1 = self.w2s(cx0 + cell_w - 1, y + 35)
                self.canvas.create_rectangle(sx0, sy0, sx1, sy1,
                                             fill=t["switch_on"] if bit == "1" else t["btn_active"],
                                             outline=t["seq_accent"] if bit == "1" else t["border"],
                                             width=self._lw(1))
            self.canvas.create_text(*self.w2s(cx, y + 27.5), text=bit,
                                    fill=t["text"] if active else t["muted"],
                                    font=self._font(8, "bold" if active else ""), anchor="center")

    def _draw_switch(self, node, x, y, selected):
        t = self.theme; w, h = base_node_size(node); on = node.state
        self._rect(x, y, w, h, t["switch_on"] if on else t["switch_off"],
                   t["wire_sel"] if selected else t["border"])
        self.canvas.create_text(*self.w2s(x + w / 2, y + h / 2), text="1" if on else "0",
                                fill=t["switch_text_on"] if on else t["switch_text_off"],
                                font=self._font(14, "bold"))

    def _draw_button(self, node, x, y, selected):
        t = self.theme; w, h = base_node_size(node); on = node.state
        self._rect(x, y, w, h, t["switch_on"] if on else t["switch_off"],
                   t["wire_sel"] if selected else t["border"])
        self.canvas.create_text(*self.w2s(x + w / 2, y + h / 2), text="PUSH",
                                fill=t["switch_text_on"] if on else t["switch_text_off"],
                                font=self._font(10, "bold"))

    def _draw_lamp(self, node, x, y, selected, values):
        t = self.theme; w, h = base_node_size(node)
        on = node.id in values and values[node.id][0]
        cx, cy = self.w2s(x + w / 2, y + h / 2); r = w / 2 * self.zoom
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                fill=t["lamp_on"] if on else t["lamp_off"],
                                outline=t["wire_sel"] if selected else t["border"],
                                width=self._lw(2))

    def _draw_sevenseg(self, node, x, y, selected, values):
        t = self.theme; w, h = base_node_size(node)
        self._rect(x, y, w, h, t["seg_box"], t["wire_sel"] if selected else t["border"])
        sx0, sy0 = x + 20, y + 12
        self._rect(sx0, sy0, 80, 136, t["seg_screen"], t["seg_screen"])
        on_vals = values.get(node.id, [False] * 7)
        for i, (label, pts, _c) in enumerate(SEVENSEG_POLYS):
            on = on_vals[i] if i < len(on_vals) else False
            fill = t["seg_on"] if on else t["seg_off"]
            flat = []
            for px, py in pts:
                sx, sy = self.w2s(sx0 + px, sy0 + py); flat.extend((sx, sy))
            self.canvas.create_polygon(flat, fill=fill, outline=fill)

    def _rect(self, x, y, w, h, fill, outline):
        sx0, sy0 = self.w2s(x, y); sx1, sy1 = self.w2s(x + w, y + h)
        self.canvas.create_rectangle(sx0, sy0, sx1, sy1, fill=fill, outline=outline,
                                     width=self._lw(2))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()