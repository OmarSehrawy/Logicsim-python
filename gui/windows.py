"""Result windows: truth table, state diagram and K-maps."""
import math
import tkinter as tk
from tkinter import ttk

from sim import minimize, term_text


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


GRAY = {0: [0], 1: [0, 1], 2: [0, 1, 3, 2]}


GROUP_COLORS = ("#e6553a", "#2f9e44", "#3b82f6", "#d97706",
                "#a855f7", "#0891b2", "#db2777", "#65a30d")


class KMapWindow(tk.Toplevel):
    """One Karnaugh map and minimal sum-of-products per output."""
    CELL = 46

    def __init__(self, parent, inputs, outputs, rows, theme):
        super().__init__(parent)
        t = theme
        self.title("K-Maps"); self.configure(bg=t["panel_bg"])
        n, cell = len(inputs), self.CELL
        row_vars, col_vars = inputs[:n // 2], inputs[n // 2:]
        row_codes, col_codes = GRAY[len(row_vars)], GRAY[len(col_vars)]

        outer = tk.Canvas(self, bg=t["panel_bg"], highlightthickness=0)
        bar = tk.Scrollbar(self, orient="vertical", command=outer.yview)
        outer.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y"); outer.pack(side="left", fill="both", expand=True)
        body = tk.Frame(outer, bg=t["panel_bg"])
        outer.create_window(0, 0, window=body, anchor="nw")

        for k, name in enumerate(outputs):
            ones = [m for m, (_, out) in enumerate(rows) if out[k]]
            terms = minimize(n, ones)
            text = " + ".join(term_text(p, inputs) for p in terms) if terms else "0"
            tk.Label(body, text=f"{name} = {text}", bg=t["panel_bg"], fg=t["text"],
                     font=("Helvetica", 12, "bold"), wraplength=420, justify="left"
                     ).pack(anchor="w", padx=12, pady=(12, 2))
            width = 70 + cell * len(col_codes)
            c = tk.Canvas(body, width=max(width, 200), height=60 + cell * len(row_codes),
                          bg=t["panel_bg"], highlightthickness=0)
            c.pack(anchor="w", padx=12)

            def put(x, y, value, **kw):
                c.create_text(x, y, text=value, fill=kw.pop("fill", t["text"]), **kw)

            put(8, 12, f"{''.join(row_vars) if n < 2 else ' '.join(row_vars)} \u2193   "
                       f"{' '.join(col_vars)} \u2192", anchor="w")
            for j, code in enumerate(col_codes):
                put(70 + cell * j + cell / 2, 40, format(code, f"0{len(col_vars)}b"))
            for i, row in enumerate(row_codes):
                y = 52 + cell * i
                if row_vars:
                    put(45, y + cell / 2, format(row, f"0{len(row_vars)}b"))
                for j, col in enumerate(col_codes):
                    x, m = 70 + cell * j, row << len(col_vars) | col
                    c.create_rectangle(x, y, x + cell, y + cell, outline=t["border"])
                    put(x + cell / 2, y + cell / 2 - 4, "1" if m in ones else "0",
                        font=("Helvetica", 12, "bold"))
                    # one coloured dot for each group that covers this cell
                    groups = [g for g, (v, mask) in enumerate(terms) if m & ~mask == v]
                    for d, g in enumerate(groups):
                        dx = x + cell / 2 + (d - (len(groups) - 1) / 2) * 9
                        color = GROUP_COLORS[g % len(GROUP_COLORS)]
                        c.create_oval(dx - 3, y + cell - 11, dx + 3, y + cell - 5,
                                      fill=color, outline=color)
            legend = tk.Frame(body, bg=t["panel_bg"]); legend.pack(anchor="w", padx=12)
            for g, term in enumerate(terms):
                tk.Label(legend, text="\u25cf " + term_text(term, inputs), bg=t["panel_bg"],
                         fg=GROUP_COLORS[g % len(GROUP_COLORS)]).pack(side="left", padx=(0, 10))
        body.update_idletasks()
        outer.configure(scrollregion=(0, 0, body.winfo_reqwidth(), body.winfo_reqheight()),
                        width=max(body.winfo_reqwidth(), 320),
                        height=min(body.winfo_reqheight() + 10, 560))
        self.bind("<Escape>", lambda e: self.destroy())
