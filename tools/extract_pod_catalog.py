#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Derive the POD Express Bass model catalog (`catalog/models.json`) from an
installed POD Express Edit app.

Reads, without copying anything into the repo:
  <app>/Contents/Resources/AssetDefs.plist      models, params, ranges, defaults
  <app>/Contents/Resources/P38SymbolTable.dat   symbol table (wire IDs)

Usage:
  uv run tools/extract_pod_catalog.py "/Applications/Line6/POD Express Edit.app" [-o OUT]

OUT defaults to modelers/line6/podexpress/bass/catalog/models.json. The output
is deterministic: the same app always gives byte-identical JSON. The vendor
files themselves are never written to the repo; only this derived JSON is.

Spec: modelers/line6/podexpress/bass/spec/PodExpressBassProtocolDefinition.md
(§8.1 symbol table, §8.2 slots, §8.3 null models, Appendix A catalog).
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
SYMBOLS_JSON = os.path.join(DEVICE_DIR, "catalog", "symbols.json")

# Spec §8.2. Slot 1 is unknown and excluded. `categories` maps the slot to the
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
NULL_MODELS = {"mono": 607, "stereo": 349}  # spec §8.3; checked against the symbol table

# Assets the plist does not list as compatible with the device, but which the
# device reports on the wire (spec §8.2: slot 0 = MM_GateNoiseGateMono [C]).
UNLISTED_ASSETS = {"MM_GateNoiseGateMono"}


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


def build(resources):
    symbols = read_symbols(os.path.join(resources, "P38SymbolTable.dat"))
    if os.path.exists(SYMBOLS_JSON):
        with open(SYMBOLS_JSON) as fh:
            if json.load(fh) != symbols:
                sys.exit(f"error: P38SymbolTable.dat differs from {SYMBOLS_JSON}; update the symbols first")
    sym_id = {name: i for i, name in enumerate(symbols)}
    for kind, mid in NULL_MODELS.items():
        want = f"MM_AppNullModel_{kind.capitalize()}"
        if symbols[mid] != want:
            sys.exit(f"error: symbol {mid} is {symbols[mid]!r}, expected {want!r}")

    with open(os.path.join(resources, "AssetDefs.plist"), "rb") as fh:
        plist = plistlib.load(fh)

    models, by_category, skipped = {}, {}, []
    for cat in plist["Categories"]:
        cname = cat["categoryFriendlyName"]
        for asset in cat["assets"]:
            eid = asset["engineID"]
            listed = DEVICE_ID in (asset.get("compatibleDevices") or [])
            if not listed and eid not in UNLISTED_ASSETS:
                continue
            if eid not in sym_id:
                skipped.append(eid)  # UI-only "NONE" entries (spec §8.3)
                continue
            params = []
            for p in asset["assetParameters"]:
                pname = p["engineID"]
                if pname not in sym_id:
                    sys.exit(f"error: param {pname!r} of {eid} is not in the symbol table")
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
                sys.exit(f"error: model {eid} appears twice")
            model = {"symbol": eid, "ui_name": asset["friendlyNameLong"], "category": cname}
            if not listed:
                model["source"] = "plist-unlisted"
                model["note"] = ("Not marked compatible in AssetDefs.plist (no compatibleDevices; its "
                                 "friendlyName is a copy of another asset's), but the device reports it "
                                 "in slot 0 and its params match the wire.")
                model["ui_name"] = "NOISE GATE"
            model["params"] = params
            models[mid] = model
            by_category.setdefault(cname, []).append(mid)

    slots, assigned = [], set()
    for s in SLOTS:
        allowed = [m for c in s["categories"] for m in by_category.get(c, [])]
        assigned.update(allowed)
        entry = {k: s[k] for k in ("index", "block", "preset_key", "stereo")}
        entry["allowed_models"] = allowed
        if "note" in s:
            entry["note"] = s["note"]
        slots.append(entry)
    orphans = sorted(set(models) - assigned)
    if orphans:
        sys.exit(f"error: models with no slot: {[models[m]['symbol'] for m in orphans]}")

    return {
        "device": "line6.podexpress.bass",
        "source": "POD Express Edit AssetDefs.plist + P38SymbolTable.dat (tools/extract_pod_catalog.py)",
        "slots": slots,
        "null_models": dict(NULL_MODELS),
        "ui_only_models": sorted(skipped),
        "models": {str(k): models[k] for k in sorted(models)},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("app", help="path to 'POD Express Edit.app' (or its Contents/Resources)")
    ap.add_argument("-o", "--out", default=DEFAULT_OUT)
    a = ap.parse_args()
    res = a.app
    if os.path.isdir(os.path.join(res, "Contents", "Resources")):
        res = os.path.join(res, "Contents", "Resources")
    catalog = build(res)
    text = json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    n_params = sum(len(m["params"]) for m in catalog["models"].values())
    print(f"wrote {os.path.relpath(a.out)}: {len(catalog['models'])} models, {n_params} params")


if __name__ == "__main__":
    main()
