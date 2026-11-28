---
id: 0016
title: Server-side validation with the core .wasm (WASI) in the AI proxy
status: draft
layer: glue
phase: 4-glue
depends_on: [0010]
---
# Plan 0016: Server-side validation with the core .wasm (WASI) in the AI proxy

> **Draft.** Goal and scope only. Tasks with checks are written when the human promotes this plan to `ready`.

## Goal
Reject invalid AI-generated presets before they are stored, using the same validator as the devices.

## Scope
- In:
  - WASI build of the validator
  - integration in the AI proxy
- Out:
  - the proxy itself (needs its own plan)

## Tasks
_To be written on promotion (use `docs/templates/plan.md`)._

## Log
- 2026-11-28: draft created.
