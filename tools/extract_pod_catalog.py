#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Derive the POD Express Bass model catalog (`catalog/models.json`) from an
installed POD Express Edit app plus the hand-recorded overlay.

Reads, without copying vendor files into the repo:
  <app>/Contents/Resources/AssetDefs.plist      models, params, ranges, defaults
  <app>/Contents/Resources/P38SymbolTable.dat   symbol table (wire IDs)
  catalog/ui_overrides.json                     hand corrections: wire types, UI labels and
                                                options, hidden params, range/default fixes,
                                                wire-only params, per-slot null models

Usage:
  uv run tools/extract_pod_catalog.py "/Applications/Line6/POD Express Edit.app" [-o OUT] [--overlay FILE]

OUT defaults to modelers/line6/podexpress/bass/catalog/models.json. The output
is deterministic: the same inputs always give byte-identical JSON. The vendor
files themselves are never written to the repo; only this derived JSON is.
The overlay is the only place hand corrections live; this script holds none.

Spec: modelers/line6/podexpress/bass/spec/PodExpressBassProtocolDefinition.md
(§8.1 symbol table, §8.2 slots, §8.3 null models, §8.4 wire types, Appendix A catalog).
"""
import argparse
import json
import os
import plistlib
import struct
import sys

DEVICE_ID = 2424839  # 0x250007, POD Express Bass (spec §2)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEVICE_DIR = os.path.join(REPO, "modelers", "line6", "podexpress", "bass")
DEFAULT_OUT = os.path.join(DEVICE_DIR, "catalog", "models.json")
DEFAULT_OVERLAY = os.path.join(DEVICE_DIR, "catalog", "ui_overrides.json")
SYMBOLS_JSON = os.path.join(DEVICE_DIR, "catalog", "symbols.json")

# Spec §8.2 structure (not a correction). Slot 1 is unknown and excluded. `categories` maps the slot to the
# AssetDefs.plist categories (categoryFriendlyName) whose models it accepts.
SLOTS = [
    dict(index=0, block="Gate", preset_key="Gate", stereo=False, categories=["GATE"]),
    dict(index=2, block="Amp", preset_key="P38GroupAmp", stereo=False, categories=["AMP"]),
    dict(index=3, block="Cab", preset_key="Cab", stereo=False, categories=["CAB"]),
    dict(index=4, block="Comp", preset_key="FX0", stereo=False, categories=["COMP"]),
    dict(index=5, block="Synth", preset_key="FX1", stereo=False, categories=["SYNTH"]),
    dict(index=6, block="Drive", preset_key="FX2", stereo=False, categories=["DIST"]),
    dict(index=7, block="ModDelay", preset_key="FX3", stereo=True, categories=["MOD", "DELAY"],
         note="Delay models in slot 7 are [I] (spec §8.2, §12 item 3)."),
]
WIRE_TYPES = ("float", "int", "bool")  # spec §8.4: 0x04, 0x02, 0x03
CONTROL_TYPES = {"selector": "int", "switch": "bool"}  # spec §8.4 [C]
PARAM_KEYS = {"control", "ui", "options", "type", "min", "max", "default", "display", "note", "evidence"}
ADD_KEYS = PARAM_KEYS | {"add", "id", "insert_after"}
# Output key order for a param in models.json.
PARAM_ORDER = ("id", "symbol", "ui", "type", "min", "max", "default", "options", "hidden", "display", "note",
               "source", "overrides")


def read_symbols(path):
    """Spec §8.1. The header's second u32 is documented as the pool size, but
    in the 1.20 app it equals the total file length; it is not used here."""
    data = open(path, "rb").read()
    count, _ = struct.unpack_from("<II", data, 0)
    base = 8 + 12 * count
    names = []
    for i in range(count):
        off, _crc, length = struct.unpack_from("<III", data, 8 + 12 * i)
        names.append(data[base + off:base + off + length].decode("ascii"))
    return names


def f32(x):
    """The engine stores values as float32. Return the shortest decimal that
    round-trips to the same float32, as an int when it is integral."""
    want = struct.pack("<f", x)
    for digits in range(0, 10):
        cand = round(x, digits)
        if struct.pack("<f", cand) == want:
            break
    else:
        cand = x
    return int(cand) if float(cand).is_integer() else cand


class OverlayError(SystemExit):
    pass


def fail(msg):
    raise OverlayError(f"error: {msg}")


def _merge_param(model_sym, base, ov, sym_id):
    """Apply one overlay entry to a param and check the result."""
    where = f"overlay {model_sym}.{base['symbol']}"
    unknown = set(ov) - PARAM_KEYS
    if unknown:
        fail(f"{where}: unknown keys {sorted(unknown)}")
    p = dict(base)
    changed = []
    for key in ("ui", "type", "min", "max", "default"):
        if key in ov and ov[key] != base[key]:
            p[key] = ov[key]
            changed.append(key)
    if p["type"] not in WIRE_TYPES:
        fail(f"{where}: type {p['type']!r} is not one of {WIRE_TYPES}")
    control = ov.get("control")
    if control in CONTROL_TYPES and p["type"] != CONTROL_TYPES[control]:
        fail(f"{where}: a {control} must have wire type {CONTROL_TYPES[control]}, not {p['type']}")
    if p["type"] in ("int", "bool"):
        lo, hi, d = p["min"], p["max"], p["default"]
        if not all(isinstance(v, int) for v in (lo, hi, d)) or not lo <= d <= hi:
            fail(f"{where}: {p['type']} param needs integer min/max/default with min <= default <= max, "
                 f"got {lo}..{hi} default {d}; correct it in the overlay")
        if p["type"] == "bool" and (lo, hi) != (0, 1):
            fail(f"{where}: a bool param must be 0..1")
    if "options" in ov:
        opts = ov["options"]
        if p["type"] not in ("int", "bool") or len(opts) != p["max"] - p["min"] + 1:
            fail(f"{where}: {len(opts)} options for a {p['type']} param with range {p['min']}..{p['max']}")
        p["options"] = list(opts)
    if control == "hidden":
        p["hidden"] = True
    for key in ("display", "note"):
        if key in ov:
            p[key] = ov[key]
    if changed and p["source"] != "wire":
        p["overrides"] = changed
    return {k: p[k] for k in PARAM_ORDER if k in p}


def build(resources, overlay_path=DEFAULT_OVERLAY):
    symbols = read_symbols(os.path.join(resources, "P38SymbolTable.dat"))
    if os.path.exists(SYMBOLS_JSON):
        with open(SYMBOLS_JSON) as fh:
            if json.load(fh) != symbols:
                fail(f"P38SymbolTable.dat differs from {SYMBOLS_JSON}; update the symbols first")
    sym_id = {name: i for i, name in enumerate(symbols)}

    with open(overlay_path, encoding="utf-8") as fh:
        overlay = json.load(fh)
    ov_models = overlay.get("models", {})
    ov_slots = overlay.get("slots", {})
    unlisted = {m for m, o in ov_models.items() if o.get("include_unlisted")}

    with open(os.path.join(resources, "AssetDefs.plist"), "rb") as fh:
        plist = plistlib.load(fh)

    models, by_category, skipped = {}, {}, []
    for cat in plist["Categories"]:
        cname = cat["categoryFriendlyName"]
        for asset in cat["assets"]:
            eid = asset["engineID"]
            listed = DEVICE_ID in (asset.get("compatibleDevices") or [])
            if not listed and eid not in unlisted:
                continue
            if eid not in sym_id:
                skipped.append(eid)  # UI-only "NONE" entries (spec §8.3)
                continue
            params = []
            for p in asset["assetParameters"]:
                pname = p["engineID"]
                if pname not in sym_id:
                    fail(f"param {pname!r} of {eid} is not in the symbol table")
                params.append({
                    "id": sym_id[pname],
                    "symbol": pname,
                    "ui": p["displayName"],
                    "type": "int" if p["isIntParam"] else "float",
                    "min": f32(p["minEngineValue"]),
                    "max": f32(p["maxEngineValue"]),
                    "default": f32(p["defaultEngineValue"]),
                    "source": "plist",
                })
            mid = sym_id[eid]
            if mid in models:
                fail(f"model {eid} appears twice")
            ov = ov_models.get(eid, {})
            model = {"symbol": eid, "ui_name": ov.get("ui_name", asset["friendlyNameLong"]), "category": cname}
            if not listed:
                model["source"] = "plist-unlisted"
            if "note" in ov:
                model["note"] = ov["note"]
            model["params"] = _merge_params(eid, params, ov.get("params", {}), sym_id)
            models[mid] = model
            by_category.setdefault(cname, []).append(mid)

    known = {m["symbol"] for m in models.values()}
    for eid in ov_models:
        if eid not in known:
            fail(f"overlay model {eid!r} is not a model of this device")

    if set(ov_slots) != {s["block"] for s in SLOTS}:
        fail(f"overlay slots {sorted(ov_slots)} must be exactly {[s['block'] for s in SLOTS]}")
    slots, assigned = [], set()
    for s in SLOTS:
        allowed = [m for c in s["categories"] for m in by_category.get(c, [])]
        assigned.update(allowed)
        o = ov_slots[s["block"]]
        entry = {k: s[k] for k in ("index", "block", "preset_key", "stereo")}
        entry["can_be_off"] = o.get("can_be_off", True)
        null = o.get("null_model")
        if null is not None and null not in sym_id:
            fail(f"overlay slots.{s['block']}.null_model {null!r} is not in the symbol table")
        if null is not None and not entry["can_be_off"]:
            fail(f"overlay slots.{s['block']}: a null model for a slot that cannot be off")
        entry["null_model"] = sym_id[null] if null is not None else None
        if entry["can_be_off"]:
            entry["null_model_confidence"] = o.get("confidence", "?")
        entry["allowed_models"] = allowed
        if "note" in s:
            entry["note"] = s["note"]
        slots.append(entry)
    orphans = sorted(set(models) - assigned)
    if orphans:
        fail(f"models with no slot: {[models[m]['symbol'] for m in orphans]}")

    return {
        "device": "line6.podexpress.bass",
        "source": ("POD Express Edit AssetDefs.plist + P38SymbolTable.dat, with catalog/ui_overrides.json "
                   "merged on top (tools/extract_pod_catalog.py)"),
        "slots": slots,
        "ui_only_models": sorted(skipped),
        "models": {str(k): models[k] for k in sorted(models)},
    }


def _merge_params(eid, params, ov_params, sym_id):
    by_sym = {p["symbol"]: p for p in params}
    for name, ov in ov_params.items():
        if ov.get("add"):
            if name in by_sym:
                fail(f"overlay {eid}.{name}: add: true, but the plist already has this param")
            unknown = set(ov) - ADD_KEYS
            if unknown:
                fail(f"overlay {eid}.{name}: unknown keys {sorted(unknown)}")
            for key in ("id", "type", "min", "max", "default", "insert_after"):
                if key not in ov:
                    fail(f"overlay {eid}.{name}: an added param needs {key!r}")
            if sym_id.get(name) != ov["id"]:
                fail(f"overlay {eid}.{name}: id {ov['id']} but the symbol table has {sym_id.get(name)}")
        elif name not in by_sym:
            fail(f"overlay {eid}.{name}: the model has no such param (wire-only params need add: true)")
    out = []
    for p in params:
        ov = ov_params.get(p["symbol"])
        out.append(_merge_param(eid, p, ov, sym_id) if ov else p)
        if not ov:
            if p["type"] == "int" and not (isinstance(p["default"], int) and p["min"] <= p["default"] <= p["max"]):
                fail(f"{eid}.{p['symbol']}: int default {p['default']} is invalid; correct it in the overlay")
    for name, ov in ov_params.items():
        if ov.get("add"):
            after = [i for i, p in enumerate(out) if p["symbol"] == ov["insert_after"]]
            if not after:
                fail(f"overlay {eid}.{name}: insert_after {ov['insert_after']!r} is not a param of the model")
            base = {"id": ov["id"], "symbol": name, "ui": ov.get("ui", name), "type": ov["type"],
                    "min": ov["min"], "max": ov["max"], "default": ov["default"], "source": "wire"}
            rest = {k: v for k, v in ov.items() if k not in ("add", "id", "insert_after")}
            p = _merge_param(eid, base, rest, sym_id)
            out.insert(after[0] + 1, p)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("app", help="path to 'POD Express Edit.app' (or its Contents/Resources)")
    ap.add_argument("-o", "--out", default=DEFAULT_OUT)
    ap.add_argument("--overlay", default=DEFAULT_OVERLAY, help="hand-recorded overlay (default: catalog/ui_overrides.json)")
    a = ap.parse_args()
    res = a.app
    if os.path.isdir(os.path.join(res, "Contents", "Resources")):
        res = os.path.join(res, "Contents", "Resources")
    catalog = build(res, a.overlay)
    text = json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    n_params = sum(len(m["params"]) for m in catalog["models"].values())
    print(f"wrote {os.path.relpath(a.out)}: {len(catalog['models'])} models, {n_params} params")


if __name__ == "__main__":
    main()
