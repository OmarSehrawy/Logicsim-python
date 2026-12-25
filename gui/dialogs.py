"""Dialogs, truth table and state diagram windows."""

import math
import tkinter as tk
from tkinter import messagebox, ttk

from logic import MAX_FREQ_HZ, MIN_FREQ_HZ, _clean_pattern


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
                "DEMUX": f"1-to-{2 ** bits} demultiplexer",
                "ALU": f"{bits}-bit ALU"}.get(k, f"{bits}-bit {k.lower()}")
        self.preview.config(text=f"{desc} ({n_in} in, {n_out} out)")

    def _ok(self):
        bits = self._parsed_bits()
        if bits is None:
            messagebox.showerror("Set Bits",
                                 f"{self.node.kind} supports {self.node.min_bits} to {self.node.max_bits} bits.",
                                 parent=self); return
        self.result = bits; self.destroy()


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


class StateDiagramWindow(tk.Toplevel):
    R = 30          # state circle radius

    def __init__(self, parent, state_names, input_names, labels, edges, theme):
        super().__init__(parent)
        self.title("State Diagram"); self.configure(bg=theme["panel_bg"])
        n, r = len(labels), self.R
        ring = max(150, n * 100 / (2 * math.pi))
        size = int(2 * (ring + 110))
        info = "State: " + ", ".join(state_names)
        if input_names: info += "\nArrow labels (inputs): " + ", ".join(input_names)
        info += "\nDouble ring = reset state"
        tk.Label(self, text=info, justify="left", bg=theme["panel_bg"], fg=theme["text"],
                 wraplength=600).pack(anchor="w", padx=10, pady=6)
        frame = tk.Frame(self); frame.pack(fill="both", expand=True)
        c = tk.Canvas(frame, width=min(size, 800), height=min(size, 600), bg=theme["bg"],
                      highlightthickness=0, scrollregion=(0, 0, size, size))
        ys = ttk.Scrollbar(frame, orient="vertical", command=c.yview)
        xs = ttk.Scrollbar(frame, orient="horizontal", command=c.xview)
        c.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        ys.pack(side="right", fill="y"); xs.pack(side="bottom", fill="x")
        c.pack(side="left", fill="both", expand=True)

        mid = size / 2
        angles = [2 * math.pi * i / n - math.pi / 2 for i in range(n)]
        pos = [(mid + (ring if n > 1 else 0) * math.cos(a),
                mid + (ring if n > 1 else 0) * math.sin(a)) for a in angles]
        line = {"fill": theme["ink"], "width": 2, "arrow": "last", "smooth": True}

        def text(x, y, combos):
            if not input_names: return
            if len(combos) == 2 ** len(input_names): value = "any"
            else: value = ", ".join(combos[:4]) + (" …" if len(combos) > 4 else "")
            item = c.create_text(x, y, text=value, fill=theme["trace_net"],
                                 font=("Helvetica", 9, "bold"))
            back = c.create_rectangle(c.bbox(item), fill=theme["bg"], outline="")
            c.tag_lower(back, item)

        for (i, j), combos in edges.items():
            (x0, y0), (x1, y1) = pos[i], pos[j]
            if i == j:          # loop on the outer side of the circle
                a = angles[i]
                def at(d, da): return (x0 + d * math.cos(a + da), y0 + d * math.sin(a + da))
                c.create_line(*at(r, -0.5), *at(r + 45, -0.6), *at(r + 45, 0.6), *at(r, 0.5), **line)
                text(*at(r + 48, 0), combos)
                continue
            d = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / d, (y1 - y0) / d
            nx, ny = -uy, ux    # bend sideways so opposite arrows don't overlap
            bend = 30 if (j, i) in edges else 10
            cx, cy = (x0 + x1) / 2 + nx * bend, (y0 + y1) / 2 + ny * bend
            def rim(x, y):
                dist = math.hypot(cx - x, cy - y)
                return x + (cx - x) * r / dist, y + (cy - y) * r / dist
            c.create_line(*rim(x0, y0), cx, cy, *rim(x1, y1), **line)
            text(cx, cy, combos)

        for i, ((x, y), value) in enumerate(zip(pos, labels)):
            c.create_oval(x - r, y - r, x + r, y + r, fill=theme["seq_fill"],
                          outline=theme["seq_accent"], width=2)
            if i == 0:
                c.create_oval(x - r + 4, y - r + 4, x + r - 4, y + r - 4,
                              outline=theme["seq_accent"])
            c.create_text(x, y, text=value, width=2 * r - 6, justify="center",
                          fill=theme["text"], font=("Helvetica", 10, "bold"))
        self.bind("<Escape>", lambda e: self.destroy())

