# Changelog

All notable changes to Logic Gate Simulator are documented in this file.

## [v3.0.0] - 2026-12-23

### Added
- **Sequential circuit engine (`logic.py`)**:
  - Introduced `SequentialGate` base class so stateful components return stored state without recursing into inputs, safely allowing feedback loops through sequential elements while still rejecting combinational-only loops.
  - Added two-phase sampling/committing (`settle()`, `step_buffers()`, `step_all()`, `reset_state()`) with bounded delta-cycle settling (up to 32 iterations) to avoid race conditions on simultaneously clocked components and support ripple-clocked chains.
  - Updated `reset_state()` to synchronize `prev_clk` on edge-triggered nodes to initial clock line levels so `~Q`-chained ripple counters start cleanly at `0000`.
  - Full JSON persistence, Undo/Redo, and Copy/Paste support for all sequential configuration and runtime state.
- **Sequential & timing components (`logic.py`, `view.py`)**:
  - `CLOCK`: Square-wave generator with adjustable frequency (**0.05–100 Hz**, 50% duty cycle) and live square-wave visual indicator.
  - `SIGNAL GEN`: Binary signal generator with editable `0`/`1` bit pattern, adjustable tick rate (**0.05–100 Hz**), **Loop** / one-shot mode, and highlighted scrolling bit window.
  - `BUFFER`: Next-cycle delay buffer/register (**1–8 bits** via **Set Bits**) capturing `D` on each cycle tick (`Run` at the toolbar **Cycle Hz** rate or `Step`).
  - `REGISTER`: Rising-edge-triggered register (**1–8 bits** via **Set Bits**) with `D`, `CLK`, and async active-high `RST`.
  - **Flip-Flops & Latches** (all with `Q` and `~Q` outputs and schematic clock triangles on `CLK` pins):
    - `SR LATCH` (level-sensitive NOR latch)
    - `D LATCH` (gated transparent latch)
    - `SR FF` (positive-edge-triggered)
    - `D FF` (positive-edge-triggered)
    - `JK FF` (positive-edge-triggered, `J=K=1` toggles)
    - `T FF` (positive-edge-triggered toggle)
- **Simulation toolbar & configuration dialogs (`view.py`)**:
  - Added **Config Hz**, **Run / Pause**, **Step**, **Reset**, **Cycle Hz** spinbox, and cycle counter (`C: N`) to the toolbar.
  - Added `ClockDialog` and `SignalGenDialog` (with presets and live period/duration previews), double-click configure, and right-click actions for clocks, signal generators, buffers, registers, and flip-flops.
  - Extended the **Input** tool to manually toggle `CLOCK` and step `SIGNAL GEN` nodes and immediately settle flip-flops/latches on switch/button interactions.
- **Trace Connection tool (`icons.py`, `view.py`)**:
  - Added light and dark toolbar icons and the **Trace Connection** tool next to **Input**.
  - Clicking a wire, pin, or component highlights the active net (gold/amber), upstream driver cone (blue/cyan), and downstream fan-out (orange), dimming unrelated wires and stopping cleanly at sequential boundaries. Displays live value and load details in the status bar.
- **Sequential demo templates (`view.py`)**:
  - **D Flip-Flop Toggle (÷2)**
  - **4-Bit Ripple Counter (JK FF)**
  - **4-Stage Buffer Pipeline**
  - **7-Segment Counter (0–9)**: Mod-10 BCD counter driving a minimized built-in-gate BCD-to-7-segment decoder and `7-SEGMENT` display, cycling `0 → 9 → 0`.

### Changed
- **Default theme**: Application now always starts in **Dark Mode**.
- **Version**: Bumped from `v2` to `v3` (`LogicGateSimulator-v3.exe`, window title, and `README.md`).

## [v2] - Previous release

- Combinational logic gate simulator with basic/compound gates, parametric adders/encoders/decoders/mux/demux, custom gates, A\* wire routing, probes, annotations, undo/redo, copy/paste, truth table, and JSON save/load.
