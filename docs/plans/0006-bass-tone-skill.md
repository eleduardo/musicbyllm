---
id: 0006
title: skills/bass-tone v0: SKILL.md, generated per-device references, tone guidance; create/refine/explain modes
status: draft
layer: ai
phase: 2-ai
depends_on: [0005]
---
# Plan 0006: skills/bass-tone v0: SKILL.md, generated per-device references, tone guidance; create/refine/explain modes

> **Draft.** Goal and scope only. Tasks with checks are written when the human promotes this plan to `ready`.

## Goal
A skill that turns a song intent (or a preset plus feedback) into schema-valid presets for the POD Express and the Katana. It loads only the reference file for each requested device.

## Scope
- In:
  - `skills/bass-tone/SKILL.md` (device-agnostic workflow, output rules, validation loop)
  - `tools/gen_skill_ref.py`: catalog + schema → `references/<device id>.md` (blocks, enums, ranges) with hand-written tone-guidance sections
  - create / refine / explain modes (docs/architecture/layer-ai.md)
  - driven through `tonelab gen`
- Out:
  - calling the AI from the glue or the live path
  - evals (0007)

## Tasks
_To be written on promotion (use `docs/templates/plan.md`)._

## Log
- 2026-11-28: draft created.