PART_INFO = {
    "AND": "Output is 1 only when every input is 1.",
    "OR": "Output is 1 when at least one input is 1.",
    "NOT": "Output is the opposite of the input.",
    "NAND": "Output is 0 only when every input is 1.",
    "NOR": "Output is 1 only when every input is 0.",
    "XOR": "Output is 1 when the two inputs differ.",
    "XNOR": "Output is 1 when the two inputs match.",
    "HALF ADDER": "Adds A and B, giving a sum and a carry.",
    "FULL ADDER": "Adds A, B and a carry in, giving a sum and a carry out.",
    "ALU": "S1 S0 selects: 00 A+B, 01 A-B, 10 A AND B, 11 A OR B.\n"
           "Z: result is zero. C: carry out (on SUB, 1 = no borrow).\n"
           "N: negative (top bit). V: signed overflow. C and V are 0 for AND/OR.",
    "ENCODER": "Outputs the number of the highest active input. V = any input active.",
    "DECODER": "Turns on the one output selected by the binary input.",
    "7SEG ENCODER": "Turns segments A-G back into a 4-bit value. V = pattern recognised.",
    "7SEG DECODER": "Drives segments A-G to show a 4-bit value as 0-F.",
    "MUX": "The select bits choose which data input goes to Y.",
    "DEMUX": "The select bits choose which output receives D.",
    "CLOCK": "Square wave at the set frequency.",
    "SIGNAL GEN": "Plays a bit pattern, one bit per tick.",
    "BUFFER": "Passes D to Q on the next cycle.",
    "REGISTER": "Stores D on a rising CLK edge. RST clears it.",
    "COUNTER": "Counts rising CLK edges, wrapping at the top. RST clears it.",
    "SR LATCH": "S sets Q, R resets it. S = R = 1 drives both outputs to 0.",
    "D LATCH": "Q follows D while EN is 1, and holds when EN is 0.",
    "SR FF": "On a rising CLK edge, S sets Q and R resets it. S = R = 1 drives both to 0.",
    "D FF": "Q takes the value of D on a rising CLK edge.",
    "JK FF": "On a rising CLK edge: J sets, K resets, both toggle.",
    "T FF": "Q toggles on a rising CLK edge while T is 1.",
    "SWITCH": "Manual input. Click with the Input tool to flip it.",
    "BUTTON": "Outputs 1 only while pressed.",
    "LAMP": "Lights when its input is 1.",
    "7-SEGMENT": "Display with one input per segment, A-G.",
}


class InfoDialog(_Dialog):
    """Read-only description of a part and its pin values right now."""

    def __init__(self, parent, node, inputs, outputs, theme):
        """`inputs` and `outputs` are lists of (pin name, text)."""
        super().__init__(parent, "Part Info", theme)
        t = theme
        def label(text, **options):
            options = {"bg": t["panel_bg"], "fg": t["text"], **options}
            tk.Label(self, text=text, justify="left", anchor="w", wraplength=380,
                     **options).pack(fill="x", padx=14, pady=2)
        label(f"{node.kind}  ({node.name})", font=("Helvetica", 12, "bold"))
        label(PART_INFO.get(node.kind, "Custom gate built from other parts."))
        for title, pins in (("Inputs", inputs), ("Outputs", outputs)):
            if not pins: continue
            label(title, font=("Helvetica", 10, "bold"))
            columns = 1 if len(pins) <= 8 else 2
            rows = (len(pins) + columns - 1) // columns
            table = tk.Frame(self, bg=t["panel_bg"]); table.pack(anchor="w", padx=14)
            for i, (name, value) in enumerate(pins):
                tk.Label(table, text=f"{name}:  {value}", bg=t["panel_bg"], fg=t["text"]
                         ).grid(row=i % rows, column=i // rows, sticky="w", padx=(0, 18))
        tk.Button(self, text="Close", width=10, command=self.destroy, bg=t["btn_bg"],
                  fg=t["text"], activebackground=t["btn_active"]).pack(pady=10)
        self._show(self)
