---
id: 0004b
title: POD Express simulator
status: ready
layer: driver
phase: 1-tooling
depends_on: [0002b]
---
# Plan 0004b: POD Express simulator

## Goal
A virtual POD Express Bass that speaks the full transport, the 7-bit packing, fragmentation, per-channel record streams and the command set, as specified. The AI loop, the drivers and later the glue can then run without the device. This is the first simulator, so it also sets the **shared scaffolding** (transport injection, virtual MIDI port) that 0004a reuses for the Katana.

## Read first
- `docs/architecture/layer-driver.md` § Simulators
- POD spec §3–§8 and §11 (vectors)
- `catalog/models.json` (from 0002b)

## Scope
- In:
  - `modelers/line6/podexpress/bass/reference/sim_podx.py`
  - a small shared module for transports and the virtual port: `tools/simkit/` (stdlib + optional `python-rtmidi`)
- Out: audio, saving presets to the device (unknown protocol), hardware-knob emulation beyond a test hook.

## Behaviour to model
- **Frames:** Parker frames in, reassembly, record parsing per (direction, channel). Responses (cmd 0x01) go in order on the same channel. Fragments of at most 210 raw bytes on the way out.
- **State:** 7 presets (0–6) × slots (models + params), plus the edit buffer and the current preset index (`GET_GLOBAL 12`).
  - Defaults come from `models.json`.
  - **A model change resets that model's params to defaults [I].**
  - An Amp change also sets the matching Cab (§8.2).
  - The null models turn blocks off.
- **Commands:** set/get slot model, set/get param (the reply echoes the stored value type), select preset (load into the edit buffer and send a preset-changed event), get preset name, ping.
- **Events to the host:** the PARAM_CHANGED / PRESET_CHANGED events seen in the captures (spec §7.4).
- **Seeding:** `sim.seed_from_capture(path)` learns preset contents and names from the D→H replies in a capture. Real factory preset contents aren't in the catalog, so replays need this to match.
- **Modes:**
  - `strict`: reject out-of-range values or a model not allowed in the slot (catches driver bugs)
  - default: store what it receives, like the real device [?]
- Unknown commands get a logged no-op, and are counted in `sim.stats`.

## Tasks
1. `tools/simkit`: a transport interface (`send`, `on_receive`), an in-process loopback, and a virtual MIDI port helper. Make `PodExpress` (the live client) accept an injected transport. **Check:** unit tests.
2. The simulator core. **Check:** after `seed_from_capture`, replaying every H→D record of captures `01`–`04` gives D→H records identical to the captured ones (compare at the record level, after reassembly; also compare frames where fragmentation is deterministic).
3. Spec vectors: every §11 vector that describes a device reply is reproduced by the simulator. **Check:** a test.
4. Driver integration: `PodDriver` (0003b) running against the simulator, `apply(full)` then `read_state()`, returns the same preset, for every schema example. **Check:** a test. If 0003b isn't done yet, do this task last.
5. Virtual port: `python3 sim_podx.py --port` exposes a port with the same name pattern as the real device. **Check:** `podx.py demo` against it completes in another shell.
6. Write `reference/SIMULATOR.md`: what's modelled, what's inferred ([I]/[?] behaviours, each with a spec section), and known differences. **Check:** every behaviour cites a section.

## Done when
- [ ] all checks pass
- [ ] roadmap updated

## Log
- 2026-11-28: plan written.
