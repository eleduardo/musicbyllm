# Roadmap

> - **Phases** are the sections below, and each plan file carries a `phase:` field.
> - **Every row links to its plan file.** `draft` plans hold only a goal and scope; the human writes their tasks and promotes them to `ready`.
> - **Suffixes:** `a` = Boss Katana-Bass 110, `b` = Line 6 POD Express Bass. **`b` runs before `a`**, because the POD stays on the desk and the Katana doesn't. The first plan for each concern (the `b` one) builds the shared tools; the `a` plan extends them.
> - **Agents** pick up only `ready` plans whose dependencies are `done`, in the execution order below.
> - **Principle (ADR-0006):** each layer is developed against fakes of its neighbours, and `tonelab` runs every layer end to end in Python form the whole time.

## Execution order (phases 0–1)

```
0001 ✓ ─► 0002b ✓ ┬─► 0003b ─┐
                 ├─► 0004b ─┤   (0003b and 0004b can run in parallel)
                 └─► 0002a ─┴─► 0003a ─┐
                                0004a ─┴─► 0005 tonelab
```
Recommended sequence: **0002b → 0003b → 0004b → 0002a → 0003a → 0004a → 0005**.

## Phase 0: Contract
The stable thing every layer works against.

| # | Plan | Device | Status | Depends on |
|---|---|---|---|---|
| [0001](0001-restructure-modelers.md) | Restructure `modelers/` + `device.json` | both | done | — |
| [0002b](0002b-podexpress-preset-schema.md) | POD model catalog (`models.json`), preset schema, validator; commit the restored captures | POD | done | 0001 |
| [0002a](0002a-katana-preset-schema.md) | Katana preset schema, added to the same tools | Katana | ready | 0001, 0002b |

## Phase 1: Tooling
An AI development loop with no hardware dependency.

| # | Plan | Device | Status | Depends on |
|---|---|---|---|---|
| [0003b](0003b-podexpress-reference-apply.md) | POD reference driver (ADR-0007 interface); settles two-phase reads; int wire type on hardware | POD | ready | 0002b |
| [0004b](0004b-podexpress-simulator.md) | POD simulator + shared `tools/simkit` | POD | ready | 0002b |
| [0003a](0003a-katana-reference-apply.md) | Katana reference driver (same interface) | Katana | ready | 0002a, 0003b |
| [0004a](0004a-katana-simulator.md) | Katana simulator (reuses simkit) | Katana | ready | 0001, 0004b |
| [0005](0005-tonelab.md) | `tonelab` dev harness, both devices; hardware check on the POD first | both | ready | 0003a, 0003b, 0004a, 0004b |

## Phase 2: AI layer
A working tone generator, tested on real hardware.

| # | Plan | Device | Status | Depends on |
|---|---|---|---|---|
| [0006](0006-bass-tone-skill.md) | `skills/bass-tone` v0, with references for both devices | both | draft | 0005 |
| [0007](0007-evals-and-listening-log.md) | Eval set, automatic checks, listening log, AI-judge rubric | both | draft | 0006 |

## Phase 3: Driver (production)
The production driver, interchangeable with the Python reference.

| # | Plan | Device | Status | Depends on |
|---|---|---|---|---|
| [0009](0009-rust-core-katana.md) | `core/` workspace: `mbl-proto` + Katana driver, §11 vectors | Katana | draft | 0003a, 0003b |
| [0010](0010-conformance-python-rust.md) | `vectors.json`, `mbl-py`, Python↔Rust oracle tests | both | draft | 0009 |
| [0011](0011-rust-core-podexpress.md) | Rust POD driver | POD | draft | 0003b, 0010 |

## Phase 4: Glue
The orchestrator, built on drivers that are already tested.

| # | Plan | Device | Status | Depends on |
|---|---|---|---|---|
| [0012](0012-glue-library-setlists.md) | `mbl-glue` library + set lists | — | draft | 0010 |
| [0013](0013-glue-session.md) | Session manager + `mbl-cli` | both | draft | 0010, 0011, 0012 |
| [0014](0014-ipad-spike.md) | iPad spike (UniFFI + CoreMIDI) | both | draft | 0013 |
| [0015](0015-web-spike.md) | Web spike (WASM + WebMIDI) | both | draft | 0013 |
| [0016](0016-server-validation-wasm.md) | Server-side validation with the core `.wasm` | — | draft | 0010 |

_Plan 0008 (POD as one combined plan) was split into 0002b, 0003b and 0004b; the POD skill reference moved into 0006. The number 0008 is retired._

## Inbox (unplanned ideas)
- Hardware verification captures for Katana spec §12 (identity reply, physical knob notifications, PATCH_WRITE echo). Run them with tonelab once the Katana is at the desk.
- POD spec §12: handshake, preset save/rename, slot 1, hardware-knob events. Capture with tonelab and MIDI Monitor while the POD is on the desk.
- `.gitignore` cleanup for Rust/Swift/Kotlin.
- Decide on ADR-0005 (Rust core, still `proposed`) before 0009 is promoted. Background: `docs/architecture/core.md`.
- Later: driver plugins as WASM components (desktop/Pi/web only, not iOS).
- From 0002b, for 0003b (POD driver):
  - Normalise read-back floats to the shortest decimal that round-trips as float32, the same as `catalog/models.json` does. Otherwise a `StateRead` value such as 19.899999618530273 fails `minimum: 19.9`.
  - Int params must be sent with the type the device reports. `Contour` reads back as bool (type 3), and the plist calls it int (spec §8.4, §12 item 4).
  - Read back the three int params with invalid catalog defaults (LA COMP `Type`, DEEP `Voice`, MODERN `HiMidFreq`). The schema assumes 0.
- From 0002b, catalog oddities to confirm on the POD:
  - The Gate asset is unlisted in AssetDefs, and its `Level` default is 0.55 dB, while the app's default preset uses 0.1.
  - `default_preset_bass.json` has params that are in neither the plist nor the captures: Cab `Mic`, `Position`, `Distance` and `Angle`, and OPTICAL comp `Mix`.
  - Can Gate really be turned off with the null model (the schema allows it, [I])?
- POD spec §8.1: fix the `poolSize` description; it is the file length (Appendix B note, 2026-11-28).
- POD preset schema: add tempo once tempo writing is understood (spec §12 item 6). Tempo-synced Mod/Delay currently depends on the device's own tempo.
- POD preset schema: limit `meta.name` to the device's 16-byte name buffer once saving is understood (spec §12 item 2).
- `device.json`: add `schema` (and, for the POD, `catalog/models.json`) to the manifest paths. `tools/` locates the schema by convention for now (`<device dir>/schema/preset.schema.json`).
- `tools/`: add a single command that runs every tools test and check (catalog check, `gen_schema --check`, tests on both engines), e.g. for CI.
