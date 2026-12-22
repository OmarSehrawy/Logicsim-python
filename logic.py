"""Logic layer of the gate simulator.

Nothing in this file knows about tkinter or drawing. The GUI (view.py) only
talks to it through `Circuit`, `Library` and the node classes below.
"""
import itertools
import json

# Picker categories for the built-in parts (custom parts add their own).
BUILTIN_CATEGORIES = [
    ("Basic Gates", ["AND", "OR", "NOT"]),
    ("Compound Gates", ["NAND", "NOR", "XOR", "XNOR"]),
    ("Adders", ["HALF ADDER", "FULL ADDER"]),
    ("Encoding", ["ENCODER", "DECODER"]),
    ("Multiplexing", ["MUX", "DEMUX"]),
    ("Input / Output", ["SWITCH", "BUTTON", "LAMP", "7-SEGMENT"]),
]


class base_gate():
    kind = "BASE"
    max_inputs = 2
    n_outputs = 1          # output pins that can be wired to something

    def __init__(self, name):
        self.name = name
        self.id = None
        self.orientation = 0  # clockwise quarter-turns: 0, 90, 180, 270
        # One slot per input pin: the node feeding it (or None), and which of
        # that node's output pins is used.
        self.inputs = [None] * self.max_inputs
        self.input_pins = [0] * self.max_inputs
        self._evaluating = False

    def add_input(self, input_gate, slot=None, pin=0):
        """Plug output `pin` of `input_gate` into `slot` (or the first free slot)."""
        if slot is None:
            if None not in self.inputs:
                raise ValueError(f"{self.name} has no free input")
            slot = self.inputs.index(None)
        if not 0 <= slot < self.max_inputs:
            raise ValueError(f"{self.name} has no input slot {slot}")
        self.inputs[slot] = input_gate
        self.input_pins[slot] = pin
        return slot

    def remove_input(self, slot):
        self.inputs[slot] = None
        self.input_pins[slot] = 0

    def logic(self, values):
        """Boolean function of a single-output gate."""
        raise NotImplementedError("Subclasses should implement this method.")

    def compute(self, values):
        """Returns one bool per output. Multi-output parts override this."""
        return [bool(self.logic(values))]

    def evaluate_all(self, memo=None):
        """All output values. Unconnected inputs read as False."""
        memo = {} if memo is None else memo
        if id(self) in memo:
            return memo[id(self)]
        if self._evaluating:
            raise RuntimeError("Feedback loop detected")
        self._evaluating = True
        try:
            values = [src.evaluate_all(memo)[pin] if src else False
                      for src, pin in zip(self.inputs, self.input_pins)]
            result = self.compute(values)
        finally:
            self._evaluating = False
        memo[id(self)] = result
        return result

    def evaluate(self, pin=0):
        return self.evaluate_all()[pin]


# ---------------------------------------------------------------- gates

class AndGate(base_gate):
    kind = "AND"

    def logic(self, values):
        return all(values)


class OrGate(base_gate):
    kind = "OR"

    def logic(self, values):
        return any(values)


class NotGate(base_gate):
    kind = "NOT"
    max_inputs = 1

    def logic(self, values):
        return not values[0]


class NandGate(base_gate):
    kind = "NAND"

    def logic(self, values):
        return not all(values)


class NorGate(base_gate):
    kind = "NOR"

    def logic(self, values):
        return not any(values)


class XorGate(base_gate):
    kind = "XOR"

    def logic(self, values):
        return sum(values) % 2 == 1


class XnorGate(base_gate):
    kind = "XNOR"

    def logic(self, values):
        return sum(values) % 2 == 0


# ------------------------------------------- adders and bit-width blocks

def _to_int(bits):
    """Little-endian list of bools -> int."""
    return sum(1 << i for i, b in enumerate(bits) if b)


class ParametricGate(base_gate):
    """A block whose pin count depends on a bit-width setting.

    Subclasses define `min_bits`, `max_bits`, `default_bits`, `bits_label`,
    `pins(bits)`, and `compute(values)`. Bit 0 is the least significant bit.
    """
    min_bits = 1
    max_bits = 4
    default_bits = 2
    bits_label = "Bits"
    _pin_aliases = {}

    def __init__(self, name, bits=None):
        self.configure(self.default_bits if bits is None else bits)
        super().__init__(name)

    def pins(self, bits):
        """Return (input_names, output_names) for `bits`."""
        raise NotImplementedError("Subclasses should implement this method.")

    def configure(self, bits):
        if isinstance(bits, bool) or not isinstance(bits, int) or not (
                self.min_bits <= bits <= self.max_bits):
            raise ValueError(
                f"{self.kind} supports {self.min_bits} to {self.max_bits} bits"
            )
        self.bits = bits
        in_names, out_names = self.pins(bits)
        self.input_names = tuple(in_names)
        self.output_names = tuple(out_names)
        self.max_inputs = len(self.input_names)
        self.n_outputs = len(self.output_names)


