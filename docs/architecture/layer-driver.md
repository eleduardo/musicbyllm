# Driver layer

> **Summary:** One sans-IO driver per device. It converts a preset into a sequence of frames, consumes incoming frames, and emits events and state. It never opens ports, sleeps or spawns threads; the host does that. Python reference implementations live in `modelers/`, and the production implementation in `core/` (Rust, see `core.md`). The interface is a typed envelope carrying an opaque JSON preset (ADR-0007).
> **Status:** proposed (ADR-0003). Python reference: plans 0003b (POD, first) and 0003a (Katana). Simulators: plans 0004b and 0004a. Rust: plans 0009–0011.

## Interface: a typed envelope carrying an opaque JSON preset (ADR-0007)

Every driver exposes the **same small, typed command and event set**. The only device-specific thing that crosses the boundary is the **preset**: a JSON document valid against the device's schema. Frames are raw bytes.

```
Glue → Driver (commands)
  capabilities()                       -> Capabilities
  apply(preset_json, mode: Full|Diff)  -> Result<[Frame], ValidationErrors>
  set(path, value_json)                -> Result<[Frame], ValidationErrors>   // one field, e.g. "Drive(2).drive-drive" = 40
  select(slot)                         -> [Frame]
  write_slot(slot, preset_json)        -> Result<[Frame], ValidationErrors>   // only if capabilities.can_write_slot
  read_state()                         -> [Frame]                              // requests to send; results arrive as StateRead
  feed(frame_bytes)                    -> [Event]
  tick(now_ms)                         -> [Event]                              // host supplies time; the driver raises Timeout

Driver → Glue (events, a closed set)
  Identity { device_id, firmware? }
  StateRead { preset_json }            // what the device actually holds (full or partial)
  SlotChanged { slot }                 // the user changed the patch on the device
  Done { op_id } | Timeout { op_id } | ProtocolError { detail }

Capabilities { device_id, schema_ids[], slots, can_write_slot, apply_cost_ms, pacing_ms }
Frame        { bytes, not_before_ms? }      // pacing hint for the host
```

### Rules

- **The preset is opaque to the glue.** The glue reads only `meta.schema`, to route the preset to the driver whose `capabilities.schema_ids` contains it. It never reads device parameters (this enforces ADR-0002).
- **The driver validates at its entry point.** It parses the JSON into typed structures (generated from the catalog) and returns field-level `ValidationErrors`. Prior validation by the glue or the AI harness is not trusted.
- **Versioning:** a driver lists the schema versions it accepts and may migrate older ones (for example `@1.0 → @1.1`) inside `apply`. `StateRead` always emits the driver's current version.
- **`Full` vs `Diff` vs `set`:**
  - `Full` (clear, then write everything) is for switching songs.
  - `Diff` and `set` are for live tweaks: refine sliders, or AI "less boomy" edits. A full apply per tweak causes dropouts and takes about 1 s on the Katana.
- **Frames are bytes.** The glue passes them to the host's transport without looking inside them.
- **No I/O and no clock in the driver** (ADR-0003). Time enters only through `tick`, and bytes only through `feed`.
- **Bindings carry strings, bytes and a few small records:** the preset as a JSON `String`, frames as `Vec<u8>`, events and capabilities as records. The FFI surface stays tiny and stable across UniFFI, wasm-bindgen and PyO3.

The Python reference (`modelers/*/reference/`) implements the same shape: `apply` / `set` / `feed` / `capabilities`, with `ValidationError`s naming the field. Implementations in both languages must agree byte for byte (plan 0010).

## Conformance

- Every implementation must pass the device spec's §11 vectors, shared as `modelers/<…>/spec/vectors.json` (extracted in plan 0010).
- The Python reference is the oracle: for random valid presets, `rust.apply(p) == python.apply(p)`.

## Simulators

Every device gets a simulator (`reference/sim_<device>.py`) that models the spec's [C] and [S] behaviour. It is the device fake for the AI layer, the drivers, the glue and CI. A virtual MIDI port lets unmodified clients use it. Shared scaffolding lives in `tools/simkit/` (plan 0004b).

## Adding a device

1. Capture traffic from the vendor editor, and extract tables from the editor app.
2. Copy `docs/templates/modeler-spec.md` and write the spec, then the catalog and the reference driver with `selftest`.
3. Generate the schema and the skill reference (`tools/`), and write the simulator.
4. Port the driver to `core/drivers/<device>` and pass the vectors.
