"""Everything painted on the board, including wire routing."""
import contextlib
import math

from sim import BufferGate, SequentialGate
from .core import (
    BUBBLE,
    ERASER_RADIUS,
    GATE_SCALE_Y,
    GRID_SIZE,
    SEVENSEG_POLYS,
    _astar_orth_route,
    _blocked_cells,
    _cached_frame,
    _fmt_hz,
    _gx,
    _gy,
    _orth_polyline,
    _rects_intersect,
    _segment_intersects_rect,
    _simplify_orth,
    base_node_size,
    gate_shapes,
    ic_pin_y,
    ic_size,
    ic_title,
    input_port,
    node_size,
    output_port,
    style,
)


class DrawingMixin:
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
        if not self._exporting: self._draw_grid()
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
        if self._exporting:
            return (-math.inf, -math.inf, math.inf, math.inf)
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
        if src.out_width(pin) > 1: width += self._lw(3)      # a bus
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
        self.canvas.create_text(cx, cy, text=f"{int(values[src.id][pin]):X}" if src.id in values else "0", fill=fill,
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
