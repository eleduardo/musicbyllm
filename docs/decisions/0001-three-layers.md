# ADR-0001: Three layers: AI, Glue, Driver
- **Status:** accepted · 2026-11-28
## Context
The first version mixed preset generation, storage, a backend and a Pi daemon. It was hard to change any part of it.
## Decision
Split the system into an **AI layer** (proposes presets; no side effects), a **Glue layer** (library, set lists, session; the only layer that stores and acts) and a **Driver layer** (one device protocol each). They communicate only through the per-device preset schema and the `Driver` interface.
## Consequences
- AI output is always validated before use.
- The live path has no model dependency.
- Each layer can be tested on its own.