class HalfAdder(ParametricGate):
    """N-bit half adder: A + B -> SUM (N bits) and CARRY."""
    kind = "HALF ADDER"
    min_bits, max_bits, default_bits = 1, 8, 1
    bits_label = "Bits per operand"
    _pin_aliases = {"A": "A0", "A0": "A", "B": "B0", "B0": "B",
                    "SUM": "S0", "S0": "SUM"}

    def pins(self, n):
        if n == 1:
            return ("A", "B"), ("SUM", "CARRY")
        return (
            [f"A{i}" for i in range(n)] + [f"B{i}" for i in range(n)],
            [f"S{i}" for i in range(n)] + ["CARRY"],
        )

    def compute(self, values):
        n = self.bits
        total = _to_int(values[:n]) + _to_int(values[n:2 * n])
        return [bool((total >> i) & 1) for i in range(n + 1)]


class FullAdder(ParametricGate):
    """N-bit full (ripple-carry) adder: A + B + CIN -> SUM (N bits) and COUT."""
    kind = "FULL ADDER"
    min_bits, max_bits, default_bits = 1, 8, 1
    bits_label = "Bits per operand"
    _pin_aliases = {"A": "A0", "A0": "A", "B": "B0", "B0": "B",
                    "SUM": "S0", "S0": "SUM"}

    def pins(self, n):
        if n == 1:
            return ("A", "B", "CIN"), ("SUM", "COUT")
        return (
            [f"A{i}" for i in range(n)] + [f"B{i}" for i in range(n)] + ["CIN"],
            [f"S{i}" for i in range(n)] + ["COUT"],
        )

    def compute(self, values):
        n = self.bits
        total = (_to_int(values[:n]) + _to_int(values[n:2 * n])
                 + int(bool(values[2 * n])))
        return [bool((total >> i) & 1) for i in range(n + 1)]


class Decoder(ParametricGate):
    """N-to-2^N binary decoder: N address bits -> 2^N one-hot output lines."""
    kind = "DECODER"
    min_bits, max_bits, default_bits = 1, 4, 2
    bits_label = "Address bits"

    def pins(self, n):
        return [f"A{i}" for i in range(n)], [f"D{k}" for k in range(2 ** n)]

    def compute(self, values):
        index = _to_int(values)
        return [k == index for k in range(2 ** self.bits)]


class Encoder(ParametricGate):
    """2^N-to-N priority encoder: highest active input -> N-bit code + V (valid)."""
    kind = "ENCODER"
    min_bits, max_bits, default_bits = 1, 4, 2
    bits_label = "Output bits"

    def pins(self, n):
        return (
            [f"I{k}" for k in range(2 ** n)],
            [f"Y{i}" for i in range(n)] + ["V"],
        )

    def compute(self, values):
        active = [k for k, v in enumerate(values) if v]
        top = max(active, default=0)
        return [bool((top >> i) & 1) for i in range(self.bits)] + [bool(active)]


class Mux(ParametricGate):
    """2^N-to-1 multiplexer: routes selected data input D_k to Y."""
    kind = "MUX"
    min_bits, max_bits, default_bits = 1, 4, 2
    bits_label = "Select bits"

    def pins(self, n):
        return (
            [f"D{k}" for k in range(2 ** n)] + [f"S{i}" for i in range(n)],
            ["Y"],
        )

    def compute(self, values):
        lines = 2 ** self.bits
        return [bool(values[_to_int(values[lines:])])]


class Demux(ParametricGate):
    """1-to-2^N demultiplexer: routes D to the output Y_k chosen by select bits."""
    kind = "DEMUX"
    min_bits, max_bits, default_bits = 1, 4, 2
    bits_label = "Select bits"

    def pins(self, n):
        return (
            ["D"] + [f"S{i}" for i in range(n)],
            [f"Y{k}" for k in range(2 ** n)],
        )

    def compute(self, values):
        index = _to_int(values[1:])
        d = bool(values[0])
        return [d and k == index for k in range(2 ** self.bits)]


