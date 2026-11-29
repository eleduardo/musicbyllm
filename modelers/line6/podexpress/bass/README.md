# POD Express Bass: USB protocol (reverse-engineered)

Sources:
- static analysis of **POD Express Edit 1.20** (macOS, arm64)
- MIDI Monitor captures of a POD Express Bass, 2026-11-28: drive sweep, comp off, amp changes, preset switching

Status: the transport and every command seen in the captures are confirmed. Items marked **?** are inferred or not yet understood.

## 1. Transport

The POD is a class-compliant **USB MIDI** device called "POD Express Bass", so no driver is needed. Everything is **SysEx**.

```
F0 00 01 0C  25 07  4D  CH SQ FI  LH LL  <7-bit packed payload>  F7
   Line 6    │  │   │   │  │  │   └──┴ (rawLen-1) split into two nibbles
             │  │   │   │  │  └ fragment index (0..), payloads over 210 bytes are split
             │  │   │   │  └ sequence number, 7-bit, separate counter per direction
             │  │   │   └ channel (0 in every capture)
             │  │   └ 0x4D "Parker" message
             │  └ device byte (0x07 = Bass, from device id 0x250007)
             └ family byte 0x25
```

**Packing:** each group of 7 raw bytes becomes 8 bytes on the wire.
- The first byte collects the high bits: bit (6-k) holds bit 7 of raw byte k.
- It is followed by the 7 low-7-bit bytes.
- The last group is zero-padded.

## 2. Application layer

Each direction is a byte stream of little-endian records:

```
u32 cmd | u32 len | body[len]
```

The app sends the 8-byte record header and the body as **two separate SysEx messages**. The receiver just concatenates.

**IDs:** every model and parameter ID is an **index into `P38SymbolTable.dat`**, which is in the app's Resources folder. `catalog/symbols.json` holds that table. Examples:
- 1 = `Drive`, 17 = `Bass`
- 124 = `HD2_AmpTucknGo`
- 607 = `MM_AppNullModel_Mono`, the null model that turns Comp, Synth and Drive off

**Value types:** `2` = int, `3` = bool, `4` = float32, `0x11` = string (16-byte buffer). The device insists on the right one per param (spec §8.4):
- knobs are **float** (`0x04`)
- selectors with three or more positions are **int** (`0x02`), numbered 0..n-1 in the order the app shows them (GRIT Mid Freq 0 = 220 Hz, 1 = 800 Hz, 2 = 3000 Hz)
- two-position controls are **bool** (`0x03`), even when they are not on/off (LA COMP Type: 0 = Compress, 1 = Limit)

The plist calls all non-float params `int`, so the wire type comes from `catalog/models.json` (`type`), which takes it from the spec.

**Turning a block off:** there is no enable flag; you set the slot to its **own** null model (spec §8.3). Every slot except the Gate can be off, **the Amp included** (spec 1.2), and every null model is confirmed on the wire:

| slot | null model |
|---|---|
| 0 Gate | none: the Gate cannot be turned off |
| 2 Amp | `HD2_AppNullModelMono` = 82, the same as the Cab (capture 11) |
| 3 Cab | `HD2_AppNullModelMono` = 82 (not 607) |
| 4 Comp | `MM_AppNullModel_Mono` = 607 |
| 5 Synth, 6 Drive | `MM_AppNullModel_Mono` = 607 |
| 7 Mod/Delay | `MM_AppNullModel_Stereo` = 349 |

**Hidden params:** some params have no control in the app but are still part of the device state, e.g. LA COMP `Emphasis`, `Mix`, `Level` and MODERN `Distortion` (not in the plist at all; keep it at 1). They are in the catalog with `hidden: true`.

### Slots

| slot | block |
|---|---|
| 0 | Gate |
| 1 | ? (never queried) |
| 2 | Amp |
| 3 | Cab |
| 4 | FX0 (comp in the default bass preset) |
| 5 | FX1 |
| 6 | FX2 |
| 7 | FX3 (stereo, mod/delay) **?** |

### Host → device

Every request gets exactly one `0x01 RESPONSE`, **in order**.

| cmd | name | body | response body |
|---|---|---|---|
| 0x01 | PING (app sends about every 5 s) | — | 4 bytes (`00000002` or `00000000`) **?** |
| 0x06 | GET_PRESET_NAME | u32 index | status, 0x11, name |
| 0x07 | GET_SLOT_MODEL | u32 slot | status, u32 modelId |
| 0x08 | SET_SLOT_MODEL | u32 slot, u32 modelId | status |
| 0x09 | GET_PARAM | u32 slot, u32 paramId | status, u32 type, value |
| 0x0A | SET_PARAM | u32 slot, u32 paramId, u32 type, value | status |
| 0x0B | ? GET (arg 0) | u32 0 | float (160.0 here; tempo?) |
| 0x0D | ? (arg 12) | u32 12 | int; sent before and after each preset's reads, possibly begin/end |
| 0x0E | SELECT_PRESET | u32 index (0–6 seen) | status |

A status of 0 means OK.

### Device → host (unsolicited)

