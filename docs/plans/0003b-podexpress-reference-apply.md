---
id: 0003b
title: POD Express reference driver with the ADR-0007 interface (apply / set / select / read / feed)
status: ready
layer: driver
phase: 1-tooling
depends_on: [0002b]
---
# Plan 0003b: POD Express reference driver

## Goal
`reference/podx.py` gets a `PodDriver` class implementing the ADR-0007 interface in Python. It turns a schema-valid preset into the frames that put the POD in that state, and turns replies back into a preset. It is the first implementation of the shared driver interface, so it also **tests the interface itself**. Any change to the interface is recorded as an ADR before 0003a implements it for the Katana.

## Read first
- `docs/architecture/layer-driver.md` and ADR-0007
- the POD schema and examples from 0002b
- POD spec §4–§8 (framing, packing, record stream, commands, slots, value types)

## Scope
- In: `PodDriver` in `reference/podx.py` (no I/O inside it), tests, and the live-client glue so `PodExpress` can use `PodDriver`.
- Out: saving or renaming presets on the device (spec §12 item 2 is unknown, so `capabilities().can_write_slot = false`), and the simulator (0004b).

## Design
- **Owns protocol state:** a sequence counter per channel, request/response pairing per channel (§7.1), reassembly.
- **`apply(preset, "full")`:**
  1. Amp model, then params
  2. Cab (set model if given, else accept the auto-set)
  3. Comp, Synth, Drive, ModDelay, Gate: model (or the null model when off), then params

  The device has no "clear patch" command, so a full apply writes every slot. Frames come with pacing hints.
- **`apply(preset, "diff")` and `set("Amp.params.Drive", 0.6)`** compare against the last known state, as in 0003a.
- **`select(slot)`** = SELECT_PRESET.
- **`read_state()`** is **two-phase:** get each slot's model, then get the params of those models.
  - **Interface question:** the second phase can only be built after the first replies arrive. ADR-0007 has no way for `feed` to return frames. Decide on the smallest change (for example, `feed` returns `[Event]` that may include `Send{frames}`, or an `outbox()` the host drains after `feed`). Write it up as a new ADR that supersedes 0007, and update `layer-driver.md`, **before** finishing this plan.
- **Value types (§8.4):** float → type 4, bool → type 3. For catalog `int` the wire type is unknown (§12 item 4). Make it a driver setting (`int_wire_type`, default 2), and log a warning event when one is written. The human resolves it on hardware (task 6).
- **Validation at entry**, with field-named errors, as in 0002b.

## Tasks
1. Implement the `PodDriver` envelope. **Check:** `capabilities()` returns values that match `device.json`.
2. Golden frame tests from captures:
   - the drive sweep (`01`): `set("Drive.params.Drive", v)` reproduces the captured SET_PARAM records for the captured values
   - preset switching (`04`): `select(n)` reproduces the captured SELECT_PRESET frames
   - amp model changes (`03`): the model-set frames match

   **Check:** byte equality, or a documented explanation in the Log.
3. `read_state` → `feed` replay: feeding the D→H frames of a capture that contains slot and param reads gives a `StateRead` preset that validates against the schema. **Check:** a unit test.
4. Round trip: for each example preset, `apply(full)` then decoding the frames with the existing decoder recovers the preset. **Check:** a unit test.
5. The interface ADR (see Design) is written, and `layer-driver.md` is updated. **Check:** the ADR is listed in `docs/decisions/`; 0003a's Note still points at the right place.
6. **Hardware (human, POD on the desk):** using the live client, apply `default.json` and the musical example, read back, and write one `int` param both ways (type 2 and type 3) to learn the real wire type. **Check:** results are in the Log; POD spec §12 item 4 is answered (move it out of §12, tag `[C]`, add to Appendix B), and the driver default is fixed.

## Done when
- [ ] all checks pass (task 6 confirmed by the human)
- [ ] spec updated with what the hardware taught us
- [ ] roadmap updated

## Log
- 2026-11-28: plan written.
