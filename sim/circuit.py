"""Circuits, custom gates and the part library."""
import json

from .analysis import CircuitAnalysis
from .parts import (
    BufferGate,
    ClockGate,
    Lamp,
    NODE_TYPES,
    ParametricGate,
    RamGate,
    RegisterGate,
    SequentialGate,
    SignalGenGate,
    Switch,
    _FlipFlop,
    base_gate,
)


# Picker categories for the built-in parts (custom parts add their own).
BUILTIN_CATEGORIES = [
    ("Basic Gates", ["AND", "OR", "NOT"]),
    ("Compound Gates", ["NAND", "NOR", "XOR", "XNOR"]),
    ("Memory", ["RAM"]),
    ("Buses", ["BUS MERGE", "BUS SPLIT"]),
    ("Adders", ["HALF ADDER", "FULL ADDER", "ALU"]),
    ("Encoding", ["ENCODER", "DECODER", "7SEG ENCODER", "7SEG DECODER"]),
    ("Multiplexing", ["MUX", "DEMUX"]),
    ("Sequential", ["CLOCK", "SIGNAL GEN", "BUFFER", "REGISTER", "COUNTER"]),
    ("Flip-Flops", ["SR LATCH", "D LATCH", "SR FF", "D FF", "JK FF", "T FF"]),
    ("Input / Output", ["SWITCH", "BUTTON", "LAMP", "7-SEGMENT"]),
]


# ------------------------------------------------------ custom gates

class CustomGate(base_gate):
    """A gate built from other gates.

    It owns a private copy of the circuit it was defined from. The definition's
    SWITCH terminals become its inputs and its LAMP terminals become its outputs
    (pin labels are the terminals' names).
    """

    def __init__(self, name, definition, library):
        self.kind = definition["name"]
        self.sub, _ = Circuit.from_dict(definition["circuit"], library)
        self.in_nodes = [self.sub.nodes[i] for i in definition["input_ids"]]
        self.out_nodes = [self.sub.nodes[i] for i in definition["output_ids"]]
        self.input_names = [n.name for n in self.in_nodes]
        self.output_names = [n.name for n in self.out_nodes]
        self.max_inputs = len(self.in_nodes)
        self.n_outputs = len(self.out_nodes)
        super().__init__(name)

    def compute(self, values):
        for switch, value in zip(self.in_nodes, values):
            switch.state = bool(value)
        memo = {}
        return [lamp.evaluate_all(memo)[0] for lamp in self.out_nodes]


class Library:
    """The user's custom gate definitions."""

    def __init__(self):
        self.defs = {}

    def has(self, kind):
        return kind in self.defs

    def get(self, kind):
        if kind not in self.defs:
            raise ValueError(f"Unknown component '{kind}'")
        return self.defs[kind]

    def define(self, name, category, circuit, layout):
        """Turn `circuit` into a reusable gate.

        Inputs are its SWITCH nodes and outputs its LAMP nodes, both ordered
        top to bottom by their position in `layout`.
        """
        name, category = name.strip(), (category or "").strip() or "Custom"
        if not name:
            raise ValueError("Give the gate a name")
        taken = {k.lower() for k in list(NODE_TYPES) + list(self.defs)}
        if name.lower() in taken:
            raise ValueError(f"A component called '{name}' already exists")

        switches, lamps = circuit.terminals(layout)
        input_ids, output_ids = [n.id for n in switches], [n.id for n in lamps]
        if not input_ids:
            raise ValueError("Add at least one SWITCH - it becomes an input of the new gate")
        if not output_ids:
            raise ValueError("Add at least one LAMP - it becomes an output of the new gate")

        definition = {"name": name, "category": category,
                      "circuit": circuit.to_dict(layout),
                      "input_ids": input_ids, "output_ids": output_ids}
        CustomGate(name, definition, self)       # raises if the definition is unusable
        self.defs[name] = definition
        return definition

    def categories(self):
        """{category: [kinds]} for the picker: built-in parts first, then custom."""
        cats = {c: list(kinds) for c, kinds in BUILTIN_CATEGORIES}
        for name in sorted(self.defs, key=str.lower):
            cats.setdefault(self.defs[name]["category"], []).append(name)
        return cats

    def to_dict(self):
        return dict(self.defs)

    def merge(self, defs):
        """Adopt definitions we don't have yet (existing ones win)."""
        taken = {k.lower() for k in NODE_TYPES}
        for name, definition in defs.items():
            if name.lower() not in taken:
                self.defs.setdefault(name, definition)

    def save(self, path):
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    def load(self, path):
        with open(path) as f:
            self.merge(json.load(f))


