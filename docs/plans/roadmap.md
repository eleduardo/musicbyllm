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
  - ~~Int params must be sent with the type the device reports.~~ Resolved by spec 1.1 §8.4: the wire type is in `models.json` `type`, and `podx.set_param` uses it.
  - ~~Read back the three int params with invalid catalog defaults.~~ Resolved: MODERN `HiMidFreq` = 1 and DEEP `Voice` = 3 were read back (capture 08). LA COMP `Type` = 0 is the spec 1.1 default; it was read on presets, not on a fresh select.
- From 0002b, catalog oddities to confirm on the POD:
  - The Gate asset is unlisted in AssetDefs, and its `Level` default is 0.55 dB, while the app's default preset uses 0.1.
  - `default_preset_bass.json` has params that are in neither the plist nor the captures: Cab `Mic`, `Position`, `Distance` and `Angle`, and OPTICAL comp `Mix`.
  - ~~Can Gate really be turned off with the null model?~~ No: the Gate cannot be turned off (spec 1.1 §8.3). The schema no longer allows `model: null` there.
- POD spec §8.1: fix the `poolSize` description; it is the file length (Appendix B note, 2026-11-28).
- POD UI-label pass. **Amps done 2026-11-28**, with captures 06 (selectors), 07 (DEEP knob), 08 (amp defaults) and 10 (Cab NONE), all in spec 1.1 and `catalog/ui_overrides.json`.
  - ~~Teach `extract_pod_catalog.py` to merge the overlay into `models.json` and regenerate the schema.~~ Done 2026-11-29. The overlay is the only place hand corrections live.
  - ~~Int wire type 0x02 / bool 0x03; selector values 0..n-1; GRIT MidFreq and MODERN Grunt/Attack 0..2; MODERN `Distortion`; MODERN/DEEP defaults; Cab NONE = 82; Gate cannot be off.~~ Done: in spec 1.1, `models.json`, the schema and `podx.py`. Two-position non-amp params are `bool` too: CHORUS `TempoSync1`/`Mode` and BOOST `Boost`/`Bright` are [C] (captures 04, live session); the rest are [I].
  - ~~DEEP "Mid Freq".~~ Resolved: DEEP has no Mid Freq param on the wire, and the overlay entry was dropped.
  - ~~Null models for Amp, Synth, Drive and Mod/Delay.~~ Resolved in spec 1.2 (§8.3): Amp = 82 (like the Cab), Synth/Drive = 607, Mod/Delay = 349, all [C]; Amp may now be off in the schema.
  - ~~Non-amp defaults~~ and ~~ROUND defaults~~: resolved in spec 1.2. Every model's defaults were read back (captures 11, 12, 12b, 13c) and corrected in the overlay. Exceptions: the Gate was not re-read, and six of the seven cabs (all but 1x15 Ampeg B15) have no fresh-select read in any capture.
  - ~~The [I] `bool`s (other `TempoSync1`s, MUTANT `Mode`/`Range`/`Drive`).~~ Resolved in spec 1.2: confirmed on the wire. MUTANT `Mode` turned out to be `int` 0..2, and `SyncSelect1` is 1..19 on GROWL and STRING.
  - **Still open:**
    - **UI labels for the non-amp selectors:** DELUXE `Ratio`, MUTANT `Mode`/`Range`/`Drive`, the Note values (`SyncSelect1`), DELAY `BitDepth`/`SampleRate`. The values are known, the labels are not, so the schema descriptions have no option labels for them yet (spec §12 item 10).
    - **Session B captures** (next session at the desk): connect handshake (§12 item 1), preset save/rename (§12 item 2), hardware knob turns (§12 item 7), tempo write and tap tempo (§12 item 6).
- ~~`tools/validate_preset.py`: in auto mode, fall back to the built-in checker when the installed `jsonschema` lacks `Draft202012Validator`.~~ Done 2026-11-29.
- POD schema id vs spec version: the spec is 1.2, but `device.json` still says `spec_version` 1.0, so the schema id stays `line6.podexpress.bass@1.0` and existing presets keep validating. Decide whether the id follows the spec (then 1.0 presets need a migration, preset-schema.md rule 7) or gets its own `schema_version`.
- POD spec §11: add the Cab-off frames (capture 10), the Amp-off frames (capture 11) and the int/bool SET_PARAM frames (capture 06) as numbered vectors; `podx.py selftest` already checks them.
- POD spec Appendix A: the note "Gate is not in the catalog" is out of date; the Gate is in the plist, unlisted.
- Rig profile (for 0006): the bass and how it is played are a second AI input next to the song intent. Add an optional `meta.rig` (e.g. `"musicman-stingray"`) to the shared meta block; presets are per (song, device, rig).
- POD preset schema: add tempo once tempo writing is understood (spec §12 item 6). Tempo-synced Mod/Delay currently depends on the device's own tempo.
- POD preset schema: limit `meta.name` to the device's 16-byte name buffer once saving is understood (spec §12 item 2).
- `device.json`: add `schema` (and, for the POD, `catalog/models.json`) to the manifest paths. `tools/` locates the schema by convention for now (`<device dir>/schema/preset.schema.json`).
- `tools/`: add a single command that runs every tools test and check (catalog check, `gen_schema --check`, tests on both engines), e.g. for CI.
- POD spec, out-of-date lines left by 1.1: the §8.4 bullet "[I] Every other two-position param is `bool` … None of them has been seen on the wire yet" and the Appendix A `type` note's "[I] for the other `TempoSync1`s and MUTANT `Mode`/`Range`/`Drive`" contradict 1.2 (all confirmed; MUTANT `Mode` is `int` 0..2). The tables are right, so the catalog check passes; the prose needs a cleanup.
- Captures: **MIDI Monitor keeps only 1000 events by default.** Captures 07, 08, 12 and 13 hit the limit and lost their beginning. Raise the limit in MIDI Monitor's preferences before any long capture (session B, backups, full preset dumps).
