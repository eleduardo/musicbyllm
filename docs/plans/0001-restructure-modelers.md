---
id: 0001
title: Restructure modelers/ to the target layout and add device.json manifests
status: in-progress
layer: modeler
depends_on: []
---
# Plan 0001: Restructure modelers/

## Goal
Every device folder follows the layout in `docs/architecture/overview.md` § Target repo layout and has a `device.json` manifest, so that tools and agents can find any device artifact without guessing.

## Read first
- `docs/architecture/overview.md` (layout, identities)
- the two `README.md` files under `modelers/`

## Scope
- In: moving files with `git mv`, fixing paths inside READMEs and drivers (`addresses.json`/`symbols.json` lookup), writing `device.json`, regenerating `decoded/`.
- Out: any change to spec content, codec logic or catalogs.

## Tasks
1. For `modelers/boss/katana/bass110` and `modelers/line6/podexpress/bass`, create `spec/ catalog/ reference/ decoded/` and move the files into them (`captures/` already exists for the Katana). **Check:** `ls` matches the target layout; no files are left at the device root except `device.json` and `README.md`.
2. Update the drivers so they find their catalog at `../catalog/`. **Check:** both `selftest` commands pass from the repo root and from the `reference/` folder.
3. Write `device.json`:
   `{ "id": "boss.katana.bass110", "spec_version": "1.0", "name": "Boss Katana-Bass 110", "spec": "spec/…md", "catalog": "catalog/addresses.json", "reference": "reference/katana.py", "capabilities": { "slots": 7, "can_write_slot": true, "apply_cost_ms": 1200 } }` and the POD equivalent (fill capabilities from its spec; use `null` where unknown and add a note). **Check:** both parse with `python3 -m json.tool`.
4. Regenerate `decoded/` with each driver's `decode` over `captures/` (Katana only; POD captures are not in the repo yet). **Check:** the output is identical to the current transcripts, apart from paths.
5. Update the `Commands` section in AGENTS.md and the device table in README.md. **Check:** the commands in AGENTS.md run.

## Done when
- [ ] all checks pass
- [ ] roadmap shows 0001 done

## Log
- 2026-11-28: plan written.
- 2026-11-28: started on branch `plan/0001-restructure-modelers`. Baseline: both selftests pass from the repo root.
