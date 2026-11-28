# Preset schema (the contract)

> **Summary:** Each device has one JSON Schema for a *complete* preset, generated from its catalog. The AI produces it, the Glue layer validates and stores it, and the Driver consumes it. Never hand-edit a generated schema.
> **Status:** proposed (plan 0002b creates the POD schema and the shared tools; plan 0002a adds the Katana).

## Rules

1. **One schema per device and spec version:** `modelers/<…>/schema/preset.schema.json`, `$id` = schema id.
2. **Generated, not written by hand.** `tools/gen_schema` reads the catalog (`addresses.json` / `symbols.json`) and emits the schema. A catalog change regenerates the schema in the same commit.
3. **Device-native shape.** The schema mirrors the device's own structure:
   - Katana: blocks and variations, e.g. `Drive(1).drive-type`
   - POD: slots and models
   There are no cross-device field names.
4. **Complete, not a diff.** A preset fully defines the device state that the driver applies. Defaults come from the catalog `init`.
5. **Enums are labels.** Use `"BASS DI"`, not `12`. Ranges are user units (before `ofs`).
6. **Meta block (shared by all devices):** `{ schema, name, intent?, notes?, generated_by? }`. `meta.schema` is the **only** field the glue reads; it routes the preset to a driver (ADR-0007).
7. **Versioning:** a schema version is bumped when the catalog changes shape. Drivers list the versions they accept and migrate older presets; `StateRead` emits the current version. Library data is never rewritten silently.
8. **The driver re-validates.** Validation in tonelab, the AI harness or the glue is a convenience; the driver's entry check is authoritative.

## Example (Katana, abbreviated)

```json
{
  "meta": { "schema": "boss.katana.bass110@1.0", "name": "Don't Stop Believin'", "intent": "Journey, warm round pick tone" },
  "select": { "comp": "G", "drive": "R", "fx1": "G", "fx2": "Y", "amp_shape": "OFF" },
  "Knob": { "panel-amp-type": "VINTAGE", "panel-amp-gain": 45, "panel-amp-volume": 60 },
  "Drive(2)": { "drive-type": "BASS OD", "drive-drive": 30 }
}
```
