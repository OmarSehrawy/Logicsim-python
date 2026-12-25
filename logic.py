"""Logic layer of the gate simulator.

Run this file to start the app. The logic classes below do no drawing: the
GUI (the gui package) talks to them through `Circuit`, `Library` and the
node classes.
"""
import itertools
import json

# Picker categories for the built-in parts (custom parts add their own).
BUILTIN_CATEGORIES = [
    ("Basic Gates", ["AND", "OR", "NOT"]),
    ("Compound Gates", ["NAND", "NOR", "XOR", "XNOR"]),
    ("Adders", ["HALF ADDER", "FULL ADDER", "ALU"]),
    ("Encoding", ["ENCODER", "DECODER", "7SEG ENCODER", "7SEG DECODER"]),
    ("Multiplexing", ["MUX", "DEMUX"]),
    ("Sequential", ["CLOCK", "SIGNAL GEN", "BUFFER", "REGISTER", "COUNTER"]),
    ("Flip-Flops", ["SR LATCH", "D LATCH", "SR FF", "D FF", "JK FF", "T FF"]),
    ("Input / Output", ["SWITCH", "BUTTON", "LAMP", "7-SEGMENT"]),
]


class base_gate():
    kind = "BASE"
    max_inputs = 2
    n_outputs = 1          # output pins that can be wired to something
    is_sequential = False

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


class ALU(ParametricGate):
    """N-bit ALU. S1 S0: 00 = A+B, 01 = A-B, 10 = A AND B, 11 = A OR B.

    Flags: Z = result is zero, C = carry out (for SUB, 1 means no borrow),
    N = top bit of the result, V = signed overflow. C and V are 0 for AND/OR.
    """
    kind = "ALU"
    min_bits, max_bits, default_bits = 1, 8, 4
    bits_label = "Bits per operand"

    def pins(self, n):
        return (
            [f"A{i}" for i in range(n)] + [f"B{i}" for i in range(n)] + ["S0", "S1"],
            [f"Y{i}" for i in range(n)] + ["Z", "C", "N", "V"],
        )

    def compute(self, values):
        n = self.bits
        mask, sign = (1 << n) - 1, 1 << (n - 1)
        a, b = _to_int(values[:n]), _to_int(values[n:2 * n])
        s0, s1 = bool(values[2 * n]), bool(values[2 * n + 1])
        carry = overflow = False
        if s1:
            result = a | b if s0 else a & b
        else:
            operand = b ^ mask if s0 else b       # SUB is A + ~B + 1
            total = a + operand + int(s0)
            result = total & mask
            carry = total > mask
            overflow = bool(~(a ^ operand) & (a ^ result) & sign)
        return ([bool((result >> i) & 1) for i in range(n)]
                + [result == 0, carry, bool(result & sign), overflow])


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


# ------------------------------------------------ sequential circuits

MIN_FREQ_HZ = 0.05
MAX_FREQ_HZ = 100.0


def _clamp_freq(freq):
    val = float(freq)
    if val != val or not (MIN_FREQ_HZ <= val <= MAX_FREQ_HZ):
        raise ValueError(f"Frequency must be between {MIN_FREQ_HZ} and {MAX_FREQ_HZ} Hz")
    return val


def _clean_pattern(pattern):
    cleaned = "".join(ch for ch in str(pattern) if ch not in " \t\n\r_,")
    if not cleaned:
        raise ValueError("Bit pattern cannot be empty")
    if any(ch not in "01" for ch in cleaned):
        raise ValueError("Bit pattern can only contain 0 and 1")
    return cleaned


