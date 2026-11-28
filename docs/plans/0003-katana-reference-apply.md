---
id: 0003
title: Katana reference apply(preset) and read_preset()
status: ready
layer: driver
depends_on: [0002]
---
# Plan 0003: Katana reference apply / read

## Goal
The Python reference driver can turn a schema-valid preset into the ordered list of frames that puts the amp in exactly that state, and can turn a full patch read back into a preset. This is the reference behaviour that the Rust driver must later match (plan 0010), and the piece tonelab uses to apply AI output.

## Read first
- `docs/architecture/layer-driver.md` (interface)
- `docs/architecture/preset-schema.md` and `modelers/boss/katana/bass110/schema/preset.schema.json`
- Katana spec §6.3, §6.4, §7.2, §8.4 and §9 step 3

## Scope
- In:
  - `reference/katana.py`: add `apply(preset, mode="full"|"diff", base=None) -> [frame]` and `preset_from_patch(blocks) -> preset`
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
- Diff mode: given `base` (a preset), emit DT1s only for the fields that changed, merging adjacent addresses. No clear.
- `preset_from_patch` is the inverse: catalog-decoded values with enum labels.

## Tasks
1. Implement `apply` and `preset_from_patch`. **Check:** `preset_from_patch(decode(apply(p)))` equals `p` after filling defaults, for every preset in `schema/examples/`.
2. Golden test: `apply(default.json)` minus the clear frame reproduces the DT1 data of the full Temporary read in `captures/clearevent.mmon` (the replies to the 37 RQ1s), block for block. **Check:** byte equality, or a documented list of known differences with an explanation in the Log.
3. Diff test: changing only `Drive(1).drive-drive` produces exactly one 1-byte DT1. **Check:** a unit test.
4. Add tests to `selftest` (or `reference/test_katana.py`, runnable with plain `python3`). **Check:** `python3 reference/katana.py selftest` passes.
5. Update `layer-driver.md` if the interface needed changing. **Check:** the doc matches the code.

## Done when
- [ ] all checks pass
- [ ] roadmap updated

## Log
- 2026-11-28: plan written.
