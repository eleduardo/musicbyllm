# musicbyllm

Drive bass amp modelers from a prompt and a set list.

You describe a tone ("Flea, *Give It Away*, slap, scooped"). An AI turns that description into a preset written for **one specific device**, and a small per-device driver sends it to the amp over USB-MIDI. A tablet app holds an unlimited preset library and set lists, so even an amp with few onboard slots (the Katana-Bass 110 has 7) can play a whole gig.

## Status

The project is being restarted. The earlier Raspberry Pi pedalboard, the Go backend and the Svelte SPA are retired; they are still in git history. What remains is the foundation: **reverse-engineered protocol specs plus reference drivers** for each supported modeler.

## Supported modelers

| Device | Device id | Folder | Spec | Protocol |
|---|---|---|---|---|
| Boss Katana-Bass 110 (and 210) | `boss.katana.bass110` | [`modelers/boss/katana/bass110/`](modelers/boss/katana/bass110/) | [`spec/KatanaBass110ProtocolDefinition.md`](modelers/boss/katana/bass110/spec/KatanaBass110ProtocolDefinition.md) | Roland DT1/RQ1 SysEx, fixed address map |
| Line 6 POD Express Bass | `line6.podexpress.bass` | [`modelers/line6/podexpress/bass/`](modelers/line6/podexpress/bass/) | [`spec/PodExpressBassProtocolDefinition.md`](modelers/line6/podexpress/bass/spec/PodExpressBassProtocolDefinition.md) | Line 6 "Parker" SysEx, 7-bit packed record stream |

Each modeler folder contains:

- **`device.json`**: manifest with the device id, spec version, capabilities and the paths below.
- **`spec/*ProtocolDefinition.md`**: the spec and source of truth. It is layered L0 (transport) to L5 (session), with confidence tags, test vectors and open questions.
- **`reference/`** (`katana.py`, `podx.py`): Python reference driver. Codec, capture decoder, live client (`python-rtmidi`), and `selftest`.
- **`catalog/`** (`addresses.json`, `symbols.json`): machine-readable parameter or symbol map.
- **`decoded/decoded_*.txt`**: readable transcripts of the captures (generated).
- **`captures/`**: raw captures (MIDI Monitor `.mmon`, annotated hex `.midi`), where available. Evidence; never edited.

```bash
python3 modelers/boss/katana/bass110/reference/katana.py selftest
python3 modelers/boss/katana/bass110/reference/katana.py decode modelers/boss/katana/bass110/captures/setEQ.midi
```

## Direction

- **No common parameter model.** Devices differ too much. Each device gets its own preset format, true to its spec. What's shared is the **driver interface** (connect, apply preset, select slot, read state, notifications) and the **tone description**: the prompt is the portable part, and presets are regenerated for each device.
- **AI when writing presets, plain code when playing them.** A skill for each device (spec + catalog + tone guidance) produces presets, which are validated against the catalog before saving. Live switching from the set list uses only the deterministic driver.
- **App first, no custom hardware.** An iPad or Android app talks to the amp over USB-C (both are USB-MIDI class compliant). A Bluetooth MIDI footswitch handles hands-free switching.

## Working on this repo

Agents and humans: start at [`AGENTS.md`](AGENTS.md), then [`docs/README.md`](docs/README.md). Work is organized as plans in [`docs/plans/roadmap.md`](docs/plans/roadmap.md), and decisions as ADRs in [`docs/decisions/`](docs/decisions/).

## License

See [LICENSE](LICENSE).
