# Preset schema (the contract)

> **Summary:** Each device has one JSON Schema for a *complete* preset, generated from its catalog. The AI produces it, the Glue layer validates and stores it, and the Driver consumes it. Never hand-edit a generated schema.
> **Status:** proposed. The POD schema and the shared tools exist (plan 0002b); plan 0002a adds the Katana.

## Rules

1. **One schema per device and spec version:** `modelers/<…>/schema/preset.schema.json`, `$id` = schema id.
2. **Generated, not written by hand.** `uv run tools/gen_schema.py <device dir>` reads the device's catalog and emits the schema. It dispatches on `device.json` `id` to a per-device generator in `tools/schemagen/`. The POD reads `catalog/models.json`; the Katana will read `addresses.json` (plan 0002a). A catalog change regenerates the schema in the same commit; `--check` fails if the committed schema is stale. Generators use the stdlib only and their output is deterministic.
3. **Device-native shape.** The schema mirrors the device's own structure, so schemas **differ in shape**, not just in values:
   - Katana: blocks and variations, e.g. `Drive(1).drive-type`
   - POD: slots and models, e.g. `slots.Amp.model` + `slots.Amp.params.Drive`
   There are no cross-device field names (ADR-0002). Each device's conventions (labels vs symbols, units, optional parts) are documented in its schema's `description`s.
4. **Complete, not a diff.** A preset fully defines the device state that the driver applies. Defaults come from the catalog (Katana `init`, POD `default`). A schema may let a preset leave a value out *only* where the default is fixed by the catalog; the driver then writes the default, never "whatever the device has". The POD allows partial `params` this way.
5. **Enums are labels.** Use `"BASS DI"`, not `12`. Ranges are user units (before `ofs`). Device-native exception: the POD names models by their wire symbol (`"HD2_AmpGCougar800"`, its UI name PUNCH is in the schema description), and its values are engine units (spec §8.5) because that is what the device stores. Selectors and two-position controls are **JSON integers**: `int` params take 0..n-1 in the app's order, `bool` params take 0 or 1 (never `true`/`false`). The schema description of each such param lists its labels in order, e.g. LA COMP `Type`: "0 = Compress, 1 = Limit". The wire type (int `0x02` vs bool `0x03`, spec §8.4) is the driver's concern and comes from the catalog, so a preset never depends on it.
6. **Meta block (shared by all devices):** `{ schema, name, intent?, notes?, generated_by? }`. `meta.schema` is the **only** field the glue reads; it routes the preset to a driver (ADR-0007).
7. **Versioning:** a schema version is bumped when the catalog changes shape. Drivers list the versions they accept and migrate older presets; `StateRead` emits the current version. Library data is never rewritten silently.
8. **The driver re-validates.** Validation in tonelab, the AI harness or the glue is a convenience; the driver's entry check is authoritative.
9. **Validating by hand:** `uv run tools/validate_preset.py <preset.json> ...` finds the schema through `meta.schema`, uses `jsonschema` if installed (`uv run --with jsonschema …`) and otherwise a built-in checker for the keyword subset the generators emit (`tools/schemagen/common.py`). Errors read `path: message`, e.g. `slots.Amp.params.Drive: 1.5 is greater than the maximum of 1`.
10. **Param names are the catalog's, verbatim.** Names are not normalised across models, even when two models share a control: the POD's STUDIO amp uses `"Ch Vol"` and `"Mid Freq"` (with spaces), while GRIT uses `ChVol` and `MidFreq`. Always take names from the chosen model's `params_<symbol>` definition in the schema, never from another model. A param in the catalog may not have a knob in the app's UI (e.g. LA COMP `Emphasis`, `Mix`, `Level`); it is still part of the device state, and a preset that leaves it out gets the catalog default (rule 4). Each model's schema description lists the app's UI label for every param, and marks params with no UI control.

## Example (Katana, abbreviated)

```json
{
  "meta": { "schema": "boss.katana.bass110@1.0", "name": "Don't Stop Believin'", "intent": "Journey, warm round pick tone" },
  "select": { "comp": "G", "drive": "R", "fx1": "G", "fx2": "Y", "amp_shape": "OFF" },
  "Knob": { "panel-amp-type": "VINTAGE", "panel-amp-gain": 45, "panel-amp-volume": 60 },
  "Drive(2)": { "drive-type": "BASS OD", "drive-drive": 30 }
}
```

## Example (POD Express Bass)

Schema: `modelers/line6/podexpress/bass/schema/preset.schema.json`; more in `schema/examples/`.

```json
{
  "meta": { "schema": "line6.podexpress.bass@1.0", "name": "Don't Stop Believin'", "intent": "Journey, warm round pick tone" },
  "slots": {
    "Gate": { "model": "MM_GateNoiseGateMono", "params": { "Threshold": -60 } },
    "Amp": { "model": "P38_AmpSVBeastNrm", "params": { "Drive": 0.3, "Mid": 0.62, "MidFreq": 1 } },
    "Cab": { "model": "HD2_CabMicIr_8x10SVTAV", "params": { "HighCut": 9000 } },
    "Comp": { "model": "MM_LAStudioComp_Mono", "params": { "PeakReduction": 0.45 } },
    "Synth": { "model": null },
    "Drive": { "model": null },
    "ModDelay": { "model": null }
  }
}
```

- Every slot except `Cab` is required (slot 1 is unknown and excluded). `model` is one of the slot's allowed models, or `null` for "block off". The null model is **per slot** (spec §8.3): the driver sends Cab NONE as `HD2_AppNullModelMono` (82) and Comp off as `MM_AppNullModel_Mono` (607), and each slot's schema description names its own. The **Gate cannot be turned off**, so `slots.Gate.model` is not nullable. Every other slot may be off; the Amp sends `HD2_AppNullModelMono` (82), like the Cab (spec 1.2).
- `params` holds only params of the chosen model, in engine units; any left out take the catalog default.
- **Hidden params** (no control in the app, e.g. LA COMP `Emphasis`/`Mix`/`Level`, MODERN `Distortion`) are valid like any other (rule 10). Their descriptions say "Hidden"; leave them out unless there is a reason to move them.
- `Cab` may be omitted: the device sets it from the Amp (spec §8.2).
- `meta.name` is not written to the device until preset saving is understood (spec §12 item 2).
