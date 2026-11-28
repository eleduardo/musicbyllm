#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check catalog/models.json against the POD spec's Appendix A.

Every model and param listed in Appendix A must appear in models.json with the
same id, symbol, type, range and default (compared as float32, the engine's
storage type), and in the slot that Appendix A names. The Gate and extra Amp
param ids from the Appendix A notes are checked too.

Usage:
  uv run tools/check_pod_catalog.py [SPEC.md] [MODELS.json]
Exit status 0 = all match, 1 = mismatches (listed).
"""
import json
import os
import re
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = os.path.join(REPO, "modelers", "line6", "podexpress", "bass")
SPEC = os.path.join(DEV, "spec", "PodExpressBassProtocolDefinition.md")
MODELS = os.path.join(DEV, "catalog", "models.json")


def f32(x):
    return struct.pack("<f", float(x))


def parse_appendix_a(text):
    """Return ({model_id: {symbol, slot, params: [row dicts]}}, notes_text)."""
    start = text.index("## Appendix A")
    end = text.index("## Appendix B")
    body = text[start:end]
    models, cur, slot = {}, None, None
    for line in body.splitlines():
        h = re.match(r"### (\w+) — slot (.+)$", line)
        if h:
            m = re.match(r"(\d+)", h.group(2).strip())
            slot = int(m.group(1)) if m else None
            continue
        mm = re.match(r"\*\*(.+?)\*\*: `(\w+)` = \*\*(\d+)\*\*", line)
        if mm:
            cur = int(mm.group(3))
            models[cur] = {"ui_name": mm.group(1), "symbol": mm.group(2), "slot": slot, "params": []}
            continue
        if cur is not None and line.startswith("| ") and not line.startswith("| param") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            name, pid, typ, rng, default, ui = cells
            lo, hi = rng.split("..")
            models[cur]["params"].append(dict(symbol=name, id=int(pid), type=typ,
                                              min=lo, max=hi, default=default, ui=ui))
    return models, body


def main():
    spec_path = sys.argv[1] if len(sys.argv) > 1 else SPEC
    models_path = sys.argv[2] if len(sys.argv) > 2 else MODELS
    spec_models, notes = parse_appendix_a(open(spec_path, encoding="utf-8").read())
    cat = json.load(open(models_path, encoding="utf-8"))
    models = {int(k): v for k, v in cat["models"].items()}
    slot_of = {m: s["index"] for s in cat["slots"] for m in s["allowed_models"]}
    errors, n_params = [], 0

    for mid, sm in spec_models.items():
        where = f"model {mid} ({sm['symbol']})"
        m = models.get(mid)
        if m is None:
            errors.append(f"{where}: missing from models.json")
            continue
        if m["symbol"] != sm["symbol"]:
            errors.append(f"{where}: symbol {m['symbol']!r} != spec {sm['symbol']!r}")
        if m["ui_name"] != sm["ui_name"]:
            errors.append(f"{where}: ui_name {m['ui_name']!r} != spec {sm['ui_name']!r}")
        if sm["slot"] is not None and slot_of.get(mid) != sm["slot"]:
            errors.append(f"{where}: slot {slot_of.get(mid)} != spec {sm['slot']}")
        got = {p["id"]: p for p in m["params"]}
        if len(got) != len(sm["params"]):
            errors.append(f"{where}: {len(got)} params in models.json, {len(sm['params'])} in spec")
        for sp in sm["params"]:
            n_params += 1
            pw = f"{where} param {sp['id']} ({sp['symbol']})"
            p = got.get(sp["id"])
            if p is None:
                errors.append(f"{pw}: missing")
                continue
            for key in ("symbol", "type", "ui"):
                if p[key] != sp[key]:
                    errors.append(f"{pw}: {key} {p[key]!r} != spec {sp[key]!r}")
            for key in ("min", "max", "default"):
                if f32(p[key]) != f32(sp[key]):
                    errors.append(f"{pw}: {key} {p[key]!r} != spec {sp[key]!r}")

    # Appendix A notes: Gate params and extra Amp params (wire IDs).
    gate = models.get(667)
    gate_ids = {p["symbol"]: p["id"] for p in (gate or {}).get("params", [])}
    for name, pid in re.findall(r"`(\w+)` (\d+)", notes.split("Gate is not in the catalog", 1)[1].split("\n", 1)[0]):
        n_params += 1
        if gate_ids.get(name) != int(pid):
            errors.append(f"Gate param {name} {pid}: not in models.json model 667")
    amp_ids = {(p["symbol"], p["id"]) for s in cat["slots"] if s["block"] == "Amp"
               for m in s["allowed_models"] for p in models[m]["params"]}
    amp_line = next(l for l in notes.splitlines() if l.startswith("- Amp params as seen on the wire"))
    for name, pid in re.findall(r"`(\w+)` (\d+)", amp_line):
        n_params += 1
        if (name, int(pid)) not in amp_ids:
            errors.append(f"Amp param {name} {pid}: not on any Amp model in models.json")

    for e in errors:
        print("FAIL", e)
    print(f"checked {len(spec_models)} models and {n_params} params from Appendix A: "
          f"{'OK' if not errors else f'{len(errors)} mismatches'}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
