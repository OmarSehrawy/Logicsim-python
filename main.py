"""Logic layer of the gate simulator.

Nothing in this file knows about tkinter or drawing. The GUI (view.py) only
talks to it through `Circuit` and the node classes below.
"""


class base_gate():
    kind = "BASE"
    max_inputs = 2

    def __init__(self, name):
        self.name = name
        self.id = None
        # One slot per input pin. A slot holds the node feeding it, or None.
        self.inputs = [None] * self.max_inputs
        self._evaluating = False

    def add_input(self, input_gate, slot=None):
        """Plug `input_gate` into `slot` (or the first free slot)."""
        if slot is None:
            if None not in self.inputs:
                raise ValueError(f"{self.name} has no free input")
            slot = self.inputs.index(None)
        if not 0 <= slot < self.max_inputs:
            raise ValueError(f"{self.name} has no input slot {slot}")
        self.inputs[slot] = input_gate
        return slot

    def remove_input(self, slot):
        self.inputs[slot] = None

    def compute(self, values):
        """Boolean function of the gate. `values` has one bool per input slot."""
        raise NotImplementedError("Subclasses should implement this method.")

    def evaluate(self):
        # Unconnected inputs read as False.
        if self._evaluating:
            raise RuntimeError("Feedback loop detected")
        self._evaluating = True
        try:
            values = [bool(src.evaluate()) if src else False for src in self.inputs]
            return bool(self.compute(values))
        finally:
            self._evaluating = False


# ---------------------------------------------------------------- gates

class AndGate(base_gate):
    kind = "AND"

    def compute(self, values):
        return all(values)


class OrGate(base_gate):
    kind = "OR"

    def compute(self, values):
        return any(values)


class NotGate(base_gate):
    kind = "NOT"
    max_inputs = 1

    def compute(self, values):
        return not values[0]


class NandGate(base_gate):
    kind = "NAND"

    def compute(self, values):
        return not all(values)


class NorGate(base_gate):
    kind = "NOR"

    def compute(self, values):
        return not any(values)


class XorGate(base_gate):
    kind = "XOR"

    def compute(self, values):
        return sum(values) % 2 == 1


class XnorGate(base_gate):
    kind = "XNOR"

    def compute(self, values):
        return sum(values) % 2 == 0


# ------------------------------------------------- sources and sinks

class Switch(base_gate):
    """Manual input: click it in the GUI to flip between 0 and 1."""
    kind = "SWITCH"
    max_inputs = 0

    def __init__(self, name):
        super().__init__(name)
        self.state = False

    def toggle(self):
        self.state = not self.state

    def compute(self, values):
        return self.state


class Lamp(base_gate):
    """Output indicator: lit when its input is 1."""
    kind = "LAMP"
    max_inputs = 1

    def compute(self, values):
        return values[0]


GATE_TYPES = [AndGate, OrGate, NotGate, NandGate, NorGate, XorGate, XnorGate]
NODE_TYPES = {cls.kind: cls for cls in GATE_TYPES + [Switch, Lamp]}
GATE_KINDS = [cls.kind for cls in GATE_TYPES]


# -------------------------------------------------------------- circuit

class Circuit:
    """A set of nodes plus the wires between them (wires live in node.inputs)."""

    def __init__(self):
        self.nodes = {}
        self._next_id = 1

    def add(self, kind, node_id=None):
        node_id = node_id or self._next_id
        self._next_id = max(self._next_id, node_id + 1)
        node = NODE_TYPES[kind](f"{kind}{node_id}")
        node.id = node_id
        self.nodes[node_id] = node
        return node

    def remove(self, node):
        self.nodes.pop(node.id, None)
        for other in self.nodes.values():
            for slot, src in enumerate(other.inputs):
                if src is node:
                    other.inputs[slot] = None

    def connect(self, src, dst, slot):
        if src is dst or self._depends_on(src, dst):
            raise ValueError("That wire would create a feedback loop")
        dst.add_input(src, slot)

    def disconnect(self, dst, slot):
        dst.remove_input(slot)

    def _depends_on(self, node, target):
        return any(s is target or (s and self._depends_on(s, target))
                   for s in node.inputs)

    # --- persistence (positions belong to the view, so they are passed in)

    def to_dict(self, layout):
        nodes = []
        for n in self.nodes.values():
            entry = {
                "id": n.id,
                "kind": n.kind,
                "inputs": [s.id if s else None for s in n.inputs],
                "x": layout[n.id][0],
                "y": layout[n.id][1],
            }
            if isinstance(n, Switch):
                entry["state"] = n.state
            nodes.append(entry)
        return {"nodes": nodes}

    @classmethod
    def from_dict(cls, data):
        circuit, layout = cls(), {}
        for e in data["nodes"]:
            node = circuit.add(e["kind"], e["id"])
            layout[node.id] = [e["x"], e["y"]]
            if isinstance(node, Switch):
                node.state = bool(e.get("state", False))
        for e in data["nodes"]:
            dst = circuit.nodes[e["id"]]
            for slot, src_id in enumerate(e["inputs"]):
                if src_id is not None:
                    circuit.connect(circuit.nodes[src_id], dst, slot)
        return circuit, layout