| cmd | name | body |
|---|---|---|
| 0x02 | PRESET_CHANGED | `02, index, 03, 00` |
| 0x03 | SLOT_MODEL_CHANGED | slot, modelId. A new amp also sends its matching cab. |
| 0x04 | PARAM_CHANGED | same body as SET_PARAM (also echoes the app's own writes) |
| 0x06 | STATE **?** | id (15–18), type 3, value; sent twice each on preset load (footswitch/LED state?) |

### Worked examples (from the captures)

```
Drive = 0.5        0A 00 00 00 10 00 00 00 | 02 00 00 00 01 00 00 00 04 00 00 00 00 00 00 3F
Comp (FX0) off     08 00 00 00 08 00 00 00 | 04 00 00 00 5F 02 00 00        (607 = Comp's null model)
Cab off            08 00 00 00 08 00 00 00 | 03 00 00 00 52 00 00 00        (82 = Cab's null model)
Amp off            08 00 00 00 08 00 00 00 | 02 00 00 00 52 00 00 00        (82 = Amp's null model too)
GRIT MidFreq = 2   0A 00 00 00 10 00 00 00 | 02 00 00 00 82 00 00 00 02 00 00 00 02 00 00 00   (int)
LA COMP Type = 1   0A 00 00 00 10 00 00 00 | 04 00 00 00 82 02 00 00 03 00 00 00 01 00 00 00   (bool)
Amp → SV Beast     08 00 00 00 08 00 00 00 | 02 00 00 00 80 00 00 00        (128)
Preset 3           0E 00 00 00 04 00 00 00 | 03 00 00 00
```

## 3. Tools

```
uv run reference/podx.py selftest                 # codec + app-layer checks
uv run reference/podx.py decode captures/*.mmon   # readable transcript (MIDI Monitor files, .syx, or hex text)
uv run reference/podx.py raw    capture.mmon      # transport-level hexdump
uv run --with python-rtmidi reference/podx.py demo   # live: reads slots, nudges Drive, restores it
```

```python
# from reference/, or with it on sys.path
from podx import PodExpress
pod = PodExpress()
pod.select_preset(2)
print(pod.preset_name(2), pod.slot_model(2))
pod.set_param(2, "Drive", 0.7)                   # wire type (float) comes from the catalog
pod.set_param(2, "MidFreq", 2)                   # int; ambiguous params need model=..., e.g. Comp Ratio
pod.turn_off(4)                                  # Comp off with the slot's own null model (607)
pod.turn_off(3)                                  # Cab off: 82
pod.turn_off(2)                                  # Amp off: 82 as well (a DI tone); only the Gate cannot be off
```

Model catalog and preset schema (run from the repo root):

```
uv run tools/extract_pod_catalog.py "/Applications/Line6/POD Express Edit.app"   # plist + overlay -> catalog/models.json
uv run tools/check_pod_catalog.py                                               # models.json vs spec Appendix A and §8.3
uv run tools/gen_schema.py modelers/line6/podexpress/bass                       # -> schema/preset.schema.json
uv run tools/validate_preset.py modelers/line6/podexpress/bass/schema/examples/*.json
```

Files:
- `captures/*.mmon`: the five raw MIDI Monitor captures (evidence; never edit). `decoded/decoded_*.txt` are their transcripts, and `podx.py decode` reproduces them byte for byte.
- `catalog/symbols.json`: the symbol table (wire IDs).
- `catalog/models.json`: slots (with each slot's null model and whether it can be off), allowed models per slot, and every model's params: id, **wire** type, engine range, default, UI label, selector `options` in wire order, `hidden`. Derived from the app's `AssetDefs.plist` and `P38SymbolTable.dat` (not in the repo) with the overlay merged on top.
- `catalog/ui_overrides.json`: the hand-recorded overlay, and the **only** place hand corrections live: wire types, UI labels and options, hidden params, range and default fixes from read-back, the wire-only MODERN `Distortion`, per-slot null models. Edit it, re-run the extractor, then `gen_schema.py`.
- `schema/preset.schema.json`: the preset contract (generated; do not edit). int and bool params are both JSON integers (bool = 0 | 1); descriptions list option labels and mark hidden params. The Gate's `model` is not nullable; every other slot, the Amp included, accepts `null` (block off). `schema/examples/` has valid and invalid presets.
- `device.json`: manifest (device id `line6.podexpress.bass`, spec version, capabilities, paths).
- `spec/PodExpressBassProtocolDefinition.md`: the protocol spec, source of truth.

## 4. Still open

- Connect handshake. Your captures started after the app had already connected, so it's unknown whether one is needed; the device answered requests without one.
- Slot 1, and commands 0x0B, 0x0D and 0x06.
- Writing or saving presets.
- Which model IDs are valid per slot is now in `catalog/models.json`, from the assets in `AssetDefs.plist` compatible with device 2424839. Delay models in slot 7 are still inferred.
- UI labels for the non-amp selectors (DELUXE Ratio, MUTANT Mode/Range/Drive, Note values, Bit Depth, Sample Rate); the values are known, the labels are not (spec §12 item 10).
- The Gate's defaults were not re-read; the six cabs other than 1x15 Ampeg B15 have no fresh-select read either.
