# Driver layer

> **Summary:** One sans-IO driver per device. It converts a preset into a sequence of frames, consumes incoming frames, and emits events and state. It never opens ports, sleeps or spawns threads; the host does that. Python reference implementations live in `modelers/`, and the production implementation in `core/drivers` (Rust).
> **Status:** proposed (ADR-0003). Python reference: plan 0003. Simulator: plan 0004. Rust: plans 0009–0011.

## Interface (language-neutral)

```
capabilities() -> { device_id, schema_id, slots, can_write_slot, apply_cost_ms, pacing }
apply(preset)  -> [Frame]                 # full state, in safe order
select(slot)   -> [Frame]
write_slot(slot, preset) -> [Frame]       # if can_write_slot
read_request(scope) -> [Frame]            # e.g. full temp patch
feed(frame)    -> [Event]                 # Reply, ParamChanged, PatchChanged, Identity …
state()        -> partial preset as known from replies
```

Requests and responses are correlated inside the driver, using address for the Katana and channel order for the POD. Timeouts are the host's job: it calls `timeout(request_id)`.

## Conformance

- Every implementation must pass the device spec's §11 vectors, shared as `modelers/<…>/spec/vectors.json` (extracted in plan 0010).
- The Python reference is the oracle: for random valid presets, `rust.apply(p) == python.apply(p)`.

## Simulators

Every device gets a simulator (`reference/sim_<device>.py`) that models the spec's [C] and [S] behaviour. It is the device fake for the AI layer, the drivers, the glue and CI. A virtual MIDI port lets unmodified clients use it. See plan 0004.

## Adding a device

1. Capture traffic from the vendor editor, and extract tables from the editor app.
2. Copy `docs/templates/modeler-spec.md` and write the spec, then the catalog and the reference driver with `selftest`.
3. Generate the schema and the skill reference (`tools/`), and write the simulator.
4. Port the driver to `core/drivers/<device>` and pass the vectors.