class SequentialGate(base_gate):
    """Base class for stateful nodes whose outputs depend on stored state.

    Because `evaluate_all` returns stored state instead of recursing into
    inputs, sequential nodes break combinational feedback loops safely.
    """
    is_sequential = True

    def output_state(self):
        raise NotImplementedError("Subclasses should implement this method.")

    def evaluate_all(self, memo=None):
        memo = {} if memo is None else memo
        if id(self) in memo:
            return memo[id(self)]
        result = self.output_state()
        memo[id(self)] = result
        return result

    def reset(self):
        pass

    def sample_cycle(self, values):
        pass

    def commit_cycle(self):
        return False

    def sample_settle(self, values):
        pass

    def commit_settle(self):
        return False


class ClockGate(SequentialGate):
    """Square-wave clock generator with adjustable frequency in Hz."""
    kind = "CLOCK"
    max_inputs = 0
    n_outputs = 1

    def __init__(self, name, frequency=1.0):
        super().__init__(name)
        self.frequency = _clamp_freq(frequency)
        self.state = False

    def half_period(self):
        return 1.0 / (2.0 * self.frequency)

    def set_frequency(self, frequency):
        self.frequency = _clamp_freq(frequency)

    def toggle(self):
        self.state = not self.state

    def reset(self):
        self.state = False

    def output_state(self):
        return [bool(self.state)]


class SignalGenGate(SequentialGate):
    """Binary signal generator outputting a configurable bit sequence at a given Hz."""
    kind = "SIGNAL GEN"
    max_inputs = 0
    n_outputs = 1

    def __init__(self, name, pattern="1010", frequency=1.0, loop=True):
        super().__init__(name)
        self.pattern = _clean_pattern(pattern)
        self.frequency = _clamp_freq(frequency)
        self.loop = bool(loop)
        self.index = 0
        self.done = False
        self.state = self.pattern[0] == "1"

    def period(self):
        return 1.0 / self.frequency

    def set_config(self, pattern, frequency, loop=True):
        self.pattern = _clean_pattern(pattern)
        self.frequency = _clamp_freq(frequency)
        self.loop = bool(loop)
        self.reset()

    def step(self):
        if self.done:
            self.state = False
            return False
        prev = self.state
        nxt = self.index + 1
        if nxt >= len(self.pattern):
            if self.loop:
                self.index = 0
                self.state = self.pattern[0] == "1"
            else:
                self.done = True
                self.state = False
        else:
            self.index = nxt
            self.state = self.pattern[self.index] == "1"
        return self.state != prev

    def reset(self):
        self.index = 0
        self.done = False
        self.state = self.pattern[0] == "1"

    def output_state(self):
        return [bool(self.state)]


class BufferGate(ParametricGate, SequentialGate):
    """Next-cycle buffer/register (1-8 bits).

    Captures D inputs on each cycle tick (Step button or Run cycle rate) and
    presents them on Q during the next cycle.
    """
    kind = "BUFFER"
    min_bits, max_bits, default_bits = 1, 8, 1
    bits_label = "Width (bits)"
    _pin_aliases = {"D": "D0", "D0": "D", "Q": "Q0", "Q0": "Q"}

    def __init__(self, name, bits=None):
        self.state = []
        self._pending = None
        super().__init__(name, bits)

    def pins(self, n):
        if n == 1:
            return ("D",), ("Q",)
        return [f"D{i}" for i in range(n)], [f"Q{i}" for i in range(n)]

    def configure(self, bits):
        super().configure(bits)
        old = list(getattr(self, "state", []))
        self.state = [old[i] if i < len(old) else False for i in range(bits)]
        self._pending = None

    def output_state(self):
        return list(self.state)

    def sample_cycle(self, values):
        self._pending = [bool(v) for v in values]

    def commit_cycle(self):
        if self._pending is None:
            return False
        changed = self._pending != self.state
        self.state = self._pending
        self._pending = None
        return changed

    def reset(self):
        self.state = [False] * self.bits
        self._pending = None


