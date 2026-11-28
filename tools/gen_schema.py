#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Generate a device's preset schema from its catalog.

Usage:
  uv run tools/gen_schema.py <device dir>           # writes <device dir>/schema/preset.schema.json
  uv run tools/gen_schema.py <device dir> --check   # exit 1 if the committed schema is stale
  uv run tools/gen_schema.py <device dir> --stdout

Dispatches on `device.json` `id` (see schemagen/__init__.py). Stdlib only;
the output is deterministic (same catalog -> byte-identical schema).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from schemagen import GENERATORS  # noqa: E402
from schemagen.common import load_device, render, schema_path  # noqa: E402


def generate(device_dir):
    device = load_device(device_dir)
    gen = GENERATORS.get(device.get("id"))
    if gen is None:
        sys.exit(f"error: no schema generator for device id {device.get('id')!r} "
                 f"(known: {', '.join(sorted(GENERATORS))})")
    return gen(device_dir, device)


def main():
    ap = argparse.ArgumentParser(description="Generate a device's preset schema from its catalog.")
    ap.add_argument("device_dir")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="fail if the committed schema differs")
    g.add_argument("--stdout", action="store_true", help="print instead of writing")
    a = ap.parse_args()
    text = render(generate(a.device_dir))
    out = schema_path(a.device_dir)
    if a.stdout:
        sys.stdout.write(text)
    elif a.check:
        current = open(out, encoding="utf-8").read() if os.path.exists(out) else None
        if current != text:
            sys.exit(f"stale: {os.path.relpath(out)} differs from the generator output; run tools/gen_schema.py")
        print(f"up to date: {os.path.relpath(out)}")
    else:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(f"wrote {os.path.relpath(out)}")


if __name__ == "__main__":
    main()
