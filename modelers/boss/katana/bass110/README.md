# katana: Boss Katana-Bass 110 protocol toolkit

- **`KatanaBass110ProtocolDefinition.md`**: the protocol spec (source of truth). Load it into a coding context to build a new target.
  - §1–§9: layers L0–L5
  - §10: language-neutral interfaces and target table
  - §11: test vectors
  - §12: open questions
  - Appendix A: the full address catalog
- **`katana.py`**: Python reference implementation (codec, catalog, decoder, rtmidi client). CPython 3.9+, Pi Zero 2W friendly.
  - `python3 katana.py decode file.mmon|file.midi|file.syx`: readable transcript; `.midi` comment labels are kept
  - `python3 katana.py raw file...`: hex per frame, with direction
  - `python3 katana.py selftest`: codec and catalog tests against capture vectors
  - `python3 katana.py demo`: live. Handshake, read name and gain, nudge gain, restore. Needs `pip install python-rtmidi`, with BTS closed.
  - `python3 katana.py dump`: live. Prints the whole temp patch with names.
- **`addresses.json`**: 615 entries. Wire address → param name, size, ofs, min/max/init, and enum labels. Covers System, the Temporary patch layout (the same offsets apply to UserPatch 1–7), and the command space (`PanelKnob.*`, `Command.*`).
- **`decoded_*.txt`**: transcripts of the 12 captures in `messages/katana/bass110/`.

Quick use:
```python
import katana as k
k.set_param("Drive(1).drive-type", "BASS DI")   # -> bytes, F0 41 00 00 00 00 00 13 12 60 00 01 00 0C 13 F7
k.set_param("LowMid(1).eq-lowmidfreq", "250Hz")
amp = k.Katana(); amp.connect(); amp.set("CompLimiter(1).comp-sustain", 70); amp.close()
```
