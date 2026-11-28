---
id: 0013
title: Session manager (sans-IO, emits actions) + mbl-cli host
status: draft
layer: glue
phase: 4-glue
depends_on: [0010, 0011, 0012]
---
# Plan 0013: Session manager (sans-IO, emits actions) + mbl-cli host

> **Draft.** Goal and scope only. Tasks with checks are written when the human promotes this plan to `ready`.

## Goal
The live side: device discovery, apply Full/Diff, per-device set list strategy (Katana write-ahead slots, POD direct apply), footswitch mapping, and disconnect handling.

## Scope
- In:
  - session state machine emitting actions
  - capability-driven set list strategy
  - `mbl-cli` desktop host with midir
- Out:
  - mobile UI

## Tasks
_To be written on promotion (use `docs/templates/plan.md`)._

## Log
- 2026-11-28: draft created.
