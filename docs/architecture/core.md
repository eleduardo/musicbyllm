# Rust core and execution environments

> **Summary:** One sans-IO Rust core (drivers + glue logic) compiled natively for iOS, macOS, Android, desktop and Pi, to WASM for the browser and for server-side validation, and to a Python wheel for tooling. Each platform supplies only a thin host: MIDI transport, timer and UI.
> **Status:** proposed (ADR-0005). Built from plan 0009 onward.

## Why one core
The shared logic is the same everywhere:
- preset → frames, and decoding replies
- matching requests to responses
- validation against the catalog
- set list and slot strategy

Platforms differ only in transport and UI. Writing that logic once avoids fixing every spec change in Swift, Kotlin and TypeScript for every device.

Rust fits because:
- it compiles natively for every target, including WASM, with no runtime or garbage collector
- binding tools are mature: UniFFI, wasm-bindgen, PyO3
- exhaustive enums and state machines make "every message handled" a compile-time property

Speed is not the reason.

## Why sans-IO makes this portable
Drivers and the glue state machine never touch ports, threads, sleeps or the clock (ADR-0003). `wasm32-unknown-unknown` has none of those, so the core compiles there unchanged. The glue follows "functional core, imperative shell": `session.on_control(Next)` returns **actions** (`Send(device, frames)`, `Ui(now_playing)`), and the host performs them.

## Crate layout
```
core/crates/
  mbl-proto/            Driver trait, Frame, Event, Capabilities, ValidationErrors; preset = JSON string
  drv-katana-bass110/   sans-IO driver; build.rs generates tables from modelers/…/catalog/addresses.json
  drv-podexpress-bass/  sans-IO driver (pack7, record stream, symbols.json)
  mbl-glue/             library, set lists, session state machine (sans-IO, emits actions)
  bindings/mbl-ffi/     UniFFI → Swift (iOS/macOS) + Kotlin (Android)
  bindings/mbl-wasm/    wasm-bindgen → npm package (web)
  bindings/mbl-py/      PyO3/maturin → Python wheel (tonelab, oracle tests)
  mbl-cli/              native host for desktop/Pi using midir
```
The catalog JSON in `modelers/` is the single source. The Rust tables, the JSON Schema and the skill reference are all generated from it.

## Execution environments
| Environment | Build | Host responsibilities |
|---|---|---|
| iPad / iOS, macOS | static lib → XCFramework + Swift package (UniFFI) | CoreMIDI adapter, `tick` timer, UI |
| Android | `.so` per ABI (`cargo-ndk`) + Kotlin (UniFFI) | `android.media.midi` adapter, timer, UI |
| Desktop / Pi | native `mbl-cli` (midir: ALSA/CoreMIDI/WinMM) | built in |
| Python tooling | wheel (PyO3) | `python-rtmidi` or the simulator |
| Web browser | `wasm32-unknown-unknown` + wasm-bindgen | JS WebMIDI adapter (`requestMIDIAccess({sysex:true})`); Chrome, Edge and Firefox only, since Safari has no WebMIDI |
| Server / AI proxy | native, or `.wasm` under WASI (wasmtime) | no MIDI; validates AI-generated presets before they are stored |

### Example: a footswitch press on the iPad
```
BT footswitch ─MIDI─► Swift ─► core.session.on_control(Next)
                                 └─ [Send(dev, frames…), Ui(now_playing: 4)]
Swift CoreMIDI ─frames─► amp ─replies─► Swift ─► core.feed(bytes) ─► [SlotChanged, StateRead…] ─► UI
```

## WASM, specifically
1. **Web app (primary use):** a browser editor or set list manager that drives the amp directly over WebMIDI.
2. **A portable validator:** any backend language can load the `.wasm` to validate presets.
3. **Driver plugins (later, optional):** WASM components loaded at runtime add a device without an app release. Desktop, Pi, web and servers only. **Not on iOS:** App Store rules restrict downloaded code and iOS forbids JIT, so iOS drivers are compiled in.

## Boundary rules for bindings
- Only bytes, JSON strings and small records cross the FFI (ADR-0007).
- There is one binding crate per target; the core crates know nothing about bindings.
- Conformance: the Python wheel lets the same tests run the Python reference and the Rust core side by side (plan 0010).
