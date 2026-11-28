# ADR-0004: App first, no custom hardware
- **Status:** accepted · 2026-11-28
## Context
The Raspberry Pi pedalboard (OLED, GPIO switches, backend poller) added cost and complexity. iPad and Android can drive USB-MIDI class devices directly.
## Decision
The primary host is a tablet app over USB-C. Hands-free control uses an off-the-shelf Bluetooth MIDI footswitch. A headless appliance may come later, reusing the same core.
## Consequences
- The Pi code is retired (still in git history).
- Charging plus USB on one port needs a hub with charging pass-through.
