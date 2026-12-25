"""Settings, themes, node shapes and wire-routing maths."""
import functools
import heapq
import math
import os
import sys
import tkinter as tk

from sim import (
    BufferGate,
    ButtonSwitch,
    ClockGate,
    CounterGate,
    CustomGate,
    Lamp,
    ParametricGate,
    RamGate,
    RegisterGate,
    SevenSegDecoder,
    SevenSegEncoder,
    SevenSegment,
    SignalGenGate,
    Switch,
    _FlipFlop,
)


# Project folder (the one holding logic.py, assets/ and components.json).
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return _ROOT


def _resource_path(rel):
    base = getattr(sys, "_MEIPASS", _ROOT)
    return os.path.join(base, rel)


def _load_icon(group, theme, name):
    path = os.path.join("assets", "icons", group, theme, name + ".png")
    return tk.PhotoImage(file=_resource_path(path))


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


def _gx(px): return (px - SVG_IN_X) * GATE_SCALE_X


def _gy(py): return (py - SVG_MID_Y) * GATE_SCALE_Y + 40


def style(node):
    if isinstance(node, ButtonSwitch): return "button"
    if isinstance(node, Switch):       return "switch"
    if isinstance(node, ClockGate):    return "clock"
    if isinstance(node, SignalGenGate): return "siggen"
    if isinstance(node, Lamp):         return "lamp"
    if isinstance(node, SevenSegment): return "sevenseg"
    if isinstance(node, (CustomGate, ParametricGate, _FlipFlop,
                         SevenSegDecoder, SevenSegEncoder)): return "ic"
    return "gate"


def ic_title(node):
    if isinstance(node, BufferGate):
        return f"BUF ({node.bits}-bit)" if node.bits > 1 else "BUFFER"
    if isinstance(node, RamGate):
        return f"RAM {2 ** node.bits}\u00d74"
    if isinstance(node, CounterGate):
        return f"COUNTER ({node.bits}-bit)"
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


@functools.lru_cache(maxsize=None)     # pure; callers must not mutate the result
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


def _blocked_cells(obstacles, grid=GRID_SIZE):
    blocked = set()
    for x0, y0, x1, y1 in obstacles:
        for ix in range(math.floor(x0 / grid), math.ceil(x1 / grid) + 1):
            for iy in range(math.floor(y0 / grid), math.ceil(y1 / grid) + 1):
                blocked.add((ix, iy))
    return blocked


def _astar_orth_route(start, goal, blocked=frozenset(), grid=GRID_SIZE):
    sx, sy = round(start[0] / grid), round(start[1] / grid)
    gx, gy = round(goal[0] / grid), round(goal[1] / grid)
    sc, gc = (sx, sy), (gx, gy)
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
            if (nxt in blocked and nxt != gc and nxt != sc) or not (min_x <= nxt[0] <= max_x) or not (min_y <= nxt[1] <= max_y):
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


def _fmt_hz(freq):
    return f"{freq:g} Hz"


def _cached_frame(method):
    def wrapper(self, *args, **kwargs):
        with self._frame_cache():
            return method(self, *args, **kwargs)
    return wrapper
