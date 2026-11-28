---
id: 0012
title: mbl-glue library + set list model, JSON store, routing on meta.schema, validation via the driver
status: draft
layer: glue
phase: 4-glue
depends_on: [0010]
---
# Plan 0012: mbl-glue library + set list model, JSON store, routing on meta.schema, validation via the driver

> **Draft.** Goal and scope only. Tasks with checks are written when the human promotes this plan to `ready`.

## Goal
The data side of the glue: songs (intent + presets per schema id), set lists, and storage. It is tested against a fake driver.

## Scope
- In:
  - Song/Setlist model, JSON store
  - routing on `meta.schema` only (ADR-0007)
  - validation through the driver entry check
- Out:
  - sync
  - UI

## Tasks
_To be written on promotion (use `docs/templates/plan.md`)._

## Log
- 2026-11-28: draft created.
