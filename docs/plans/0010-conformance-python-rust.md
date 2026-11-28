---
id: 0010
title: Conformance: shared vectors.json, mbl-py (PyO3) wheel, Python↔Rust oracle tests
status: draft
layer: driver
phase: 3-driver
depends_on: [0009]
---
# Plan 0010: Conformance: shared vectors.json, mbl-py (PyO3) wheel, Python↔Rust oracle tests

> **Draft.** Goal and scope only. Tasks with checks are written when the human promotes this plan to `ready`.

## Goal
The Python reference and the Rust core produce identical frames and events for the same inputs. The same tests run against both.

## Scope
- In:
  - extract §11 vectors to `spec/vectors.json` per device
  - `bindings/mbl-py` (PyO3/maturin)
  - property tests: random valid presets → identical frames; captured replies → identical events
- Out:
  - the mobile and WASM bindings

## Tasks
_To be written on promotion (use `docs/templates/plan.md`)._

## Log
- 2026-11-28: draft created.