# ------------------------------------------------- sources and sinks

class Switch(base_gate):
    """Manual input terminal: click it in the GUI to flip between 0 and 1."""
    kind = "SWITCH"
    max_inputs = 0

    def __init__(self, name):
        super().__init__(name)
        self.state = False

    def toggle(self):
        self.state = not self.state

    def logic(self, values):
        return self.state


class ButtonSwitch(Switch):
    """Push-button input: active (1) only while pressed, returns to 0 on release."""
    kind = "BUTTON"


class Lamp(base_gate):
    """Output terminal: lit when its input is 1."""
    kind = "LAMP"
    max_inputs = 1
    n_outputs = 0          # nothing can be wired out of it, but its value is readable

    def logic(self, values):
        return values[0]


class SevenSegment(base_gate):
    """7-segment display output: inputs A-G control segments A-G."""
    kind = "7-SEGMENT"
    max_inputs = 7
    n_outputs = 0
    input_names = ("A", "B", "C", "D", "E", "F", "G")

    def compute(self, values):
        return [bool(v) for v in values]


GATE_TYPES = [AndGate, OrGate, NotGate, NandGate, NorGate, XorGate, XnorGate]
NODE_TYPES = {
    cls.kind: cls
    for cls in GATE_TYPES + [
        HalfAdder, FullAdder, Decoder, Encoder, Mux, Demux,
        Switch, ButtonSwitch, Lamp, SevenSegment,
    ]
}
GATE_KINDS = [cls.kind for cls in GATE_TYPES]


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


# -------------------------------------------------------------- circuit

class Circuit:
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
                "ENCODER": "ENC",
                "DECODER": "DEC",
                "MUX": "MUX",
                "DEMUX": "DEMUX",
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
        if src is dst or self._depends_on(src, dst):
            raise ValueError("That wire would create a feedback loop")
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

    def disconnect(self, dst, slot):
        dst.remove_input(slot)

    def _depends_on(self, node, target):
        # Visit each node once: shared sources made the recursive walk exponential.
        seen, stack = set(), [node]
        while stack:
            for src in stack.pop().inputs:
                if src is target:
                    return True
                if src and src not in seen:
                    seen.add(src)
                    stack.append(src)
        return False

    def terminals(self, layout):
        """(switches, lamps), each ordered top to bottom by position in `layout`."""
        def ordered(cls):
            nodes = [n for n in self.nodes.values() if isinstance(n, cls)]
            return sorted(nodes, key=lambda n: (layout[n.id][1], layout[n.id][0]))
        return ordered(Switch), ordered(Lamp)

    def truth_table(self, layout, max_inputs=10):
        """Try every combination of the SWITCHes.

        Returns (input names, output names, rows); each row is a pair
        (input values, output values) of tuples of bools, in counting order
        with the top switch as the most significant bit. Switch positions are
        restored afterwards.
        """
        switches, lamps = self.terminals(layout)
        if not switches:
            raise ValueError("Add at least one SWITCH (an input) to the board")
        if not lamps:
            raise ValueError("Add at least one LAMP (an output) to the board")
        if len(switches) > max_inputs:
            raise ValueError(f"{len(switches)} inputs is too many for a table "
                             f"(the limit is {max_inputs})")
        saved = [s.state for s in switches]
        rows = []
        try:
            for combo in itertools.product([False, True], repeat=len(switches)):
                for switch, value in zip(switches, combo):
                    switch.state = value
                memo = {}
                rows.append((combo, tuple(l.evaluate_all(memo)[0] for l in lamps)))
        finally:
            for switch, state in zip(switches, saved):
                switch.state = state
        return [s.name for s in switches], [l.name for l in lamps], rows

    def evaluate_all(self):
        """{node id: [output values]} for every node."""
        memo = {}
        return {n.id: n.evaluate_all(memo) for n in self.nodes.values()}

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
        for e in data["nodes"]:
            dst = circuit.nodes[e["id"]]
            for slot, ref in enumerate(e["inputs"]):
                if ref is None:
                    continue
                src_id, pin = (ref, 0) if isinstance(ref, int) else ref
                circuit.connect(circuit.nodes[src_id], dst, slot, pin)
        return circuit, layout
