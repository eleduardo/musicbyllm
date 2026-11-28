# AGENTS.md

Entry point for any coding agent (Claude Code, Codex, Cursor …). Keep this file short. Read deeper docs only when the task needs them.

## What this is

**musicbyllm** turns a song request ("Don't Stop Believin'") into device-native presets for bass amp modelers, stores them in a library and set lists, and sends them to the connected device over USB-MIDI.

## The three layers (read `docs/architecture/overview.md` before changing any boundary)

| Layer | Job | Lives in | Side effects |
|---|---|---|---|
| **AI** | intent (or preset + feedback) → device preset | `skills/` | none, ever |
| **Glue** | library, set lists, session, apply to the active device | `core/glue` *(planned)* | stores data, calls drivers |
| **Driver** | preset ⇄ MIDI frames for one device, with no I/O ("sans-IO") | `core/drivers` *(planned)*, reference in `modelers/*/reference` | none; the host moves the bytes |

The layers talk through one contract: the **per-device preset schema** (`docs/architecture/preset-schema.md`).

## Where to look

- **Doc map:** `docs/README.md`. Start here for anything non-trivial.
- **A device's protocol:** `modelers/<vendor>/<family>/<model>/` (`spec/*ProtocolDefinition.md` is the source of truth; `device.json` lists the paths and capabilities).
- **Why something is the way it is:** `docs/decisions/` (ADRs). Build order and fakes: ADR-0006.
- **What to work on:** `docs/plans/roadmap.md`, then the plan file.

## How to work (agentic workflow)

1. Pick the next `ready` plan from the **Execution order** in `docs/plans/roadmap.md`, once its dependencies are `done`. Don't start `draft` plans; ask instead. Plan ids may carry a device suffix: `a` = Katana, `b` = POD Express.
2. Set it to `in-progress` and add a dated entry to its **Log**.
3. Do the tasks in order. Each has acceptance checks; run them.
4. If you discover something that changes a decision, write a new ADR (`docs/templates/adr.md`). Don't silently edit an accepted one.
5. When every check passes, set the plan to `done`, update the roadmap, and summarize in the Log what changed and what was learned.
6. Keep changes inside the plan's stated scope. Put new ideas in `docs/plans/roadmap.md` under *Inbox*.

## Hard rules

- **No common parameter model across devices** (ADR-0002). Devices share the driver interface and the song *intent*, never a parameter vocabulary.
- **The AI layer never acts** (ADR-0001). Its output is untrusted until it has been validated against the device schema. Live and set list paths never call a model.
- **Drivers are sans-IO** (ADR-0003). They take a preset and frames in, and give frames and events out. Transport belongs to the host.
- **Driver interface = typed envelope + opaque JSON preset** (ADR-0007). The glue reads only `meta.schema`, and drivers validate at entry.
- **The spec wins.** Code and spec must agree. When they don't, fix one and record the change in the spec's change log. Use the confidence tags `[C]` / `[S]` / `[I]` / `[?]`.
- **Test vectors are verbatim captured frames** (spec §11). Every implementation must pass them.
- **Raw captures (`captures/`) are evidence.** Never edit them.
- **Katana checksum is additive**, `(128 - sum % 128) % 128`, not XOR.
- **Python runs through `uv`.** Execute with `uv run`, and manage dependencies with `uv add` (`uv add --script <file>` for standalone scripts, which records them as PEP 723 inline metadata). Never use `pip install` or a bare `python3`.

## Dev loop

No hardware needed: the simulators `sim_podx.py` and `sim_katana.py` (plans 0004b, 0004a) are the device fakes, and `tools/tonelab` (plan 0005) runs prompt → preset → validate → apply → read back. Use the real amp only for listening.

## Commands

```bash
uv run modelers/boss/katana/bass110/reference/katana.py selftest
uv run modelers/line6/podexpress/bass/reference/podx.py selftest
```
