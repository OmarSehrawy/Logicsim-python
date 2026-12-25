"""Truth tables, state diagrams and K-map minimisation."""
import itertools

from .parts import (
    BufferGate,
    ClockGate,
    RamGate,
    RegisterGate,
    SignalGenGate,
    Switch,
    _FlipFlop,
)


# ------------------------------------------------- K-map minimisation

def minimize(n_vars, ones):
    """Smallest sum-of-products cover of the minterms `ones` (up to 4 variables).

    Returns (value, mask) implicants; mask bits mark variables that drop out.
    """
    ones = set(ones)
    terms, primes = {(m, 0) for m in ones}, set()
    while terms:
        used, merged = set(), set()
        for a, b in itertools.combinations(terms, 2):
            diff = a[0] ^ b[0]
            if a[1] == b[1] and bin(diff).count("1") == 1:
                merged.add((a[0] & ~diff, a[1] | diff))
                used.update((a, b))
        primes |= terms - used
        terms = merged
    covers = {p: {m for m in ones if m & ~p[1] == p[0]} for p in primes}
    # prefer large groups, so ties go to the terms with fewest literals
    ordered = sorted(primes, key=lambda p: (-len(covers[p]), p))
    chosen = [p for p in ordered
              if any(all(m not in covers[q] for q in ordered if q != p) for m in covers[p])]
    left = ones - {m for p in chosen for m in covers[p]}
    rest = [p for p in ordered if p not in chosen and covers[p] & left]
    for size in range(len(rest) + 1):
        options = [c for c in itertools.combinations(rest, size)
                   if left <= {m for p in c for m in covers[p]}]
        if options:
            best = min(options, key=lambda c: sum(n_vars - bin(p[1]).count("1") for p in c))
            return chosen + list(best)
    return chosen


def term_text(implicant, names):
    """One product term; the first name is the most significant bit."""
    value, mask = implicant
    parts = []
    for i, name in enumerate(names):
        bit = 1 << (len(names) - 1 - i)
        if not mask & bit:
            parts.append(name if value & bit else name + "'")
    return "\u00b7".join(parts) or "1"


class CircuitAnalysis:
    """Whole-circuit analysis, mixed into Circuit."""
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
        sim, _ = type(self).from_dict(self.to_dict(layout), self.library)
        nodes = sorted(sim.nodes.values(), key=lambda n: (layout[n.id][1], layout[n.id][0]))
        memory = [n for n in nodes if isinstance(n, (_FlipFlop, RegisterGate, BufferGate))]
        clocks = [n for n in nodes if isinstance(n, ClockGate)]
        inputs = [n for n in nodes if isinstance(n, (Switch, SignalGenGate))]
        buffers = [n for n in memory if isinstance(n, BufferGate)]
        if any(isinstance(n, RamGate) for n in memory):
            raise ValueError("RAM has too many possible states for a state diagram")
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
