---
id: 0003a
title: Katana reference apply(preset) and read_preset()
status: ready
layer: driver
phase: 1-tooling
depends_on: [0002a, 0003b]
---
# Plan 0003a: Katana reference apply / read

## Goal
The Python reference driver can turn a schema-valid preset into the ordered list of frames that puts the amp in exactly that state, and can turn a full patch read back into a preset. This is the reference behaviour that the Rust driver must later match (plan 0010), and the piece tonelab uses to apply AI output.

## Note
Plan 0003b (POD) runs first and may refine the ADR-0007 interface (for example, frames the driver sends in response to `feed`). Implement whatever the interface is **after** 0003b, as recorded in `docs/architecture/layer-driver.md` and any ADR that supersedes 0007.

## Read first
- `docs/architecture/layer-driver.md` (interface) and ADR-0007
- `docs/architecture/preset-schema.md` and `modelers/boss/katana/bass110/schema/preset.schema.json`
- Katana spec §6.3, §6.4, §7.2, §8.4 and §9 step 3

## Scope
- In:
  - `reference/katana.py`: a `KatanaDriver` class implementing the ADR-0007 envelope in Python:
    - `capabilities()`
    - `apply(preset_json, mode="full"|"diff")`
    - `set(path, value)`
    - `select(slot)`
    - `read_state()`
    - `feed(frame)` → events (`StateRead`, `SlotChanged`, `Done`, `ProtocolError`), plus `tick(now_ms)` → `Timeout`
  - `preset_from_patch(blocks) -> preset` (used to build `StateRead`)
  - `Katana.read_preset()` and `Katana.apply_preset(preset)` on the live client
  - no I/O in `apply`: it returns frames only
- Out: Rust, slot writing / PATCH_WRITE (stub `write_slot` raising `NotImplementedError`), the POD.

## Design
- Full mode order (spec §9):
  1. `PATCH_TEMP_CLEAR`
  2. `SelColorSw` block
  3. detail blocks in address order
  4. `Knob` block
  5. `PatchName`

  Use one multi-byte DT1 per contiguous block. Fields missing from the preset take the catalog `init`.
- Diff mode: compared with the driver's last known state (from the previous apply or `StateRead`), emit DT1s only for changed fields, merging adjacent addresses. No clear.
- `set("Drive(2).drive-drive", 40)`: validate one field and emit one DT1.
- Validation happens at entry: bad JSON, an unknown field, out-of-range values or an unknown enum label raise `ValidationError` naming the field. A `meta.schema` not in `capabilities()["schema_ids"]` is rejected.
- Frames are `bytes`, with an optional `not_before_ms` pacing hint (Katana: 20 ms + wire time).
- `preset_from_patch` is the inverse: catalog-decoded values with enum labels.

## Tasks
1. Implement `apply` and `preset_from_patch`. **Check:** `preset_from_patch(decode(apply(p)))` equals `p` after filling defaults, for every preset in `schema/examples/`.
2. Golden test: `apply(default.json)` minus the clear frame reproduces the DT1 data of the full Temporary read in `captures/clearevent.mmon` (the replies to the 37 RQ1s), block for block. **Check:** byte equality, or a documented list of known differences with an explanation in the Log.
3. Diff and `set` tests: changing only `Drive(1).drive-drive` produces exactly one 1-byte DT1, both through `apply(diff)` and through `set`. **Check:** unit tests.
3b. Validation tests: wrong schema id, unknown field, out-of-range value and unknown enum each give a field-named error. **Check:** unit tests.
3c. Events: feeding the D→H frames of `clearevent.mmon` after `read_state()` produces one `StateRead` whose preset equals `default.json`. **Check:** a unit test.
4. Add tests to `selftest` (or `reference/test_katana.py`, runnable with plain `python3`). **Check:** `python3 reference/katana.py selftest` passes.
5. Update `layer-driver.md` if the interface needed changing. **Check:** the doc matches the code.

## Done when
- [ ] all checks pass
- [ ] roadmap updated

## Log
- 2026-11-28: plan written.
