# Glue layer

> **Summary:** Two modules. The **library** (songs, presets, set lists) is pure data with no hardware. The **session** (active device, apply, set list strategy, footswitch input) uses drivers through the `Driver` interface. It is the only layer that both stores and acts.
> **Status:** proposed (plans 0012–0013, built last, against a fake driver). `tools/tonelab` is *not* the glue layer; it is a single-song dev harness.

## Library

- `Song { id, title, artist?, intent, presets: map<schema id, preset> }`
- `Setlist { id, name, items: [song id] }`
- Validation on write: every preset must validate against its schema id. Unknown schema ids are kept but flagged.
- Storage format: JSON documents (portable between app, CLI and tests); sync is out of scope for now.

## Session

- Discovers devices via the host transport, then picks a driver by matching port name or identity reply.
- `apply(song)` picks the preset for the active device's schema id. If there is none, the UI can ask the AI layer to generate one (but never during a live set).
- **Set list strategy is driven by capabilities:**
  - Devices with few slots and slow full applies (Katana: 7 slots, ~1 s): write ahead into slots and switch with select.
  - Devices with many slots and fast applies (POD): apply directly.
- Footswitch / MIDI controller events map to `next`, `prev` and `select(n)`.

## How the glue uses drivers

- Presets are **opaque**: the glue routes on `meta.schema` and never reads parameters (ADR-0007).
- Song switch → `apply(Full)`. Live tweaks (refine UI, AI edits during rehearsal) → `apply(Diff)` or `set(path, value)`.
- The session is itself sans-IO: it consumes driver events and controller input and emits **actions** (`Send(device, frames)`, `Ui(...)`), which the host performs (see `core.md`).

## Rules

- No model calls on the live path.
- Never write an invalid preset to a device.
