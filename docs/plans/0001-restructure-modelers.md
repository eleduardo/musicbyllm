---
id: 0001
title: Restructure modelers/ to the target layout and add device.json manifests
status: done
layer: modeler
phase: 0-contract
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
- [x] all checks pass
- [x] roadmap shows 0001 done

## Log
- 2026-11-28: plan written.
- 2026-11-28: started on branch `plan/0001-restructure-modelers`. Baseline: both selftests pass from the repo root.
- 2026-11-28: done. What changed:
  - Both devices now use `spec/ catalog/ reference/ decoded/` (+ `captures/` for the Katana), all moved with `git mv`. Only `README.md` and `device.json` remain at each device root. No `schema/` yet; plan 0002 creates it.
  - Drivers: one-line path change each (`katana.py` `catalog()`, `podx.py` `symbols()`) to `../catalog/`. Selftests pass from the repo root, from `reference/`, and when imported from an unrelated cwd (615 catalog entries, 720 symbols).
  - `device.json` for both devices, every capability annotated in `notes` with its spec section and confidence. Katana uses the plan's values. POD: `slots: 7` (presets 0–6 observed, §8.6), `can_write_slot` and `apply_cost_ms` are `null` (saving not captured; no apply timing).
  - Katana `decoded/` regenerated from `captures/`: all 12 transcripts byte-identical (headers print only the basename), so no diff to commit. POD transcripts moved only; their captures aren't in the repo.
  - AGENTS.md commands and spec pointer, root README device table and folder list, and both device READMEs updated. The Katana README's stale `messages/katana/bass110/` reference now points at `captures/`.
- Surprises:
  - `podx.py` silently tolerates a missing `symbols.json`, so after the move its selftest failed with an unclear `ValueError` rather than a missing-file error. The check therefore also verifies that the symbols actually load.
  - "slot" means a stored preset location in `device.json` but a signal-chain block in the POD spec. The POD notes spell this out.
  - Katana `apply_cost_ms: 1200` matches the spec's full-patch *read* time, not a measured apply.
- Follow-ups in the roadmap Inbox: stale path references inside both specs and the `katana.py` docstring (spec content / non-lookup code, out of scope); make `podx.py` fail loudly on a missing catalog; measure Katana apply cost; a `device.json` schema and possibly renaming `slots`.
