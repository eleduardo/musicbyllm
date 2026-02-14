# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**musicbyllm** — LLM-based utilities to configure amp modelers via MIDI. The first target device is the Boss Katana Bass 110.

The system takes a natural language prompt describing a desired signal chain, generates the configuration, and sends MIDI SysEx messages over USB to program the amplifier. Designed to run on both desktop and Raspberry Pi.

## Repository Structure

- `messages/katana/bass110/` — Reverse-engineered MIDI SysEx message definitions for the Katana Bass 110. These `.midi` and `.mmon` files document the protocol including parameter ranges, amp types, EQ, drive, compressor, and FX settings.

## Katana Bass 110 MIDI Protocol

All messages use Roland SysEx format:
- Header: `F0 41 00 00 00 00 00 13 12`
- Followed by address bytes, parameter data, checksum, and `F7` (end)
- Checksum is XOR-based over the data section

Documented control categories: amp type/gain/volume, EQ (5-band with frequency selection), drive (13 types across 3 banks), compressor (7 types across 3 banks), FX1 chain, padding, amp shape.