class RegisterGate(ParametricGate, SequentialGate):
    """Edge-triggered register (1-8 bits) with rising-edge CLK and async RST."""
    kind = "REGISTER"
    min_bits, max_bits, default_bits = 1, 8, 1
    bits_label = "Width (bits)"
    _pin_aliases = {"D": "D0", "D0": "D", "Q": "Q0", "Q0": "Q"}

    def __init__(self, name, bits=None):
        self.state = []
        self.prev_clk = False
        self._pending = None
        super().__init__(name, bits)

    def pins(self, n):
        if n == 1:
            return ("D", "CLK", "RST"), ("Q",)
        return [f"D{i}" for i in range(n)] + ["CLK", "RST"], [f"Q{i}" for i in range(n)]

    def configure(self, bits):
        super().configure(bits)
        old = list(getattr(self, "state", []))
        self.state = [old[i] if i < len(old) else False for i in range(bits)]
        self._pending = None

    def output_state(self):
        return list(self.state)

    def sample_settle(self, values):
        n = self.bits
        d_vals = [bool(v) for v in values[:n]]
        clk = bool(values[n])
        rst = bool(values[n + 1])
        if rst:
            new_state = [False] * n
        elif clk and not self.prev_clk:
            new_state = d_vals
        else:
            new_state = list(self.state)
        self._pending = (new_state, clk)

    def commit_settle(self):
        if self._pending is None:
            return False
        new_state, clk = self._pending
        self._pending = None
        self.prev_clk = clk
        changed = new_state != self.state
        self.state = new_state
        return changed

    def reset(self):
        self.state = [False] * self.bits
        self.prev_clk = False
        self._pending = None


# ------------------------------------------- 7-segment blocks and counter

# Lit segments for the hex digits 0-F.
SEGMENT_DIGITS = ("ABCDEF", "BC", "ABDEG", "ABCDG", "BCFG", "ACDFG", "ACDEFG",
                  "ABC", "ABCDEFG", "ABCDFG", "ABCEFG", "CDEFG", "ADEF",
                  "BCDEG", "ADEFG", "AEFG")


class SevenSegDecoder(base_gate):
    """4-bit value (D0 = least significant) -> segments A-G, showing 0-F."""
    kind = "7SEG DECODER"
    input_names = ("D0", "D1", "D2", "D3")
    output_names = tuple("ABCDEFG")
    max_inputs = 4
    n_outputs = 7

    def compute(self, values):
        lit = SEGMENT_DIGITS[_to_int(values)]
        return [seg in lit for seg in self.output_names]


class SevenSegEncoder(base_gate):
    """Segments A-G -> 4-bit value. V=0 (and value 0) if no digit matches."""
    kind = "7SEG ENCODER"
    input_names = tuple("ABCDEFG")
    output_names = ("D0", "D1", "D2", "D3", "V")
    max_inputs = 7
    n_outputs = 5

    def compute(self, values):
        lit = "".join(n for n, v in zip(self.input_names, values) if v)
        valid = lit in SEGMENT_DIGITS
        digit = SEGMENT_DIGITS.index(lit) if valid else 0
        return [bool((digit >> i) & 1) for i in range(4)] + [valid]


class CounterGate(RegisterGate):
    """Binary up-counter (1-8 bits): counts rising CLK edges, async RST."""
    kind = "COUNTER"
    default_bits = 4
    _pin_aliases = {"Q": "Q0", "Q0": "Q"}

    def pins(self, n):
        return ("CLK", "RST"), (["Q"] if n == 1 else [f"Q{i}" for i in range(n)])

    def sample_settle(self, values):
        clk, rst = bool(values[0]), bool(values[1])
        count = _to_int(self.state)
        if rst:
            count = 0
        elif clk and not self.prev_clk:
            count += 1
        self._pending = ([bool((count >> i) & 1) for i in range(self.bits)], clk)


