---
id: 0004a
title: Katana amp simulator
status: ready
layer: driver
phase: 1-tooling
depends_on: [0001, 0004b]
---
# Plan 0004a: Katana amp simulator

## Goal
A virtual Katana-Bass 110 that behaves like the real amp for everything in the spec tagged [C] or [S]. Developers, agents and CI can then exercise the AI loop, the drivers and the glue without hardware. It is the "fake of the device" for every layer.

## Read first
- Katana spec §2, §5, §7.2–§7.4, §8 (`modelers/boss/katana/bass110/spec/…`)
- `catalog/addresses.json` (defaults = `init`)

## Scope
- In: `modelers/boss/katana/bass110/reference/sim_katana.py` (stdlib only), with two front ends:
  - **in-process:** `KatanaSim.feed(frame) -> [reply frames]`. `katana.Katana` can use it through an injectable transport.
  - **virtual MIDI port:** `python3 sim_katana.py --port` opens a virtual port named `KATANA BASS (sim)` with `python-rtmidi`, so the unmodified client and other tools see a "device" (macOS/Linux).
- Out: audio, physical-knob emulation beyond a test hook, the POD simulator (that's plan 0004b, which runs first; reuse its transport and virtual-port scaffolding rather than writing new versions).

## Behaviour to model
- 7-bit memory initialized from the catalog `init` values plus the patch name `KATANA BASS     `. UserPatch(1..7) start as copies of it.
- RQ1 → one DT1 at the same address with `size` bytes. DT1 → store, with no reply (§7.2).
- Identity request → reply `F0 7E 00 06 02 41 13 04 00 00 00 00 00 00 F7`. Byte 10 = 00. Mark this [I] in the code, since the real bytes are an open question in spec §12.
- Editor level/mode/revision addresses (§8.1).
- `PATCH_TEMP_CLEAR` → reset Temporary to defaults and echo (§8.4). `PATCH_SELECT nn` → copy UserPatch into Temporary and send `CURRENT_PATCH_NUMBER`. `PATCH_WRITE nn` → copy Temporary into UserPatch and echo.
- Panel-knob macros (§7.3):
  - `PanelKnob.TYPE` → set `Knob.panel-amp-type` and announce the tweeter.
  - `PanelKnob.COMP` → set the switch and `comp-sustain` using a curve interpolated from the captured points.
  - The others → set the matching `Knob.*` byte.
- Bad checksum → drop silently and count it (`sim.stats`).
- A `strict` flag that rejects writes outside the catalog ranges (catches driver bugs).

## Tasks
1. Implement the in-process simulator. **Check:** replaying every H→D frame of `captures/clearevent.mmon` produces D→H frames byte-identical to the captured ones.
2. Replay `cleareventtwo.mmon`. **Check:** the announced `comp-sustain` values match the capture within ±1 (the curve is interpolated).
3. Add an injectable transport to `katana.Katana` (`Katana(transport=SimTransport())`), keeping rtmidi as the default. **Check:** the existing `demo` flow runs against the simulator in a unit test.
4. Add the virtual-port front end. **Check:** in one shell `sim_katana.py --port`; in another, `katana.py demo` (which finds the port by name) completes.
5. Document the simulator's coverage and its known differences from the real amp in a short `reference/SIMULATOR.md`. **Check:** each modelled behaviour cites a spec section.

## Done when
- [ ] all checks pass
- [ ] roadmap updated

## Log
- 2026-11-28: plan written.
