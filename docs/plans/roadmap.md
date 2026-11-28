# Roadmap

> The human promotes plans from `draft` to `ready`. Agents only pick up `ready` plans whose dependencies are `done`. Plans within a phase may run in parallel when their dependencies allow.
> **Principle:** each layer is developed against *fakes* of its neighbours, and `tonelab` runs every layer end to end in its Python form the whole time, so integration never happens as one big bang.

## Phase 0: Contract
The stable thing every layer works against.

| # | Plan | Layer | Status | Depends on |
|---|---|---|---|---|
| 0001 | Restructure `modelers/` to the target layout + `device.json` | modeler | done | — |
| 0002 | Katana preset schema generated from the catalog + Python validator | modeler/tooling | ready | 0001 |

## Phase 1: Tooling
An AI development loop with no hardware dependency.

| # | Plan | Layer | Status | Depends on |
|---|---|---|---|---|
| 0003 | Katana reference `apply(preset)` → ordered frames, and `read_preset()` | driver (reference) | ready | 0002 |
| 0004 | Katana amp simulator (virtual device, in-process and as a virtual MIDI port) | driver (tooling) | ready | 0001 |
| 0005 | `tonelab` dev harness: prompt/preset → validate → apply (sim or amp) → read back → listening log | tooling | ready | 0003, 0004 |

## Phase 2: AI layer
A working tone generator, tested on the real amp.

| # | Plan | Layer | Status | Depends on |
|---|---|---|---|---|
| 0006 | `skills/bass-tone` v0 (Katana): SKILL.md, generated device reference, tone guidance, create/refine/explain modes | ai | draft | 0005 |
| 0007 | Eval set (10–20 songs with expectations), automatic checks, listening-log format, AI-judge rubric | ai | draft | 0006 |
| 0008 | POD Express: preset schema, reference `apply`, simulator, skill reference | modeler/ai | draft | 0005 |

## Phase 3: Driver (production)
The production driver, interchangeable with the Python reference.

| # | Plan | Layer | Status | Depends on |
|---|---|---|---|---|
| 0009 | `core/` Rust workspace (`mbl-proto` with the ADR-0007 envelope, `drv-katana-bass110` with `build.rs` tables from the catalog), passing the §11 vectors | driver | draft | 0003 |
| 0010 | Conformance: shared `vectors.json`; `mbl-py` (PyO3) wheel; Python↔Rust oracle tests on random valid presets (frames and events identical) | driver | draft | 0009 |
| 0011 | Rust POD Express driver | driver | draft | 0008, 0010 |

## Phase 4: Glue
The orchestrator, built on drivers that are already tested.

| # | Plan | Layer | Status | Depends on |
|---|---|---|---|---|
| 0012 | `mbl-glue` library + set list model, JSON store, routing on `meta.schema` only, validation via the driver (against a fake driver) | glue | draft | 0010 |
| 0013 | Session manager (sans-IO, emits actions): discovery, apply Full/Diff, Katana write-ahead slot strategy, footswitch mapping, disconnect handling; `mbl-cli` host | glue | draft | 0010, 0012 |
| 0014 | iPad host spike: `mbl-ffi` (UniFFI) XCFramework + CoreMIDI adapter, play a 3-song set list | app | draft | 0013 |
| 0015 | Web spike: `mbl-wasm` (wasm-bindgen) npm package + WebMIDI adapter (Chrome); apply a preset from the browser | app | draft | 0013 |
| 0016 | Server-side validation: load the core `.wasm` (WASI) in the AI proxy, reject invalid presets before they are stored | glue | draft | 0010 |

## Inbox (unplanned ideas)
- Hardware verification captures for Katana spec §12 (identity reply, physical knob notifications, PATCH_WRITE echo). Run them with tonelab once 0005 is done.
- Copy the POD Express raw captures into `modelers/line6/podexpress/bass/captures/`.
- `.gitignore` cleanup for Rust/Swift/Kotlin.
- Decide on ADR-0005 (Rust core, still `proposed`) before 0009 is promoted. Background: `docs/architecture/core.md`.
- Later: driver plugins as WASM components (desktop/Pi/web only, not iOS).
- *(from 0001)* Spec path references are stale after the restructure. This is spec content, so it needs a change-log entry. Katana spec line 18 and the 1.0 change log cite `messages/katana/bass110/` (now `captures/`); line 22 cites `katana.py` / `addresses.json` (now `reference/` / `catalog/`). POD spec line 12 cites `podx.py` (now `reference/podx.py`). Also the `reference/katana.py` module docstring (line 4) says the spec is in the "same directory" (now `../spec/`).
- *(from 0001)* `podx.py` `symbols()` silently returns `[]` when `symbols.json` is missing. A wrong path then surfaces as an unclear `ValueError: list.index(x)` instead of `FileNotFoundError`. Make it fail loudly (codec change, so it needs its own plan).
- *(from 0001)* Katana `device.json` `apply_cost_ms: 1200` comes from the spec's full-patch *read* timing (§8.2), not a measured apply. Measure a real apply with the simulator/tonelab (0004/0005) and update the value.
- *(from 0001)* `device.json` has no schema yet. Write one (and a check that `id` matches the folder path). Also decide whether `capabilities.slots` should be renamed (e.g. `preset_slots`), since the POD spec uses "slot" for signal-chain blocks 0–7.
