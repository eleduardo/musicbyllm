# ADR-0003: Drivers are sans-IO
- **Status:** accepted · 2026-11-28
## Context
Drivers must run on iPad (CoreMIDI), Android, desktop, Linux and possibly in a browser. Each platform does MIDI I/O differently.
## Decision
Drivers are pure state machines (preset → frames, frames → events) with no ports, threads or sleeps. The host supplies transport, pacing and timeouts.
## Consequences
- Drivers are fully testable from captured frames.
- One core works on every platform.
- Each host needs a thin transport adapter.