class _FlipFlop(SequentialGate):
    """Shared base for latches and flip-flops with Q and ~Q outputs."""
    output_names = ("Q", "~Q")
    n_outputs = 2
    edge_triggered = True

    def __init__(self, name):
        self.max_inputs = len(self.input_names)
        super().__init__(name)
        self.q = False
        self.q_bar = True
        self.prev_clk = False
        self._pending = None

    def output_state(self):
        return [bool(self.q), bool(self.q_bar)]

    def _next_pair(self, values):
        raise NotImplementedError("Subclasses should implement this method.")

    def sample_settle(self, values):
        self._pending = self._next_pair(values)

    def commit_settle(self):
        if self._pending is None:
            return False
        nq, nqb, clk = self._pending
        self._pending = None
        self.prev_clk = clk
        changed = (nq != self.q) or (nqb != self.q_bar)
        self.q, self.q_bar = nq, nqb
        return changed

    def reset(self):
        self.q = False
        self.q_bar = True
        self.prev_clk = False
        self._pending = None


class SRLatch(_FlipFlop):
    """Level-sensitive SR latch (NOR behavior: S=R=1 drives both outputs 0)."""
    kind = "SR LATCH"
    input_names = ("S", "R")
    edge_triggered = False

    def _next_pair(self, values):
        s, r = bool(values[0]), bool(values[1])
        if s and r:
            return False, False, False
        if s:
            return True, False, False
        if r:
            return False, True, False
        return self.q, self.q_bar, False


class DLatch(_FlipFlop):
    """Gated D latch: transparent when EN=1, holds when EN=0."""
    kind = "D LATCH"
    input_names = ("D", "EN")
    edge_triggered = False

    def _next_pair(self, values):
        d, en = bool(values[0]), bool(values[1])
        if en:
            return d, not d, False
        return self.q, self.q_bar, False


class SRFlipFlop(_FlipFlop):
    """Positive-edge-triggered SR flip-flop."""
    kind = "SR FF"
    input_names = ("S", "CLK", "R")

    def _next_pair(self, values):
        s, clk, r = bool(values[0]), bool(values[1]), bool(values[2])
        if clk and not self.prev_clk:
            if s and r:
                return False, False, clk
            if s:
                return True, False, clk
            if r:
                return False, True, clk
        return self.q, self.q_bar, clk


class DFlipFlop(_FlipFlop):
    """Positive-edge-triggered D flip-flop."""
    kind = "D FF"
    input_names = ("D", "CLK")

    def _next_pair(self, values):
        d, clk = bool(values[0]), bool(values[1])
        if clk and not self.prev_clk:
            return d, not d, clk
        return self.q, self.q_bar, clk


class JKFlipFlop(_FlipFlop):
    """Positive-edge-triggered JK flip-flop (J=K=1 toggles)."""
    kind = "JK FF"
    input_names = ("J", "CLK", "K")

    def _next_pair(self, values):
        j, clk, k = bool(values[0]), bool(values[1]), bool(values[2])
        if clk and not self.prev_clk:
            if j and k:
                return not self.q, self.q, clk
            if j:
                return True, False, clk
            if k:
                return False, True, clk
        return self.q, self.q_bar, clk


