"""Files, undo/redo, clipboard, autosave and SVG export."""
import json
import os
import tkinter.font as tkfont
from tkinter import filedialog, messagebox
from xml.sax.saxutils import escape

from sim import (
    BufferGate,
    Circuit,
    ClockGate,
    ParametricGate,
    RamGate,
    RegisterGate,
    SignalGenGate,
    Switch,
    _FlipFlop,
)
from .core import LIBRARY_PATH


AUTOSAVE_PATH = os.path.join(os.path.dirname(LIBRARY_PATH), "autosave.json")


AUTOSAVE_MS = 30000


def canvas_to_svg(canvas, background, margin=30):
    """The canvas's current items as SVG text (lines, shapes and text)."""
    def color(value):
        if not value:
            return "none"
        r, g, b = canvas.winfo_rgb(value)
        return f"#{r >> 8:02x}{g >> 8:02x}{b >> 8:02x}"

    def spline(pts, closed):
        """Tk's smooth=True curve: quadratics through the segment midpoints."""
        mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if closed:
            pts = pts + pts[:1]
            start = mid(pts[-2], pts[0])
            d = f"M{start[0]:.1f},{start[1]:.1f}"
            for p, q in zip(pts, pts[1:]):
                m = mid(p, q)
                d += f" Q{p[0]:.1f},{p[1]:.1f} {m[0]:.1f},{m[1]:.1f}"
            return d + " Z"
        d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
        for i in range(1, len(pts) - 1):
            m = mid(pts[i], pts[i + 1]) if i < len(pts) - 2 else pts[-1]
            d += f" Q{pts[i][0]:.1f},{pts[i][1]:.1f} {m[0]:.1f},{m[1]:.1f}"
        return d

    x0, y0, x1, y1 = canvas.bbox("all")
    x0, y0, x1, y1 = x0 - margin, y0 - margin, x1 + margin, y1 + margin
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1 - x0} {y1 - y0}" '
           f'width="{x1 - x0}" height="{y1 - y0}">',
           f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="{color(background)}"/>']
    for item in canvas.find_all():
        kind = canvas.type(item)
        get = lambda option: canvas.itemcget(item, option)
        xy = canvas.coords(item)
        pts = list(zip(xy[::2], xy[1::2]))
        if kind == "line":
            d = spline(pts, False) if get("smooth") not in ("0", "") and len(pts) > 2 else \
                "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            out.append(f'<path d="{d}" fill="none" stroke="{color(get("fill"))}" '
                       f'stroke-width="{get("width")}" stroke-linecap="round"/>')
            continue
        if kind == "text":
            font = tkfont.Font(font=get("font"))
            size = font.actual("size")
            px = -size if size < 0 else size * canvas.winfo_fpixels("1p")
            lines = get("text").split("\n")
            angle = float(get("angle") or 0)
            anchor = get("anchor")
            if angle:
                x, y = xy
                align, top = "middle", y - px * 0.5
                extra = f' transform="rotate({-angle} {x} {y})"'
            else:
                left, top, right, _ = canvas.bbox(item)
                align = ("start" if "w" in anchor and anchor != "center" else
                         "end" if "e" in anchor and anchor != "center" else "middle")
                x = {"start": left + 1, "end": right - 1, "middle": (left + right) / 2}[align]
                extra = ""
            weight = "bold" if font.actual("weight") == "bold" else "normal"
            for i, line in enumerate(lines):
                out.append(f'<text x="{x:.1f}" y="{top + px * (0.95 + 1.2 * i):.1f}" '
                           f'font-family="Helvetica, Arial, sans-serif" font-size="{px:.1f}" '
                           f'font-weight="{weight}" text-anchor="{align}" '
                           f'fill="{color(get("fill"))}"{extra}>{escape(line)}</text>')
            continue
        style = (f'fill="{color(get("fill"))}" stroke="{color(get("outline"))}" '
                 f'stroke-width="{get("width")}"')
        if kind == "rectangle":
            a, b, c, d = xy
            out.append(f'<rect x="{a}" y="{b}" width="{c - a}" height="{d - b}" {style}/>')
        elif kind == "oval":
            a, b, c, d = xy
            out.append(f'<ellipse cx="{(a + c) / 2}" cy="{(b + d) / 2}" rx="{(c - a) / 2}" '
                       f'ry="{(d - b) / 2}" {style}/>')
        elif kind == "polygon":
            d = spline(pts, True) if get("smooth") not in ("0", "") else \
                "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"
            out.append(f'<path d="{d}" {style}/>')
    return "\n".join(out + ["</svg>"])


