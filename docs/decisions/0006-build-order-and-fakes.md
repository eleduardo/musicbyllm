# ADR-0006: Build order, and developing each layer against fakes
- **Status:** accepted · 2026-11-28
## Context
The highest uncertainty is in the AI layer: is the tone any good? Each layer should be workable without the other two, and integration should not be left to the end.
## Decision
1. Build order: **Contract** (schema) → **Tooling** (Python reference `apply`, device simulator, `tonelab`) → **AI layer** → **production Driver** (Rust) → **Glue**.
2. Each layer is developed against fakes of its neighbours:
   - AI: the simulator and the Python reference
   - Driver: captures, test vectors and the Python oracle
   - Glue: a fake driver and fixture presets
3. `tonelab` stays a single-song dev harness, not the glue layer, and serves as a continuous end-to-end check in Python.
## Consequences
- The Python reference drivers and simulators are first-class, maintained code, not throwaway.
- The real amp is needed only for listening and for hardware-verification captures.
- The glue layer's hard problems (write-ahead slots, disconnects) are designed last, on top of tested drivers.
