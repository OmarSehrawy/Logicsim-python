"""Built-in example circuits."""
import tkinter as tk
from tkinter import messagebox

from sim import Circuit
from .core import GRID_SIZE, MIN_ZOOM, node_size


class TemplatesMixin:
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
        large = tk.Menu(menu, tearoff=0)
        for label, key in (("4\u00d74 Multiplier", "multiplier"),
                           ("16-Bit Ripple Adder (gates)", "adder16"),
                           ("4-Digit Counter", "counter4")):
            large.add_command(label=label, command=lambda k=key: self.load_template(k))
        menu.add_separator()
        menu.add_cascade(label="Large Circuits", menu=large)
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

        def part(kind, x, y, name=None, bits=None, on=None):
            node = circuit.add(kind)
            if bits: circuit.set_bits(node, bits)
            if name: node.name = name
            if on is not None: node.state = on
            w, h = node_size(node)
            layout[node.id] = [round((x - w / 2) / GRID_SIZE) * GRID_SIZE,
                               round((y - h / 2) / GRID_SIZE) * GRID_SIZE]
            return node

        wire = circuit.connect
        note = None
        try:
            if template == "multiplier":
                a = [part("SWITCH", 80, 80 + i * 100, f"A{i}", on=bool(13 >> i & 1)) for i in range(4)]
                b = [part("SWITCH", 80, 560 + i * 100, f"B{i}", on=bool(11 >> i & 1)) for i in range(4)]
                pp = [[None] * 4 for _ in range(4)]
                for j in range(4):
                    for i in range(4):
                        pp[i][j] = part("AND", 320, 60 + (j * 4 + i) * 90, f"P{i}{j}")
                        wire(a[i], pp[i][j], 0); wire(b[j], pp[i][j], 1)
                product = [(pp[0][0], 0)]
                upper = [(pp[1][0], 0), (pp[2][0], 0), (pp[3][0], 0), None]
                for j in range(1, 4):
                    adder = part("FULL ADDER", 380 + j * 240, 180 + j * 300, f"ROW{j}", bits=4)
                    for i in range(4):
                        if upper[i]: wire(upper[i][0], adder, i, upper[i][1])
                        wire(pp[i][j], adder, 4 + i)
                    product.append((adder, 0))
                    upper = [(adder, 1), (adder, 2), (adder, 3), (adder, 4)]
                product += upper
                for k, (src, pin) in enumerate(product):
                    lamp = part("LAMP", 1360, 120 + k * 120, f"M{k}")
                    wire(src, lamp, 0, pin)
                for h, x in ((1, 1760), (0, 1920)):       # high digit on the left
                    dec = part("7SEG DECODER", 1580, 1140 - h * 240, f"HEX{h}")
                    disp = part("7-SEGMENT", x, 560, f"D{h}")
                    for i in range(4): wire(product[h * 4 + i][0], dec, i, product[h * 4 + i][1])
                    for i in range(7): wire(dec, disp, i, i)
                note = "4\u00d74 multiplier: 13 \u00d7 11 = 8F hex (143). A0/B0 are the low bits."
            elif template == "adder16":
                carry = None
                for i in range(16):
                    x, y = (i // 8) * 1200, (i % 8) * 240
                    a = part("SWITCH", x + 80, y + 80, f"A{i}", on=True)
                    b = part("SWITCH", x + 80, y + 180, f"B{i}", on=(i == 0))
                    half = part("XOR", x + 300, y + 80, f"X{i}")
                    total = part("XOR", x + 520, y + 80, f"S{i}")
                    g1 = part("AND", x + 520, y + 180, f"G{i}")
                    g2 = part("AND", x + 740, y + 180, f"H{i}")
                    out = part("OR", x + 940, y + 180, f"C{i}")
                    lamp = part("LAMP", x + 940, y + 80, f"Y{i}")
                    wire(a, half, 0); wire(b, half, 1); wire(a, g1, 0); wire(b, g1, 1)
                    wire(half, total, 0); wire(half, g2, 0)
                    if carry: wire(carry, total, 1); wire(carry, g2, 1)
                    wire(g1, out, 0); wire(g2, out, 1); wire(total, lamp, 0)
                    carry = out
                wire(carry, part("LAMP", 2340, 1780, "COUT"), 0)
                note = "16-bit ripple-carry adder: FFFF + 0001. Toggle B0 and follow the carry."
            elif template == "counter4":
                clk = part("CLOCK", 80, 200, "CLK"); clk.set_frequency(10.0)
                source = clk
                for d in range(4):                  # d = 0 is the ones digit
                    y = 200 + d * 300
                    cnt = part("COUNTER", 340, y, f"CNT{d}")
                    ten = part("AND", 340, y + 130, f"TEN{d}")
                    dec = part("7SEG DECODER", 640, y, f"DEC{d}")
                    disp = part("7-SEGMENT", 1340 - d * 160, 1360, f"D{d}")
                    wire(source, cnt, 0)
                    wire(cnt, ten, 0, 1); wire(cnt, ten, 1, 3); wire(ten, cnt, 1)
                    for i in range(4): wire(cnt, dec, i, i)
                    for i in range(7): wire(dec, disp, i, i)
                    if d < 3:       # NOT Q3 rises when this digit wraps 9 -> 0
                        source = part("NOT", 120, y + 260, f"CARRY{d}")
                        wire(cnt, source, 0, 3)
                circuit.reset_state()
                note = "4-digit counter (0000\u20139999). Click Run."
            elif template == "and":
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
        if note:        # large circuit: add the note above it and zoom to fit
            self.comments = [{"id": 1, "x": 40, "y": -80, "text": note}]
            self._next_comment_id = 2
            self.update_idletasks()
            boxes = [self._node_rect(n) for n in circuit.nodes.values()]
            wide = max(r[2] for r in boxes) + 40
            tall = max(r[3] for r in boxes) + 160
            self.zoom = max(MIN_ZOOM, min(1.0, self.canvas.winfo_width() / wide,
                                          self.canvas.winfo_height() / tall))
            self.pan_x, self.pan_y = 0, 120 * self.zoom
            self._update_zoom_label(); self.redraw()
        self._undo_stack = prev_undo + [prev]; self._redo_stack.clear()
        self._saved_snapshot = None
        if template in ("dff_toggle", "ripple_counter", "buffer_pipeline", "bcd_7seg", "counter4"):
            self.say("Template loaded — click Run or Step to animate", ok=True)
        else:
            self.say("Template loaded — save it as a project when ready", ok=True)
