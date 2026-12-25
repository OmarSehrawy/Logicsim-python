"""The board: drawing, mouse and keyboard input, selection and wiring."""

import contextlib
import math
import tkinter as tk

from logic import (
    BufferGate,
    ButtonSwitch,
    ClockGate,
    ParametricGate,
    RegisterGate,
    SequentialGate,
    SignalGenGate,
    Switch,
    _FlipFlop,
)
from .dialogs import InfoDialog
from .core import (
    BUBBLE,
    ERASER_RADIUS,
    GATE_SCALE_Y,
    GRID_SIZE,
    MAX_ZOOM,
    MIN_ZOOM,
    PEN_COLORS,
    PORT_HIT,
    SEVENSEG_POLYS,
    _astar_orth_route,
    _blocked_cells,
    _cached_frame,
    _fmt_hz,
    _gx,
    _gy,
    _orth_polyline,
    _point_to_segment_dist,
    _polyline_intersects_rect,
    _rects_intersect,
    _segment_intersects_rect,
    _segments_within,
    _simplify_orth,
    base_node_size,
    gate_shapes,
    ic_pin_y,
    ic_size,
    ic_title,
    input_port,
    label_y,
    node_box,
    node_size,
    output_port,
    style,
)


class CanvasMixin:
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

    # ---- routing -----------------------------------------------------

    def _waypoints_on_frame(self, wps):
        """Drop waypoints that sit on/inside any node body (they hug the frame)."""
        rects = self._obstacles()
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
        obstacles = self._obstacles()

        # Leave/enter each port perpendicular to the part, one grid cell out.
        a_stub = [a[0] + GRID_SIZE, a[1]]
        b_stub = [b[0] - GRID_SIZE, b[1]]

        if obstacles != self._route_rects:
            self._route_cache.clear()
            self._route_rects, self._blocked = obstacles, None
        key = (tuple(a), tuple(b))
        cached = self._route_cache.get(key)
        if cached is not None:
            return [list(pt) for pt in cached]

        # While parts are being dragged, draw a cheap preview route (not
        # cached); the full A* route is computed on release.
        if self.drag and self.drag.get("mode") == "move_group" and self.drag["moved"] \
                and self.drag["init_nodes"]:
            preview = self._fallback_route(a_stub, b_stub, obstacles)
            return _simplify_orth([list(a)] + [list(p) for p in preview] + [list(b)])

        if self._blocked is None:
            self._blocked = _blocked_cells(obstacles)
        routed = _astar_orth_route(a_stub, b_stub, self._blocked)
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
        """Node rectangles, computed once per frame."""
        if self._frame and self._frame["obstacles"]:
            return self._frame["obstacles"]
        rects = [self._node_rect(n) for n in self.circuit.nodes.values()
                 if n.id in self.layout]
        if self._frame is not None:
            self._frame["obstacles"] = rects
        return rects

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

    def show_info(self, node):
        values = self.circuit.evaluate_all()

        def names(attr, count, single):
            found = getattr(node, attr, None)
            if found: return list(found)
            if count == 1: return [single]
            return [f"{single} {i + 1}" for i in range(count)]

        inputs = []
        for name, src, pin in zip(names("input_names", len(node.inputs), "IN"),
                                  node.inputs, node.input_pins):
            text = f"{int(values[src.id][pin])}  (from {src.name})" if src else "0  (not connected)"
            inputs.append((name, text))
        outputs = [(name, str(int(values[node.id][i]))) for i, name in
                   enumerate(names("output_names", node.n_outputs, "OUT"))]
        InfoDialog(self, node, inputs, outputs, self.theme)

    def _show_context_menu(self, wx, wy, x_root, y_root):
        menu = tk.Menu(self, tearoff=False)
        node = self.node_at(wx, wy) or self.node_label_at(wx, wy)
        if node:
            self._clear_selection(); self.selected_nodes.add(node.id)
            menu.add_command(label="Info", command=lambda: self.show_info(node))
            menu.add_separator()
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
        view = self._visible_area()
        for dst in self.circuit.nodes.values():
            for slot, src in enumerate(dst.inputs):
                if src and self._wire_visible(dst, slot, view):
                    self._draw_wire(dst, slot, (dst.id, slot) in self.selected_wires, values)
        for jx, jy in self.junctions: self._draw_junction(jx, jy)
        for comment in self.comments:
            self._draw_comment(comment, comment["id"] in self.selected_comments)
        for node in self.circuit.nodes.values():
            if node.id not in self.layout: continue
            x, y = self.layout[node.id]; w, h = node_size(node)
            if not _rects_intersect((x, y, x + w, y + h), view): continue
            self._draw_node(node, node.id in self.selected_nodes, values)
        for probe in self.probes: self._draw_probe(probe, values)
        if self.wire_draft: self._draw_wire_draft()
        if self.drag and self.drag.get("mode") == "select_box": self._draw_select_box(self.drag)
        if self._eraser_pos: self._draw_eraser_cursor()

    def _visible_area(self, margin=200):
        """World rectangle on screen, padded so labels aren't cut off early."""
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w <= 1 or h <= 1:        # not laid out yet: draw everything
            return (-math.inf, -math.inf, math.inf, math.inf)
        x0, y0 = self.s2w(0, 0); x1, y1 = self.s2w(w, h)
        return (x0 - margin, y0 - margin, x1 + margin, y1 + margin)

    def _wire_visible(self, dst, slot, view):
        pts = self._wire_points(dst, slot)
        if not pts: return False
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        return _rects_intersect((min(xs), min(ys), max(xs), max(ys)), view)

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
