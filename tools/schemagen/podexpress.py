"""Preset schema generator for the Line 6 POD Express Bass (spec 1.1).

Input: `catalog/models.json` (tools/extract_pod_catalog.py, plist + UI overlay)
and `catalog/symbols.json`. The shape was approved in plan 0002b task 3:

  { "meta": {...},
    "slots": { "<block>": { "model": <model symbol> | null, "params": { <param symbol>: value } } } }

- `model: null` turns the block off: the driver sends that slot's null model
  (spec §8.3, per slot). Slots that cannot be off (the Gate) do not accept null.
- `params` may be partial. A missing param takes the catalog default, and
  the driver writes every param, so the preset still fully defines the state.
- Values are engine units (spec §8.5). `int` and `bool` params are both JSON
  integers (bool = 0 | 1), so presets do not depend on the wire type; the
  driver sends the catalog's wire type (spec §8.4).
- Cab may be omitted: the device sets it from the Amp (spec §8.2).
- Slot 1 (unknown, spec §8.2) is excluded.
"""
import json
import os

from .common import DRAFT, meta_schema, schema_id

MODELS_JSON = os.path.join("catalog", "models.json")
SYMBOLS_JSON = os.path.join("catalog", "symbols.json")
OPTIONAL_BLOCKS = {"Cab"}
WIRE_CODE = {"float": "0x04", "int": "0x02", "bool": "0x03"}


def _param_schema(model, p):
    where = f"{model['symbol']}.{p['symbol']}"
    if p["type"] in ("int", "bool"):
        if not (isinstance(p["default"], int) and p["min"] <= p["default"] <= p["max"]):
            raise SystemExit(f"error: {where}: invalid {p['type']} default {p['default']}; fix the catalog overlay")
    desc = f"{p['ui']}: engine units {p['min']}..{p['max']}"
    if p.get("display"):
        desc += f" (app shows {p['display']})"
    if p.get("options"):
        desc += "; " + ", ".join(f"{p['min'] + i} = {o}" for i, o in enumerate(p["options"]))
    desc += "."
    if p.get("hidden"):
        desc += " Hidden: no control in the app; leave it out to keep the default."
    if p.get("note"):
        desc += " " + p["note"]
    desc += f" Wire id {p['id']}, {p['type']} ({WIRE_CODE[p['type']]})."
    return {
        "type": "number" if p["type"] == "float" else "integer",
        "title": p["ui"],
        "description": desc,
        "minimum": p["min"],
        "maximum": p["max"],
        "default": p["default"],
    }


def _params_def(model):
    labels = ", ".join(f"{p['symbol']} = {p['ui']}" + (" (hidden)" if p.get("hidden") else "")
                       for p in model["params"])
    return {
        "type": "object",
        "title": f"{model['ui_name']} ({model['symbol']}) params",
        "description": ("Params left out take their `default` (catalog default). The driver writes every param. "
                        f"Names are this model's own, verbatim (preset-schema.md rule 10). App labels: {labels}."),
        "additionalProperties": False,
        "properties": {p["symbol"]: _param_schema(model, p) for p in model["params"]},
    }


def _off_text(slot, symbols):
    if not slot["can_be_off"]:
        return "The block cannot be turned off (spec §8.3): `model` is required and not nullable."
    if slot["null_model"] is None:
        return (f"null = block off; the null model for this slot is not known yet "
                f"(spec §8.3 [{slot['null_model_confidence']}]), so a driver may refuse it.")
    return (f"null = block off (wire: {symbols[slot['null_model']]} = {slot['null_model']}, "
            f"spec §8.3 [{slot['null_model_confidence']}]).")


def _slot_def(slot, models, symbols):
    allowed = [models[str(m)] for m in slot["allowed_models"]]
    rules = []
    if slot["can_be_off"]:
        rules.append({
            "if": {"required": ["model"], "properties": {"model": {"const": None}}},
            "then": {"properties": {"params": {"maxProperties": 0}}},
        })
    for m in allowed:
        rules.append({
            "if": {"required": ["model"], "properties": {"model": {"const": m["symbol"]}}},
            "then": {"properties": {"params": {"$ref": f"#/$defs/params_{m['symbol']}"}}},
        })
    desc = f"Slot {slot['index']} (preset key `{slot['preset_key']}`, {'stereo' if slot['stereo'] else 'mono'})."
    if slot["block"] == "Cab":
        desc += (" May be omitted: the device sets the Cab automatically when the Amp changes (spec §8.2)."
                 " If present, it is applied after the Amp.")
    if "note" in slot:
        desc += " " + slot["note"]
    desc += " " + _off_text(slot, symbols)
    enum = [m["symbol"] for m in allowed] + ([None] if slot["can_be_off"] else [])
    return {
        "type": "object",
        "title": slot["block"],
        "description": desc,
        "additionalProperties": False,
        "required": ["model"],
        "properties": {
            "model": {
                "enum": enum,
                "description": "; ".join(f"{m['symbol']} = {m['ui_name']}" for m in allowed)
                               + ("; " + _off_text(slot, symbols) if slot["can_be_off"] else "."),
            },
            "params": {"type": "object"},
        },
        "allOf": rules,
    }


def generate(device_dir, device):
    with open(os.path.join(device_dir, MODELS_JSON), encoding="utf-8") as fh:
        catalog = json.load(fh)
    with open(os.path.join(device_dir, SYMBOLS_JSON), encoding="utf-8") as fh:
        symbols = json.load(fh)
    models = catalog["models"]
    sid = schema_id(device)
    slots = sorted(catalog["slots"], key=lambda s: s["index"])

    defs = {}
    for s in slots:
        defs[f"slot_{s['block']}"] = _slot_def(s, models, symbols)
    for s in slots:
        for mid in s["allowed_models"]:
            m = models[str(mid)]
            defs[f"params_{m['symbol']}"] = _params_def(m)

    return {
        "$schema": DRAFT,
        "$id": sid,
        "title": f"{device['name']} preset",
        "description": ("A complete POD Express Bass preset in the device's own shape: slots and models (ADR-0002). "
                        "Generated by tools/gen_schema.py from catalog/models.json (POD spec 1.1); do not edit by hand. "
                        "Values are engine units (spec §8.5); int and bool params are JSON integers (bool = 0 | 1). "
                        "Slot 1 is excluded (unknown, spec §8.2). "
                        "meta.name is not written to the device yet (saving is not understood, spec §12 item 2)."),
        "type": "object",
        "additionalProperties": False,
        "required": ["meta", "slots"],
        "properties": {
            "meta": meta_schema(sid),
            "slots": {
                "type": "object",
                "description": "One entry per signal-chain slot. All are required except Cab.",
                "additionalProperties": False,
                "required": [s["block"] for s in slots if s["block"] not in OPTIONAL_BLOCKS],
                "properties": {s["block"]: {"$ref": f"#/$defs/slot_{s['block']}"} for s in slots},
            },
        },
        "$defs": defs,
    }
