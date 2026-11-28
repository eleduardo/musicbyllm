---
id: 0009
title: core/ Rust workspace: mbl-proto (driver interface) + drv-katana-bass110 (build.rs tables from the catalog), passing the §11 vectors
status: draft
layer: driver
phase: 3-driver
depends_on: [0003a, 0003b]
---
# Plan 0009: core/ Rust workspace: mbl-proto (driver interface) + drv-katana-bass110 (build.rs tables from the catalog), passing the §11 vectors

> **Draft.** Goal and scope only. Tasks with checks are written when the human promotes this plan to `ready`.

## Goal
The production sans-IO core begins: the shared interface crate and the Katana driver, generated from the catalog and proven against captured vectors.

## Scope
- In:
  - `core/` workspace, `mbl-proto`, `drv-katana-bass110`
  - the interface exactly as specified after 0003b (ADR-0007 or its successor)
  - §11 vectors as Rust tests
- Out:
  - bindings
  - glue
  - the POD (0011)

## Tasks
_To be written on promotion (use `docs/templates/plan.md`)._

## Log
- 2026-11-28: draft created.
