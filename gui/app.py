"""The main window, assembled from the mixins."""

import json
import os
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from logic import (
    BufferGate,
    Circuit,
    ClockGate,
    CustomGate,
    Library,
    MAX_FREQ_HZ,
    MIN_FREQ_HZ,
    ParametricGate,
    RegisterGate,
    SignalGenGate,
    Switch,
    _FlipFlop,
)
from .core import (
    GRID_SIZE,
    LIBRARY_PATH,
    PEN_COLORS,
    THEMES,
    _fmt_hz,
    _load_icon,
    _resource_path,
    input_port,
    node_size,
)
from .dialogs import (
    BitsDialog,
    ClockDialog,
    CommentDialog,
    ComponentDialog,
    SignalGenDialog,
    StateDiagramWindow,
    TruthTableWindow,
    _center,
)
from .canvas import CanvasMixin


class App(
    CanvasMixin,
    tk.Tk,
):
    def __init__(self):
        super().__init__()
        self.geometry("1220x740")
        self._set_app_icon()

        self.library = Library()
        self.circuit = Circuit(self.library)
        self.layout = {}
        self.wire_paths = {}
        self._route_cache = {}       # valid for one set of obstacles only
        self._route_rects = None
        self._blocked = None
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
            image = _load_icon("toolbar", icon_theme, key)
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
                          ("Clear Board", self.clear_board), ("Truth Table", self.show_truth_table),
                          ("State Diagram", self.show_state_diagram)):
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
            image = _load_icon("tool", "light", key)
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
                image = _load_icon("tool", icon_theme, key)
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
            self.say("Select an adder, ALU, encoder, decoder, mux, demux, buffer, register, or counter, then click Set Bits")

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
                clk = add("CLOCK", 100, 260); clk.set_frequency(1.0)
                cnt = add("COUNTER", 280, 260); cnt.name = "COUNT"
                dec = add("7SEG DECODER", 500, 260); dec.name = "DECODE"
                disp = add("7-SEGMENT", 700, 260); disp.name = "DIGIT"
                rst10 = add("AND", 280, 420); rst10.name = "RST10"
                circuit.connect(clk, cnt, 0, 0)           # CLK
                for i in range(4):
                    circuit.connect(cnt, dec, i, i)       # Q_i -> D_i
                for i in range(7):
                    circuit.connect(dec, disp, i, i)      # A..G
                circuit.connect(cnt, rst10, 0, 1)         # Q1 (2)
                circuit.connect(cnt, rst10, 1, 3)         # Q3 (8): 10 resets to 0
                circuit.connect(rst10, cnt, 1, 0)         # async RST
                circuit.reset_state()
        except (KeyError, ValueError, IndexError) as exc:
            messagebox.showerror("Template", f"Could not build template:\n{exc}"); return

        self._begin_history()
        prev = self._current_snapshot(); prev_undo = list(self._undo_stack)
        self._load(circuit, layout, None)
        if template == "bcd_7seg":
            self.comments = [{"id": 1, "x": 40, "y": 80,
                              "text": "7-Segment Counter (0\u20139)\nClick Run to count!"}]
            self._next_comment_id = 2
            self.redraw()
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

    def show_state_diagram(self):
        try: result = self.circuit.state_diagram(self.layout)
        except ValueError as exc: messagebox.showinfo("State Diagram", str(exc)); return
        StateDiagramWindow(self, *result, self.theme)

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