class Circuit(CircuitAnalysis):
    """A set of nodes plus the wires between them (wires live in node.inputs)."""
    def __init__(self, library=None):
        self.library = library if library is not None else Library()
        self.nodes = {}
        self._next_id = 1

    def _unique_name(self, prefix):
        used = {n.name for n in self.nodes.values()}
        i = 1
        while f"{prefix}{i}" in used:
            i += 1
        return f"{prefix}{i}"

    def add(self, kind, node_id=None):
        node_id = node_id or self._next_id
        self._next_id = max(self._next_id, node_id + 1)
        name = self._unique_name(
            {
                "SWITCH": "IN",
                "BUTTON": "BTN",
                "LAMP": "OUT",
                "7-SEGMENT": "SEG",
                "HALF ADDER": "HA",
                "FULL ADDER": "FA",
                "BUS MERGE": "MERGE",
                "BUS SPLIT": "SPLIT",
                "ALU": "ALU",
                "ENCODER": "ENC",
                "DECODER": "DEC",
                "MUX": "MUX",
                "DEMUX": "DEMUX",
                "CLOCK": "CLK",
                "SIGNAL GEN": "GEN",
                "BUFFER": "BUF",
                "REGISTER": "REG",
                "COUNTER": "CNT",
                "7SEG ENCODER": "SENC",
                "7SEG DECODER": "SDEC",
                "SR LATCH": "SRL",
                "D LATCH": "DL",
                "SR FF": "SRFF",
                "D FF": "DFF",
                "JK FF": "JKFF",
                "T FF": "TFF",
            }.get(kind, kind)
        )
        if kind in NODE_TYPES:
            node = NODE_TYPES[kind](name)
        else:
            node = CustomGate(name, self.library.get(kind), self.library)
        node.id = node_id
        self.nodes[node_id] = node
        return node

    def rename(self, node, name):
        name = name.strip()
        if not name:
            raise ValueError("A name can't be empty")
        node.name = name

    def remove(self, node):
        self.nodes.pop(node.id, None)
        for other in self.nodes.values():
            for slot, src in enumerate(other.inputs):
                if src is node:
                    other.remove_input(slot)

    def connect(self, src, dst, slot, pin=0):
        if not 0 <= pin < src.n_outputs:
            raise ValueError(f"{src.name} has no output pin {pin}")
        if not dst.is_sequential and (src is dst or self._depends_on(src, dst)):
            raise ValueError("That wire would create a feedback loop")
        target = slot if slot is not None else dst.inputs.index(None)
        if src.out_width(pin) != dst.in_width(target):
            raise ValueError("Bus and single wires don't mix: use BUS MERGE / BUS SPLIT "
                             "with matching widths")
        dst.add_input(src, slot, pin)

    def set_bits(self, node, bits):
        """Change the bit width of a ParametricGate, keeping matching pin wires.

        Wires whose pin name (or 1-bit alias) still exists stay connected;
        wires on pins that disappear are disconnected.
        """
        if not isinstance(node, ParametricGate):
            raise ValueError(f"{node.name} has no bit width to change")
        old_out = node.output_names
        old_in = dict(zip(node.input_names, zip(node.inputs, node.input_pins)))
        aliases = node._pin_aliases
        node.configure(bits)               # validates `bits` before mutating wires

        node.inputs = [None] * node.max_inputs
        node.input_pins = [0] * node.max_inputs
        for slot, name in enumerate(node.input_names):
            match = old_in.get(name) or old_in.get(aliases.get(name))
            if match is not None:
                node.inputs[slot], node.input_pins[slot] = match

        out_index = {name: i for i, name in enumerate(node.output_names)}
        for other in self.nodes.values():
            for slot, src in enumerate(other.inputs):
                if src is node:
                    old_name = old_out[other.input_pins[slot]]
                    new_name = (old_name if old_name in out_index
                                else aliases.get(old_name))
                    if new_name in out_index:
                        other.input_pins[slot] = out_index[new_name]
                    else:
                        other.remove_input(slot)
        for dst in self.nodes.values():       # drop wires whose bus width changed
            for slot, src in enumerate(dst.inputs):
                if src and src.out_width(dst.input_pins[slot]) != dst.in_width(slot):
                    dst.remove_input(slot)

    def disconnect(self, dst, slot):
        dst.remove_input(slot)

    def _depends_on(self, node, target):
        # Sequential nodes break combinational cycles (outputs depend on stored state).
        if node.is_sequential:
            return False
        # Visit each node once: shared sources made the recursive walk exponential.
        seen, stack = set(), [node]
        while stack:
            curr = stack.pop()
            if curr.is_sequential:
                continue
            for src in curr.inputs:
                if src is None or src.is_sequential:
                    continue
                if src is target:
                    return True
                if src not in seen:
                    seen.add(src)
                    stack.append(src)
        return False

    def terminals(self, layout):
        """(switches, lamps), each ordered top to bottom by position in `layout`."""
        def ordered(cls):
            nodes = [n for n in self.nodes.values() if isinstance(n, cls)]
            return sorted(nodes, key=lambda n: (layout[n.id][1], layout[n.id][0]))
        return ordered(Switch), ordered(Lamp)

    def evaluate_all(self):
        """{node id: [output values]} for every node."""
        memo = {}
        return {n.id: n.evaluate_all(memo) for n in self.nodes.values()}

    def settle(self, max_iters=32):
        """Propagate combinational changes into latches, registers, and flip-flops.

        Uses two-phase sampling/committing per delta cycle so simultaneously
        clocked elements never race, while ripple-clocked chains settle cleanly.
        """
        any_changed = False
        nodes = [n for n in self.nodes.values() if isinstance(n, (_FlipFlop, RegisterGate))]
        if not nodes:
            return False
        for _ in range(max_iters):
            memo = {}
            for node in nodes:
                vals = [src.evaluate_all(memo)[pin] if src else False
                        for src, pin in zip(node.inputs, node.input_pins)]
                node.sample_settle(vals)
            changed = False
            for node in nodes:
                if node.commit_settle():
                    changed = True
            if changed:
                any_changed = True
            else:
                break
        return any_changed

    def step_buffers(self):
        """Advance all next-cycle BufferGate nodes by one cycle, then settle."""
        buffers = [n for n in self.nodes.values() if isinstance(n, BufferGate)]
        changed = False
        if buffers:
            memo = {}
            for buf in buffers:
                vals = [src.evaluate_all(memo)[pin] if src else False
                        for src, pin in zip(buf.inputs, buf.input_pins)]
                buf.sample_cycle(vals)
            for buf in buffers:
                if buf.commit_cycle():
                    changed = True
        if self.settle():
            changed = True
        return changed

    def step_all(self):
        """Advance clocks, signal generators, and next-cycle buffers by one step."""
        buffers = [n for n in self.nodes.values() if isinstance(n, BufferGate)]
        clocks = [n for n in self.nodes.values() if isinstance(n, ClockGate)]
        siggens = [n for n in self.nodes.values() if isinstance(n, SignalGenGate)]
        changed = False
        if buffers:
            memo = {}
            for buf in buffers:
                vals = [src.evaluate_all(memo)[pin] if src else False
                        for src, pin in zip(buf.inputs, buf.input_pins)]
                buf.sample_cycle(vals)
        for clk in clocks:
            clk.toggle()
            changed = True
        for gen in siggens:
            if gen.step():
                changed = True
        for buf in buffers:
            if buf.commit_cycle():
                changed = True
        if self.settle():
            changed = True
        return changed

    def reset_state(self):
        """Reset every sequential element to its initial state without spurious edges."""
        for n in self.nodes.values():
            if isinstance(n, SequentialGate):
                n.reset()
        # Sync prev_clk on edge-triggered nodes to initial clock line levels so
        # chains fed by ~Q (like ripple counters) start cleanly at 0.
        memo = {}
        for n in self.nodes.values():
            if isinstance(n, RegisterGate):
                ci = n.input_names.index("CLK")
                clk_src, clk_pin = n.inputs[ci], n.input_pins[ci]
                n.prev_clk = bool(clk_src.evaluate_all(memo)[clk_pin]) if clk_src else False
            elif isinstance(n, _FlipFlop) and n.edge_triggered and "CLK" in n.input_names:
                ci = n.input_names.index("CLK")
                clk_src, clk_pin = n.inputs[ci], n.input_pins[ci]
                n.prev_clk = bool(clk_src.evaluate_all(memo)[clk_pin]) if clk_src else False
        # Apply any level-sensitive latches.
        latches = [n for n in self.nodes.values() if isinstance(n, _FlipFlop) and not n.edge_triggered]
        if latches:
            self.settle()

    # --- persistence (positions belong to the view, so they are passed in)

    def to_dict(self, layout, include_library=False):
        nodes = []
        for n in self.nodes.values():
            entry = {
                "id": n.id,
                "kind": n.kind,
                "name": n.name,
                "orientation": getattr(n, "orientation", 0),
                "inputs": [[s.id, p] if s else None
                           for s, p in zip(n.inputs, n.input_pins)],
                "x": layout[n.id][0],
                "y": layout[n.id][1],
            }
            if isinstance(n, Switch):
                entry["state"] = n.state
            if isinstance(n, ParametricGate):
                entry["bits"] = n.bits
            if isinstance(n, ClockGate):
                entry["frequency"] = n.frequency
                entry["state"] = n.state
            elif isinstance(n, SignalGenGate):
                entry["pattern"] = n.pattern
                entry["frequency"] = n.frequency
                entry["loop"] = n.loop
                entry["index"] = n.index
                entry["done"] = n.done
                entry["state"] = n.state
            elif isinstance(n, BufferGate):
                entry["state"] = list(n.state)
            elif isinstance(n, RegisterGate):
                entry["state"] = list(n.state)
                entry["prev_clk"] = n.prev_clk
                if isinstance(n, RamGate):
                    entry["memory"] = list(n.memory)
            elif isinstance(n, _FlipFlop):
                entry["q"] = n.q
                entry["q_bar"] = n.q_bar
                entry["prev_clk"] = n.prev_clk
            nodes.append(entry)
        data = {"nodes": nodes}
        if include_library:
            data["components"] = self.library.to_dict()
        return data

    @classmethod
    def from_dict(cls, data, library=None):
        library = library if library is not None else Library()
        library.merge(data.get("components", {}))
        circuit, layout = cls(library), {}
        for e in data["nodes"]:
            node = circuit.add(e["kind"], e["id"])
            node.name = e.get("name", node.name)
            node.orientation = int(e.get("orientation", 0)) % 360
            layout[node.id] = [e["x"], e["y"]]
            if isinstance(node, Switch):
                node.state = bool(e.get("state", False))
            if "bits" in e and isinstance(node, ParametricGate):
                circuit.set_bits(node, e["bits"])
            if isinstance(node, ClockGate):
                if "frequency" in e:
                    node.set_frequency(e["frequency"])
                node.state = bool(e.get("state", False))
            elif isinstance(node, SignalGenGate):
                if "pattern" in e or "frequency" in e or "loop" in e:
                    node.set_config(
                        e.get("pattern", node.pattern),
                        e.get("frequency", node.frequency),
                        e.get("loop", node.loop),
                    )
                node.index = max(0, min(int(e.get("index", 0)), len(node.pattern) - 1))
                node.done = bool(e.get("done", False))
                node.state = bool(e.get("state", node.pattern[node.index] == "1"))
            elif isinstance(node, BufferGate):
                if "state" in e and isinstance(e["state"], list):
                    saved = [bool(v) for v in e["state"]]
                    node.state = [saved[i] if i < len(saved) else False for i in range(node.bits)]
            elif isinstance(node, RegisterGate):
                if "state" in e and isinstance(e["state"], list):
                    saved = [bool(v) for v in e["state"]]
                    node.state = [saved[i] if i < len(saved) else False
                                  for i in range(len(node.state))]
                if isinstance(node, RamGate) and isinstance(e.get("memory"), list):
                    node.memory = [int(v) & 15 for v in e["memory"]][:len(node.memory)]
                    node.memory += [0] * (2 ** node.bits - len(node.memory))
                node.prev_clk = bool(e.get("prev_clk", False))
            elif isinstance(node, _FlipFlop):
                node.q = bool(e.get("q", False))
                node.q_bar = bool(e.get("q_bar", not node.q))
                node.prev_clk = bool(e.get("prev_clk", False))
        for e in data["nodes"]:
            dst = circuit.nodes[e["id"]]
            for slot, ref in enumerate(e["inputs"]):
                if ref is None:
                    continue
                src_id, pin = (ref, 0) if isinstance(ref, int) else ref
                circuit.connect(circuit.nodes[src_id], dst, slot, pin)
        return circuit, layout
