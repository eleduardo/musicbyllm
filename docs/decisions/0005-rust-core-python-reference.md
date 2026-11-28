# ADR-0005: Rust production core, Python reference drivers
- **Status:** proposed · 2026-11-28
## Context
Several hosts (Swift, Kotlin, possibly WASM) need the drivers and the glue logic. Maintaining N languages × M devices multiplies every spec fix.
## Decision
One production core in Rust (`core/`), exposed via UniFFI (Swift/Kotlin) and optionally WASM. The Python drivers in `modelers/*/reference` stay as the executable reference and test oracle.
## Consequences
- Conformance is checked across both implementations.
- MicroPython and other ports are out of scope unless a new ADR changes that.