class DocumentsMixin:
    # ---- export ------------------------------------------------------

    def export_svg(self, path=None):
        if not (self.circuit.nodes or self.strokes or self.comments):
            self.say("Nothing to export yet"); return
        path = path or filedialog.asksaveasfilename(
            defaultextension=".svg", filetypes=[("SVG image", "*.svg")])
        if not path: return
        # draw the whole board at 100%, without grid or selection, then restore
        saved = (self.zoom, self.pan_x, self.pan_y, self.selected_nodes, self.selected_wires,
                 self.selected_comments, self._eraser_pos)
        self.zoom, self.pan_x, self.pan_y, self._eraser_pos = 1.0, 0, 0, None
        self.selected_nodes, self.selected_wires, self.selected_comments = set(), set(), set()
        self._exporting = True
        try:
            self.redraw()
            text = canvas_to_svg(self.canvas, self.theme["bg"])
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            self.say(f"Exported {os.path.basename(path)}", ok=True)
        except OSError as exc:
            messagebox.showerror("Export", f"Could not export:\n{exc}")
        finally:
            self._exporting = False
            (self.zoom, self.pan_x, self.pan_y, self.selected_nodes, self.selected_wires,
             self.selected_comments, self._eraser_pos) = saved
            self.redraw()

    # ---- autosave ----------------------------------------------------

    def autosave(self):
        """Write unsaved work to a recovery file, or remove a stale one."""
        busy = self.drag or self.wire_draft
        has_work = self.circuit.nodes or self.strokes or self.comments
        try:
            if has_work and self.is_unsaved():
                if not busy:
                    with open(AUTOSAVE_PATH + ".tmp", "w", encoding="utf-8") as f:
                        json.dump(self._document_data(), f)
                    os.replace(AUTOSAVE_PATH + ".tmp", AUTOSAVE_PATH)
            else:
                self.discard_autosave()
        except OSError as exc:
            self.say(f"Autosave failed: {exc}")

    def discard_autosave(self):
        try: os.remove(AUTOSAVE_PATH)
        except FileNotFoundError: pass

    def _autosave_tick(self):
        self.autosave()
        self.after(AUTOSAVE_MS, self._autosave_tick)

    def start_autosave(self):
        """Offer to recover leftover work, then start saving periodically."""
        if os.path.exists(AUTOSAVE_PATH):
            if messagebox.askyesno("Recover work", "Unsaved work from your last session "
                                   "was found. Restore it?"):
                try:
                    with open(AUTOSAVE_PATH, encoding="utf-8") as f:
                        self._open_document(json.load(f), None)
                    self._saved_snapshot = None        # still needs a real save
                except Exception as exc:               # keep the file for inspection
                    os.replace(AUTOSAVE_PATH, AUTOSAVE_PATH + ".bad")
                    messagebox.showerror("Recover work", f"Could not restore it:\n{exc}")
            else:
                self.discard_autosave()
        self.after(AUTOSAVE_MS, self._autosave_tick)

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
        self._open_document(data, path, (circuit, layout))

    def _open_document(self, data, path, built=None):
        circuit, layout = built or Circuit.from_dict(data, self.library)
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
                node.state = [saved[i] if i < len(saved) else False for i in range(len(node.state))]
            elif isinstance(node, RegisterGate):
                if isinstance(e.get("state"), list):
                    saved = [bool(v) for v in e["state"]]
                    node.state = [saved[i] if i < len(saved) else False for i in range(len(node.state))]
                if isinstance(node, RamGate) and "memory" in e:
                    node.memory = list(e["memory"])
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
        self.discard_autosave()
        self._update_title(); self.say(""); return True

    def on_close(self):
        if self.is_unsaved():
            choice = messagebox.askyesnocancel("Unsaved Project",
                                               "This project has unsaved changes.\n\nSave before closing?")
            if choice is None: return
            if choice and not self.save_file(): return
        self.discard_autosave()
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
