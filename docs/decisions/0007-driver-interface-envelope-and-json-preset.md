# ADR-0007: Driver interface is a typed envelope carrying an opaque JSON preset
- **Status:** accepted · 2026-11-28
## Context
The glue must drive very different devices (ADR-0002) through bindings in several languages (ADR-0005). Making every message "just JSON" is simple, but it loses reliable matching of events. A fully typed per-device API would leak device parameters into the glue and into every binding.
## Decision
- The **preset** is a JSON document, valid against the device schema. It is **opaque to the glue**, which reads only `meta.schema` to route it.
- **Commands and events** are a small, closed, typed set shared by all drivers:
  - commands: `capabilities`, `apply(Full|Diff)`, `set(path, value)`, `select`, `write_slot`, `read_state`, `feed`, `tick`
  - events: `Identity`, `StateRead`, `SlotChanged`, `Done`, `Timeout`, `ProtocolError`
- **Frames** are raw bytes, passed through by the glue without inspection.
- **The driver validates at entry**, returns field-level errors, and owns schema versioning and migration.
- **Live tweaks** use `Diff` or `set`, never `Full`.

The full definition is in `docs/architecture/layer-driver.md`.
## Consequences
- Adding a device or changing a schema needs no glue or binding changes.
- The FFI surface is strings, bytes and a few records.
- Event-driven glue logic (write-ahead slots, re-reads, disconnects) can rely on typed matching.
- Drivers must ship field-level validation and a version list.
