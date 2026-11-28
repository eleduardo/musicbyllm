#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check catalog/models.json against the POD spec (1.1): Appendix A and §8.3.

Every model and param listed in Appendix A must appear in models.json with the
same id, symbol, wire type (float | int | bool), range and default (compared as
float32, the engine's storage type), UI label, selector options and hidden
flag, and in the slot that Appendix A names. UI cells read:
  "Mid Freq (220 Hz / 800 Hz / 3000 Hz)"  label + options in wire order
  "Bass (dB)"                              label; the parenthesis is display-only
  "(hidden)"                               no control in the app
The Gate and extra Amp param ids from the Appendix A notes, and the per-slot
null models of the §8.3 table, are checked too.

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


def parse_ui(cell):
    """UI cell -> (label | None, options | None, hidden)."""
    if cell == "(hidden)":
        return None, None, True
    m = re.match(r"^(.*?) \(([^)]*)\)$", cell)
    if m and " / " in m.group(2):
        return m.group(1), [o.strip() for o in m.group(2).split(" / ")], False
    if m:
        return m.group(1), None, False  # e.g. "(dB)": display-only
    return cell, None, False


def parse_null_models(text):
    """§8.3 table -> {slot index: (can_be_off, null model id | None, confidence | None)}."""
    body = text[text.index("### 8.3"):text.index("### 8.4")]
    out = {}
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or not re.match(r"\d+ ", cells[0]):
            continue
        slots = [int(n) for n in re.findall(r"(\d+) [A-Z]", cells[0])]
        if "cannot be turned off" in cells[1]:
            entry = (False, None, None)
        else:
            mid = re.search(r"= \*\*(\d+)\*\*", cells[1])
            tag = re.search(r"\[([CSI?])\]", cells[1] if not mid else cells[2])
            entry = (True, int(mid.group(1)) if mid else None, tag.group(1) if tag else None)
        for n in slots:
            out[n] = entry
    return out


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
            name, pid, typ, rng, default, ui_cell = cells
            lo, hi = rng.split("..")
            ui, options, hidden = parse_ui(ui_cell)
            models[cur]["params"].append(dict(symbol=name, id=int(pid), type=typ, min=lo, max=hi,
                                              default=default, ui=ui, options=options, hidden=hidden))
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
            if sp["type"] not in ("float", "int", "bool"):
                errors.append(f"{pw}: spec type {sp['type']!r} is not a wire type")
            for key in ("symbol", "type"):
                if p[key] != sp[key]:
                    errors.append(f"{pw}: {key} {p[key]!r} != spec {sp[key]!r}")
            if sp["ui"] is not None and p["ui"] != sp["ui"]:
                errors.append(f"{pw}: ui {p['ui']!r} != spec {sp['ui']!r}")
            if p.get("options") != sp["options"]:
                errors.append(f"{pw}: options {p.get('options')!r} != spec {sp['options']!r}")
            if bool(p.get("hidden")) != sp["hidden"]:
                errors.append(f"{pw}: hidden {bool(p.get('hidden'))} != spec {sp['hidden']}")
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

    # §8.3: per-slot null models.
    spec_null = parse_null_models(open(spec_path, encoding="utf-8").read())
    for slot in cat["slots"]:
        where = f"slot {slot['index']} ({slot['block']})"
        want = spec_null.get(slot["index"])
        if want is None:
            errors.append(f"{where}: not in the spec §8.3 table")
            continue
        got = (slot.get("can_be_off"), slot.get("null_model"), slot.get("null_model_confidence"))
        if got != want:
            errors.append(f"{where}: (can_be_off, null_model, confidence) {got} != spec §8.3 {want}")

    for e in errors:
        print("FAIL", e)
    print(f"checked {len(spec_models)} models and {n_params} params from Appendix A, "
          f"{len(spec_null)} slots from §8.3: "
          f"{'OK' if not errors else f'{len(errors)} mismatches'}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
