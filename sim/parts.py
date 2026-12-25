"""Every part: gates, arithmetic, memory, buses, flip-flops and terminals."""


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

    def in_width(self, slot):
        return 1               # more than 1 means the pin takes a bus

    def out_width(self, pin):
        return 1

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


# ------------------------------------------------- memory and buses

class RamGate(RegisterGate):
    """RAM with 2^bits words of 4 bits each and a clocked (synchronous) port.

    On a rising CLK edge: if WE is 1, D is written to the address, then Q
    shows the word at that address.
    """
    kind = "RAM"
    min_bits, max_bits, default_bits = 1, 8, 4
    bits_label = "Address bits"
    data_bits = 4
    _pin_aliases = {}

    def __init__(self, name, bits=None):
        self.memory = []
        super().__init__(name, bits)

    def pins(self, n):
        return ([f"A{i}" for i in range(n)] + [f"D{i}" for i in range(self.data_bits)]
                + ["WE", "CLK"], [f"Q{i}" for i in range(self.data_bits)])

    def configure(self, bits):
        ParametricGate.configure(self, bits)
        self.memory = (self.memory + [0] * 2 ** bits)[:2 ** bits]
        self.state = (list(self.state) + [False] * self.data_bits)[:self.data_bits]
        self._pending = None

    def sample_settle(self, values):
        n = self.bits
        address = _to_int(values[:n])
        we, clk = bool(values[-2]), bool(values[-1])
        state, write = list(self.state), None
        if clk and not self.prev_clk:
            word = self.memory[address]
            if we:
                word = _to_int(values[n:n + self.data_bits])
                write = (address, word)
            state = [bool(word >> i & 1) for i in range(self.data_bits)]
        self._pending = (state, clk, write)

    def commit_settle(self):
        if self._pending is None:
            return False
        state, clk, write = self._pending
        self._pending, self.prev_clk = None, clk
        if write:
            self.memory[write[0]] = write[1]
        changed, self.state = state != self.state, state
        return changed

    def reset(self):
        self.memory = [0] * 2 ** self.bits
        self.state = [False] * self.data_bits
        self.prev_clk, self._pending = False, None


class BusMergeGate(ParametricGate):
    """Packs single wires into one bus wire. A bus value is an int."""
    kind = "BUS MERGE"
    min_bits, max_bits, default_bits = 2, 8, 4
    bits_label = "Bus width"

    def pins(self, n):
        return [f"I{i}" for i in range(n)], ["BUS"]

    def out_width(self, pin):
        return self.bits

    def compute(self, values):
        return [_to_int(values)]


class BusSplitGate(ParametricGate):
    """Splits a bus wire back into single wires."""
    kind = "BUS SPLIT"
    min_bits, max_bits, default_bits = 2, 8, 4
    bits_label = "Bus width"

    def pins(self, n):
        return ["BUS"], [f"O{i}" for i in range(n)]

    def in_width(self, slot):
        return self.bits

    def compute(self, values):
        word = int(values[0])
        return [bool(word >> i & 1) for i in range(self.bits)]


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
        SevenSegDecoder, SevenSegEncoder, RamGate, BusMergeGate, BusSplitGate,
    ] + SEQUENTIAL_TYPES + [
        Switch, ButtonSwitch, Lamp, SevenSegment,
    ]
}


GATE_KINDS = [cls.kind for cls in GATE_TYPES]
