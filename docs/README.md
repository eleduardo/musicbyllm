# Doc map

Open only what the task needs. Every doc starts with a 3-line summary, so a skim is enough to know whether you need the rest.

| If you need to… | Read |
|---|---|
| understand the system in 5 minutes | `architecture/overview.md` |
| change what the AI produces | `architecture/layer-ai.md`, then `architecture/preset-schema.md` |
| change storage, set lists or apply logic | `architecture/layer-glue.md` |
| write or port a driver | `architecture/layer-driver.md`, then the device spec in `modelers/` |
| work on the Rust core, bindings or WASM | `architecture/core.md` |
| add a new modeler | `architecture/layer-driver.md` § "Adding a device", `templates/modeler-spec.md` |
| know why a rule exists | `decisions/` (one ADR per decision) |
| find work | `plans/roadmap.md` |

## Doc types

- **architecture/**: how the system works *now*. Kept true; update it in the same change that alters behavior.
- **decisions/**: ADRs. Append-only. To change a decision, supersede it with a new ADR.
- **plans/**: units of agent work. Lifecycle: `draft → ready → in-progress → done` (or `dropped`). The human promotes a plan from `draft` to `ready`.
- **templates/**: copy these to start a new ADR, plan or modeler spec.
