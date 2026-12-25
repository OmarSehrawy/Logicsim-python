"""Mouse input, hit testing and selection on the board."""
import math
import tkinter as tk

from sim import (
    BufferGate,
    ButtonSwitch,
    ClockGate,
    ParametricGate,
    RamGate,
    RegisterGate,
    SignalGenGate,
    Switch,
    _FlipFlop,
)
from .core import (
    ERASER_RADIUS,
    MAX_ZOOM,
    MIN_ZOOM,
    PEN_COLORS,
    PORT_HIT,
    _cached_frame,
    _fmt_hz,
    _point_to_segment_dist,
    _polyline_intersects_rect,
    _rects_intersect,
    _segment_intersects_rect,
    _segments_within,
    input_port,
    label_y,
    node_box,
    node_size,
    output_port,
)
from .dialogs import InfoDialog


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
        if isinstance(node, RamGate):
            words = [f"{w:X}" for w in node.memory]
            for start in range(0, len(words), 16):
                outputs.append((f"mem {start:02X}", " ".join(words[start:start + 16])))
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
