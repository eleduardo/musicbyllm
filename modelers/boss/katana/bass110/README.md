# katana: Boss Katana-Bass 110 protocol toolkit

- **`device.json`**: manifest (device id `boss.katana.bass110`, spec version, capabilities, paths).
- **`spec/KatanaBass110ProtocolDefinition.md`**: the protocol spec (source of truth). Load it into a coding context to build a new target.
  - §1–§9: layers L0–L5
  - §10: language-neutral interfaces and target table
  - §11: test vectors
  - §12: open questions
  - Appendix A: the full address catalog
- **`reference/katana.py`**: Python reference implementation (codec, catalog, decoder, rtmidi client). CPython 3.9+, Pi Zero 2W friendly. Run it from anywhere; it finds its catalog at `../catalog/`.
  - `python3 reference/katana.py decode file.mmon|file.midi|file.syx`: readable transcript; `.midi` comment labels are kept
  - `python3 reference/katana.py raw file...`: hex per frame, with direction
  - `python3 reference/katana.py selftest`: codec and catalog tests against capture vectors
  - `python3 reference/katana.py demo`: live. Handshake, read name and gain, nudge gain, restore. Needs `pip install python-rtmidi`, with BTS closed.
  - `python3 reference/katana.py dump`: live. Prints the whole temp patch with names.
- **`catalog/addresses.json`**: 615 entries. Wire address → param name, size, ofs, min/max/init, and enum labels. Covers System, the Temporary patch layout (the same offsets apply to UserPatch 1–7), and the command space (`PanelKnob.*`, `Command.*`).
- **`captures/`**: the 12 raw captures (`.mmon`, annotated `.midi`). Evidence; never edited.
- **`decoded/decoded_*.txt`**: transcripts of the 12 captures in `captures/`. Regenerate with `python3 reference/katana.py decode captures/<name> > decoded/decoded_<stem>.txt`.

Quick use (from `reference/`, or with it on `sys.path`):
```python
import katana as k
k.set_param("Drive(1).drive-type", "BASS DI")   # -> bytes, F0 41 00 00 00 00 00 13 12 60 00 01 00 0C 13 F7
k.set_param("LowMid(1).eq-lowmidfreq", "250Hz")
amp = k.Katana(); amp.connect(); amp.set("CompLimiter(1).comp-sustain", 70); amp.close()
```
