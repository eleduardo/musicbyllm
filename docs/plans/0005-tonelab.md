---
id: 0005
title: tonelab dev harness
status: ready
layer: tooling
phase: 1-tooling
depends_on: [0003a, 0003b, 0004a, 0004b]
---
# Plan 0005: tonelab

## Goal
A command-line harness for iterating on tones and, later, on the AI layer:

```
prompt/preset → validate → apply (sim | amp) → read back → listen → feedback → refine
```

It is explicitly a **dev tool** (one song, one device, local files). It is **not** the glue layer: no set lists, no library and no session logic beyond "connect to one device".

## Read first
- `docs/architecture/overview.md`
- `docs/architecture/layer-ai.md`
- plans 0003a/0003b and 0004a/0004b (their public functions)

## Scope
- In: `tools/tonelab/` (Python 3.9+, stdlib + `python-rtmidi`; `jsonschema` optional); device plugins discovered via `modelers/*/device.json`.
- Out: calling an LLM API directly. The AI step is pluggable. In v0, the "generator" is a file path, or a command that prints a preset on stdout, so the skill can be driven by Claude Code, the Claude API or a human.

## Commands
| Command | Does |
|---|---|
| `tonelab devices` | list device manifests and connected ports (sim and real) |
| `tonelab validate preset.json` | schema validation with field-level errors |
| `tonelab show preset.json` | readable dump, plus a diff against defaults |
| `tonelab apply preset.json [--sim\|--port NAME] [--diff]` | apply and read back; fail if the read-back differs from the preset |
| `tonelab read [--sim\|--port NAME] -o out.json` | capture the amp's current state as a preset (e.g. after manual tweaks on the amp) |
| `tonelab gen --cmd "<generator>" --intent "..." -o p.json` | run a generator, validate, retry once with the errors appended |
| `tonelab note p.json "too boomy, love the drive"` | append to the listening log |

## Session files
- `tonelab/sessions/<date>-<slug>/`: `intent.txt`, `preset.vN.json` (every iteration), `notes.md` (listening log), `frames.vN.txt` (decoded frames applied).
- The listening log format: `- <timestamp> v<N> [amp|sim] <free text>` with optional tags `#boomy #thin #fizzy #good`. Plan 0007 builds evals from these.
- `sessions/` is git-ignored except for sessions you choose to keep as eval fixtures.

## Tasks
1. Scaffold the CLI and device discovery. **Check:** `tonelab devices` lists both the POD Express and the Katana, from their `device.json` files.
2. Implement `validate`, `show`, `apply --sim` and `read --sim`. **Check:** for each device, `apply --sim` with an example from its `schema/examples/`, then `read --sim`, gives an identical preset.
3. Implement `gen` with a stub generator (`--cmd "cat schema/examples/default.json"`), plus the retry-on-invalid loop. **Check:** a generator that emits an invalid preset gets exactly one retry, with the errors on stdin.
4. Implement session files and `note`. **Check:** a full create → apply → note → refine cycle leaves v1/v2 presets and notes on disk.
5. Real hardware, POD first (it is on the desk): `apply --port POD` with every POD example, then `read`. **Check:** run by the human. Record the result in the Log, including the apply time (it feeds `device.json` `apply_cost_ms`) and the int-param wire type finding from 0003b.
6. Real Katana, when it is available: the same check with `--port KATANA`. This may be confirmed later without blocking `done`; note it in the Log.

## Done when
- [ ] all checks pass (task 5 is confirmed by the human)
- [ ] `AGENTS.md` Commands section lists the main tonelab commands
- [ ] roadmap updated

## Log
- 2026-11-28: plan written.
