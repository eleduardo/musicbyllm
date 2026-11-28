# Architecture overview

> **Summary:** Three layers (AI → Glue → Driver) connected by one contract, the per-device preset schema. The AI only proposes presets. The Glue layer stores and applies them. Drivers translate presets to MIDI without doing I/O.
> **Status:** accepted (ADR-0001). **Owner of this doc:** whoever changes a layer boundary.

```
 AI layer        skill: (intent | preset + feedback) → preset            [no side effects]
                        │ preset  (device schema, validated by Glue)
 Glue layer      library + set lists │ session manager (active device, set list strategy, footswitch)
                        │ preset + capabilities
 Driver layer    sans-IO core: preset ⇄ frames, frames → events
                        │ bytes
 Host transport  CoreMIDI │ Android MIDI │ ALSA │ WebMIDI
```

## Contracts

| Boundary | Contract | Doc |
|---|---|---|
| AI → Glue | a preset document for one device id, valid against that device's schema | `preset-schema.md` |
| Glue → Driver | typed envelope (commands/events) carrying an opaque JSON preset; the glue routes on `meta.schema` only (ADR-0007) | `layer-driver.md` |
| Driver → Host | frames as raw bytes (with a `not_before_ms` pacing hint); `feed(bytes)`, `tick(now_ms)` | `layer-driver.md` |
| Core → Platforms | Rust core, bindings carry strings, bytes and small records (UniFFI / wasm-bindgen / PyO3) | `core.md` |

## Identities

- **Device id:** `<vendor>.<family>.<model>`, for example `boss.katana.bass110` or `line6.podexpress.bass`. It matches the path under `modelers/`.
- **Schema id:** `<device id>@<spec version>`, for example `boss.katana.bass110@1.0`.
- **Song:** `{ id, title, artist?, intent, presets: { <schema id>: preset } }`. The `intent` is the only portable part (ADR-0002).

## Target repo layout

```
AGENTS.md  CLAUDE.md  README.md
docs/            architecture/  decisions/  plans/  templates/
modelers/<vendor>/<family>/<model>/
    spec/        <Name>ProtocolDefinition.md
    catalog/     addresses.json | symbols.json
    schema/      preset.schema.json   (generated from catalog)
    reference/   <driver>.py           (Python reference driver + selftest)
                 sim_<driver>.py       (device simulator: the device fake)
    captures/    raw .mmon/.midi       (evidence, never edited)
    decoded/     decoded_*.txt         (generated)
    device.json  manifest: id, spec version, capabilities, paths
skills/bass-tone/  SKILL.md + references/<device id>.md   (AI layer)
core/            Rust workspace (planned): crates/ mbl-proto, drv-*, mbl-glue, bindings/{mbl-ffi, mbl-wasm, mbl-py}, mbl-cli; see core.md
apps/            ios/, android/ (planned)
tools/           generators (catalog → schema, catalog → skill reference)
    tonelab/     dev harness: prompt/preset → validate → apply (sim|amp) → listen → refine
```

Folders marked *planned* don't exist until a plan creates them.

## Build order and independence

The build order is: Contract → Tooling → AI → Driver (production) → Glue. See `docs/plans/roadmap.md`. Each layer is developed against fakes of its neighbours:

| Layer under work | Its fakes |
|---|---|
| AI | schema validator, simulator, Python reference `apply` (via tonelab) |
| Driver | captures, §11 vectors, Python reference as oracle |
| Glue | fake driver (records frames), fixture presets |

`tonelab` runs all layers end to end in Python form, as a continuous integration check.