class TFlipFlop(_FlipFlop):
    """Positive-edge-triggered T (toggle) flip-flop."""
    kind = "T FF"
    input_names = ("T", "CLK")

    def _next_pair(self, values):
        t, clk = bool(values[0]), bool(values[1])
        if clk and not self.prev_clk and t:
            return not self.q, self.q, clk
        return self.q, self.q_bar, clk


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
SEQUENTIAL_TYPES = [
    ClockGate, SignalGenGate, BufferGate, RegisterGate, CounterGate,
    SRLatch, DLatch, SRFlipFlop, DFlipFlop, JKFlipFlop, TFlipFlop,
]
NODE_TYPES = {
    cls.kind: cls
    for cls in GATE_TYPES + [
        HalfAdder, FullAdder, ALU, Decoder, Encoder, Mux, Demux,
        SevenSegDecoder, SevenSegEncoder,
    ] + SEQUENTIAL_TYPES + [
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

    def state_diagram(self, layout, max_inputs=6, max_states=64):
        """Explore every state reachable from reset.

        Inputs are SWITCHes, BUTTONs and SIGNAL GENs. One transition is one
        pulse of all CLOCKs (and one BUFFER cycle); a circuit with only
        latches just settles. Works on a copy, so the board is not touched.

        Returns (state bit names, input names, state labels, edges), where
        state 0 is the reset state and edges maps (from, to) to the list of
        input bit strings causing that transition.
        """
        sim, _ = Circuit.from_dict(self.to_dict(layout), self.library)
        nodes = sorted(sim.nodes.values(), key=lambda n: (layout[n.id][1], layout[n.id][0]))
        memory = [n for n in nodes if isinstance(n, (_FlipFlop, RegisterGate, BufferGate))]
        clocks = [n for n in nodes if isinstance(n, ClockGate)]
        inputs = [n for n in nodes if isinstance(n, (Switch, SignalGenGate))]
        buffers = [n for n in memory if isinstance(n, BufferGate)]
        if not memory:
            raise ValueError("Add a flip-flop, latch, register, counter or buffer first")
        if not clocks and any(isinstance(n, RegisterGate)
                              or (isinstance(n, _FlipFlop) and n.edge_triggered) for n in memory):
            raise ValueError("Edge-triggered parts need a CLOCK to drive the state diagram")
        if len(inputs) > max_inputs:
            raise ValueError(f"{len(inputs)} inputs is too many (the limit is {max_inputs})")

        def snapshot():
            return tuple((n.q, n.q_bar) if isinstance(n, _FlipFlop) else tuple(n.state)
                         for n in memory)

        def restore(state):
            for n, value in zip(memory, state):
                if isinstance(n, _FlipFlop):
                    n.q, n.q_bar = value
                else:
                    n.state = list(value)

        def sync_clocks():
            values = sim.evaluate_all()
            for n in memory:
                if "CLK" in getattr(n, "input_names", ()):
                    slot = n.input_names.index("CLK")
                    src = n.inputs[slot]
                    n.prev_clk = bool(src and values[src.id][n.input_pins[slot]])

        def label(state):
            parts = []
            for n, value in zip(memory, state):
                if isinstance(n, _FlipFlop):
                    q, q_bar = value
                    parts.append(str(int(q)) if q != q_bar else "X")
                else:                       # most significant bit first
                    parts.append("".join(str(int(v)) for v in reversed(value)))
            return " ".join(parts)

        sim.reset_state()
        states = [snapshot()]
        index, edges = {states[0]: 0}, {}
        for i, state in enumerate(states):            # grows while we walk it
            for combo in itertools.product([False, True], repeat=len(inputs)):
                restore(state)
                for n, value in zip(inputs, combo):
                    n.state = value
                for n in clocks:
                    n.state = False
                sync_clocks()
                sim.settle()                          # latches and async resets
                if buffers:
                    values = sim.evaluate_all()
                    for n in buffers:
                        n.sample_cycle([bool(s and values[s.id][p])
                                        for s, p in zip(n.inputs, n.input_pins)])
                for n in clocks:
                    n.state = True
                for n in buffers:
                    n.commit_cycle()
                sim.settle()
                for n in clocks:
                    n.state = False
                sim.settle()
                result = snapshot()
                if result not in index:
                    if len(states) >= max_states:
                        raise ValueError(f"More than {max_states} states: too many to draw")
                    index[result] = len(states)
                    states.append(result)
                edges.setdefault((i, index[result]), []).append(
                    "".join(str(int(v)) for v in combo))
        return ([n.name for n in memory], [n.name for n in inputs],
                [label(s) for s in states], edges)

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
                    node.state = [saved[i] if i < len(saved) else False for i in range(node.bits)]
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


def main():
    # Imported here because the GUI itself imports this module.
    from gui.app import App
    App().mainloop()


if __name__ == "__main__":
    main()
