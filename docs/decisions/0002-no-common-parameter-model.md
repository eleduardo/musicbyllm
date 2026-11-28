# ADR-0002: No common parameter model across devices
- **Status:** accepted · 2026-11-28
## Context
The Katana (fixed address map, G/R/Y variations, 7 slots) and the POD Express (slot/model records, many presets) differ fundamentally. A shared "gain/EQ/drive" model would lose features and invite lossy translation.
## Decision
Each device has its own preset schema. The portable part of a song is its **intent** (natural-language description). A preset for another device is regenerated from the intent by the AI layer, never translated parameter by parameter.
## Consequences
Adding a device requires its own schema and skill reference. Songs can hold presets for many devices.
