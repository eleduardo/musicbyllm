# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**musicbyllm** — LLM-based utilities to configure amp modelers via MIDI. The first target device is the Boss Katana Bass 110.

The system takes a natural language prompt describing a desired signal chain, generates 
the configuration, and sends MIDI SysEx messages over USB to program the amplifier. Designed to run
on both desktop and Raspberry Pi.

When running in a Raspberry Pi the idea is to create an agentic AI driven pedalboard that can automatically communicate
with a backend server to pull the latest user created preset. The backend is outside of the scope of this repository at
this time.

## Target Hardware

The embedded deployment target is the **Raspberry Pi Zero 2W**. All embedded code, dependency choices, and resource
constraints should be evaluated against this platform:

- Full Linux (Raspberry Pi OS Lite), so the existing CPython codebase runs unmodified
- Native USB host — the Katana Bass 110 connects as a USB MIDI device and is driven directly
- 802.11n Wi-Fi + Bluetooth 5.0 for backend communication
- 512 MB RAM, quad-core Cortex-A53 @ 1 GHz
- Do not target the Raspberry Pi Pico or any MicroPython-based microcontroller


## Repository Structure

- `pedal/` — Python package for the Katana Bass 110 CLI and Raspberry Pi pedalboard daemon.
  - `pedal/src/katana_bass/` — core Python package (MIDI, SysEx builder, presets, pedalboard daemon)
  - `pedal/tests/` — unit tests (run with `pytest` from `pedal/`)
  - `pedal/features/` — feature documentation for the Katana Bass 110
- `backend/` — Go HTTP API. Accepts preset generation requests from the SPA, calls an LLM, stores the result, and serves it to the pedal via `GET /current-song`.
- `spa/` — Svelte SPA. Single-page form that submits song/artist/bass type to the backend to generate a preset.
- `messages/katana/bass110/` — Reverse-engineered MIDI SysEx message definitions for the Katana Bass 110.
- `docs/plans/` — design documents and implementation plans.
