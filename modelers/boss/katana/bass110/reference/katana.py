#!/usr/bin/env python3
"""katana.py: Boss Katana Bass 110 USB-MIDI protocol toolkit (reference implementation).

Source of truth is KatanaBass110ProtocolDefinition.md (same directory). This module
implements layers L0..L5 of that spec:

  L0 transport   USB-MIDI class device, SysEx only (python-rtmidi in the client)
  L1 framing     Roland SysEx: F0 41 dev 00 00 00 00 13 cmd ... F7
  L2 codec       DT1 (0x12) / RQ1 (0x11), 4-byte 7-bit addresses, additive checksum
  L3 addressing  7-bit address arithmetic, block map (addresses.json)
  L4 semantics   named parameters, value offsets, enum labels
  L5 session     handshake, pacing, RQ1 chunking, patch select/write/clear

CLI:
  python3 katana.py decode FILE...   readable transcript (.mmon, .syx, or hex text/.midi)
  python3 katana.py raw FILE...      one line per frame, hex + direction
  python3 katana.py selftest         codec tests against capture vectors
  python3 katana.py demo             live: handshake, read temp patch, nudge gain, restore
  python3 katana.py dump             live: read and print the whole temp patch

Targets CPython 3.9+ (Raspberry Pi Zero 2W / desktop). Only the live client needs
`pip install python-rtmidi`.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time

# ----------------------------------------------------------------------------
# L1 framing constants
# ----------------------------------------------------------------------------
ROLAND = 0x41
MODEL_ID = bytes([0x00, 0x00, 0x00, 0x00, 0x13])   # 5 bytes (BTS modelId "0000000013")
DEV_DEFAULT = 0x00                            # BTS default; read back from identity reply
RQ1, DT1 = 0x11, 0x12
IDENTITY_REQUEST = bytes([0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7])

INTERVAL_S = 0.020          # BTS ProductSetting.interval
RQ1_TIMEOUT_S = 15.0        # BTS ProductSetting.rq1Timeout (generous; replies arrive in ms)
MAX_FRAME = 128             # BTS SYSEX_MAXLEN; a DT1 reply is split at block boundaries


# ----------------------------------------------------------------------------
# L2 codec
# ----------------------------------------------------------------------------
def checksum(body: bytes) -> int:
    """Roland checksum over address+data (DT1) or address+size (RQ1). Additive, NOT XOR."""
    return (128 - (sum(body) % 128)) & 0x7F


def addr_bytes(addr: int) -> bytes:
    """Wire address int (e.g. 0x60000100) -> 4 bytes. Each byte must be <= 0x7F."""
    b = addr.to_bytes(4, "big")
    if any(x & 0x80 for x in b):
        raise ValueError(f"address {addr:08X} is not 7-bit clean")
    return b


def dt1(addr: int, data: bytes | list[int], dev: int = DEV_DEFAULT) -> bytes:
    data = bytes(data)
    if any(x & 0x80 for x in data):
        raise ValueError("DT1 data bytes must be 0..0x7F")
    body = addr_bytes(addr) + data
    return bytes([0xF0, ROLAND, dev]) + MODEL_ID + bytes([DT1]) + body + bytes([checksum(body), 0xF7])


def rq1(addr: int, size: int, dev: int = DEV_DEFAULT) -> bytes:
    body = addr_bytes(addr) + addr_bytes(to_wire(size))
    return bytes([0xF0, ROLAND, dev]) + MODEL_ID + bytes([RQ1]) + body + bytes([checksum(body), 0xF7])


def parse(frame: bytes) -> dict:
    """Frame -> {kind: dt1|rq1|identity_req|identity_rep|other, addr, data|size, ok}."""
    f = bytes(frame)
    if f[:2] == b"\xF0\x7E":
        if f[3:5] == b"\x06\x01":
            return {"kind": "identity_req", "raw": f}
        if f[3:5] == b"\x06\x02":
            return {"kind": "identity_rep", "dev": f[2], "raw": f,
                    "family": f[6:8].hex(" "), "model_code": f[10] if len(f) > 10 else None}
        return {"kind": "other", "raw": f}
    if len(f) < 15 or f[0] != 0xF0 or f[1] != ROLAND or f[3:8] != MODEL_ID or f[-1] != 0xF7:
        return {"kind": "other", "raw": f}
    cmd, body, cs = f[8], f[9:-2], f[-2]
    out = {"dev": f[2], "addr": int.from_bytes(body[:4], "big"), "ok": checksum(body) == cs, "raw": f}
    if cmd == DT1:
        out.update(kind="dt1", data=body[4:])
    elif cmd == RQ1:
        out.update(kind="rq1", size=from_wire(int.from_bytes(body[4:8], "big")))
    else:
        out.update(kind="other")
    return out


# ----------------------------------------------------------------------------
# L3 addressing: wire addresses are four 7-bit digits
# ----------------------------------------------------------------------------
def from_wire(a: int) -> int:
    """0x60000100 (wire) -> linear integer (BTS nibble())."""
    return ((a >> 24) & 0x7F) << 21 | ((a >> 16) & 0x7F) << 14 | ((a >> 8) & 0x7F) << 7 | (a & 0x7F)


def to_wire(x: int) -> int:
    """linear integer -> wire address (BTS _7bitize())."""
    return ((x >> 21) & 0x7F) << 24 | ((x >> 14) & 0x7F) << 16 | ((x >> 7) & 0x7F) << 8 | (x & 0x7F)


def add(a: int, n: int) -> int:
    """Wire address + n bytes, carrying in base 128 (0x6000007F + 1 == 0x60000100)."""
    return to_wire(from_wire(a) + n)


TEMP = 0x60000000                     # temporary (edit buffer) patch
USER = [0x10000000 + i * 0x10000 for i in range(7)]   # UserPatch(1..7), stored patches
SYSTEM = 0x00000000
PATCH_SIZE = 834                      # linear bytes in one patch (offsets 00 00 .. 06 41)

_HERE = os.path.dirname(os.path.abspath(__file__))
_CAT = None


def catalog() -> list[dict]:
    global _CAT
    if _CAT is None:
        with open(os.path.join(_HERE, "..", "catalog", "addresses.json")) as fh:
            _CAT = json.load(fh)
        for e in _CAT:
            e["_a"] = int(e["addr"], 16)
    return _CAT


def lookup(addr: int, base: int | None = None) -> dict | None:
    """Catalog entry at a wire address. User patches are mapped onto the Temporary layout."""
    a = addr
    if 0x10000000 <= addr < 0x10070000:            # UserPatch(n) -> same offsets as Temporary
        a = TEMP | (addr & 0xFFFF)
    for e in catalog():
        if e["_a"] == a:
            return e
    return None


def param(name: str) -> dict:
    """Catalog entry by param name, e.g. 'Drive(1).drive-drive' or 'PanelKnob.GAIN'.
    Case-insensitive; also accepts a unique suffix match ('drive-drive')."""
    n = name.lower()
    hits = [e for e in catalog() if e["param"].lower() == n]
    if not hits:
        hits = [e for e in catalog() if e["param"].lower().endswith(n)]
    if len(hits) != 1:
        raise KeyError(f"{name!r}: {len(hits)} matches")
    return hits[0]


# ----------------------------------------------------------------------------
# L4 semantics: raw byte(s) <-> user value
# ----------------------------------------------------------------------------
def encode_value(e: dict, value) -> bytes:
    """User value (int, or enum label) -> wire bytes for catalog entry e."""
    if isinstance(value, str) and e.get("values"):
        value = [v.upper() for v in e["values"]].index(value.upper())
    v = int(value)
    if "min" in e and not (e["min"] <= v <= e["max"]):
        raise ValueError(f"{e['param']}: {v} outside {e['min']}..{e['max']}")
    raw = v + e.get("ofs", 0)
    if e.get("size", 1) == 2:
        return bytes([(raw >> 7) & 0x7F, raw & 0x7F])
    return bytes([raw & 0x7F])


def decode_value(e: dict, data: bytes):
    if e.get("size", 1) == 2:
        raw = (data[0] << 7) | data[1]
    else:
        raw = data[0]
    v = raw - e.get("ofs", 0)
    vals = e.get("values")
    if vals and 0 <= v < len(vals):
        return f"{v} ({vals[v]})"
    return v


def patch_blocks():
    """[(block_name, linear_offset, size)] for one patch, from the catalog (spec §6)."""
    spans = {}
    for e in catalog():
        if TEMP <= e["_a"] < 0x61000000:
            lo = from_wire(e["_a"]) - from_wire(TEMP)
            hi = lo + e.get("size", 1)
            s = spans.setdefault(e["block"], [lo, hi])
            s[0], s[1] = min(s[0], lo), max(s[1], hi)
    spans.setdefault("PatchName", [0, 16])
    return sorted(((b, lo, hi - lo) for b, (lo, hi) in spans.items()), key=lambda x: x[1])


def set_param(name: str, value, dev: int = DEV_DEFAULT) -> bytes:
    e = param(name)
    return dt1(e["_a"], encode_value(e, value), dev)


def get_param(name: str, dev: int = DEV_DEFAULT) -> bytes:
    e = param(name)
    return rq1(e["_a"], e.get("size", 1), dev)


def set_patch_name(name: str, dev: int = DEV_DEFAULT) -> bytes:
    s = re.sub(r"[^\x20-\x7E]", " ", name)[:16].ljust(16)
    return dt1(TEMP, s.encode("ascii"), dev)


def select_patch(n: int, dev: int = DEV_DEFAULT) -> bytes:
    """n: 0 = PANEL, 1..3 = CH A1..A3, 4..6 = CH B1..B3 (BTS model_info, spec §8.3)."""
    return dt1(0x7F000100, [0x00, n], dev)


def write_patch(n: int, dev: int = DEV_DEFAULT) -> bytes:
    return dt1(0x7F000104, [0x00, n], dev)


def clear_temp(dev: int = DEV_DEFAULT) -> bytes:
    return dt1(0x7F010003, [0x00], dev)


def editor_mode(on: bool, dev: int = DEV_DEFAULT) -> bytes:
    return dt1(0x7F000001, [1 if on else 0], dev)


def knob(name: str, value: int, dev: int = DEV_DEFAULT) -> bytes:
    """Panel knob write (Knob.GAIN etc.): same effect as turning the physical knob."""
    return set_param("PanelKnob." + name.upper(), value, dev)


# ----------------------------------------------------------------------------
# Decoding helpers (any capture format)
# ----------------------------------------------------------------------------
def describe(m: dict) -> str:
    k = m["kind"]
    if k == "identity_req":
        return "IDENTITY REQUEST"
    if k == "identity_rep":
        return f"IDENTITY REPLY dev={m['dev']:02X} family={m['family']} model_code={m['model_code']}"
    if k == "other":
        return "OTHER " + m["raw"].hex(" ").upper()
    bad = "" if m["ok"] else "  !!BAD CHECKSUM"
    if k == "rq1":
        e = lookup(m["addr"])
        nm = f" ({e['param']})" if e else ""
        return f"RQ1 {m['addr']:08X} size={m['size']}{nm}{bad}"
    data = m["data"]
    e = lookup(m["addr"])
    if e and len(data) == e.get("size", 1):
        return f"DT1 {m['addr']:08X} {e['param']} = {decode_value(e, data)}{bad}"
    if m["addr"] in (TEMP,) and len(data) >= 16:
        head = f"DT1 {m['addr']:08X} [{len(data)} bytes] name={data[:16].decode('ascii', 'replace')!r}"
    else:
        head = f"DT1 {m['addr']:08X} [{len(data)} bytes]"
    lines = [head + bad]
    a = m["addr"]
    for i, b in enumerate(data):
        ea = lookup(add(a, i))
        if ea and ea.get("size", 1) == 1 and "values" in ea or (ea and ea.get("name")):
            if ea.get("size", 1) == 2 and i + 1 < len(data):
                lines.append(f"    +{i:02X} {add(a, i):08X} {ea['param']} = {decode_value(ea, data[i:i+2])}")
            elif ea.get("size", 1) == 1:
                lines.append(f"    +{i:02X} {add(a, i):08X} {ea['param']} = {decode_value(ea, bytes([b]))}")
    return "\n".join(lines)


def read_mmon(path):
    """MIDI Monitor document -> [(direction, frame, t)]. direction: 'out' = to amp."""
    import plistlib
    with open(path, "rb") as fh:
        doc = plistlib.load(fh)
    objs = plistlib.loads(doc["messageData"])["$objects"]
    out = []
    for o in objs:
        if isinstance(o, dict) and "data" in o and o.get("statusByte") == 0xF0:
            ep = str(objs[o["originatingEndpoint"].data])
            d = bytes(objs[o["data"].data])
            out.append(("out" if ep.startswith("To") else "in", b"\xF0" + d + b"\xF7",
                        o.get("clockTimeStamp", 0.0)))
    out.sort(key=lambda x: x[2])
    return out


def read_text(path):
    """Hex text capture (.midi/.txt). '#' lines are comments; a comment containing
    'To ' / 'From ' sets the direction of the next frame, others become labels.
    Returns [(direction, frame, label)]."""
    out, direction, label = [], "?", None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            if s.startswith("#"):
                c = s.lstrip("#").strip()
                if re.search(r"\bTo\b", c):
                    direction = "out"
                elif re.search(r"\bFrom\b", c):
                    direction = "in"
                elif c and not c.lower().startswith(("message", "extracted", "reset event")):
                    label = c
                continue
            toks = re.findall(r"\b[0-9A-Fa-f]{2}\b", s)
            buf = bytes(int(t, 16) for t in toks)
            for fr in re.findall(rb"\xF0[^\xF0\xF7]*\xF7", buf):
                out.append((direction, fr, label))
                label = None
            direction = "?" if direction == "?" else direction
    return out


def read_any(path):
    if path.endswith(".mmon"):
        return [(d, f, None) for d, f, _ in read_mmon(path)]
    with open(path, "rb") as fh:
        head = fh.read(1)
    if head == b"\xF0":
        with open(path, "rb") as fh:
            data = fh.read()
        return [("?", fr, None) for fr in re.findall(rb"\xF0[^\xF0\xF7]*\xF7", data)]
    return read_text(path)


def cmd_decode(paths, raw=False):
    for p in paths:
        print(f"=== {os.path.basename(p)}")
        for i, (d, fr, label) in enumerate(read_any(p)):
            arrow = {"out": "->", "in": "<-"}.get(d, "  ")
            if label:
                print(f"# {label}")
            if raw:
                print(f"{i:4d} {arrow} {fr.hex(' ').upper()}")
            else:
                print(f"{i:4d} {arrow} {describe(parse(fr))}")


# ----------------------------------------------------------------------------
# Self test: vectors are verbatim frames from the 2026 captures (spec §11)
# ----------------------------------------------------------------------------
VECTORS = [
    # (frame hex, builder)
    ("F0 41 00 00 00 00 00 13 12 7F 01 01 13 01 6B F7", lambda: knob("GAIN", 1)),
    ("F0 41 00 00 00 00 00 13 12 7F 01 01 13 64 08 F7", lambda: knob("GAIN", 100)),
    ("F0 41 00 00 00 00 00 13 12 7F 01 00 03 00 7D F7", lambda: clear_temp()),
    ("F0 41 00 00 00 00 00 13 11 60 00 00 00 00 00 00 10 10 F7", lambda: rq1(TEMP, 16)),
    ("F0 41 00 00 00 00 00 13 11 60 00 00 20 00 00 00 0C 74 F7", lambda: rq1(0x60000020, 12)),
    ("F0 41 00 00 00 00 00 13 12 60 00 00 00 4B 41 54 41 4E 41 20 42 41 53 53 20 20 20 20 20 07 F7",
     lambda: set_patch_name("KATANA BASS")),
    ("F0 41 00 00 00 00 00 13 12 60 00 01 00 0C 13 F7", lambda: set_param("Drive(1).drive-type", "BASS DI")),
    ("F0 41 00 00 00 00 00 13 12 60 00 01 50 1A 35 F7", lambda: set_param("LowMid(1).eq-lowmidfreq", "8kHz")),
    ("F0 41 00 00 00 00 00 13 12 60 00 01 60 01 3E F7", lambda: set_param("Chain.chain-ptn-select", 1)),
    ("F0 41 00 00 00 00 00 13 12 60 00 01 03 3C 60 F7", lambda: set_param("Drive(1).drive-tone", 10)),
    ("F0 41 00 00 00 00 00 13 11 60 00 02 00 00 00 01 00 1D F7", lambda: rq1(0x60000200, 128)),
    ("F0 41 00 00 00 00 00 13 12 7F 01 01 12 02 6B F7", lambda: knob("TYPE", "MODERN")),
]


def cmd_selftest():
    ok = True
    for hx, fn in VECTORS:
        want = bytes.fromhex(hx)
        got = fn()
        good = got == want and parse(want)["ok"]
        ok &= good
        print(("PASS " if good else "FAIL ") + hx + ("" if good else "\n     got " + got.hex(" ").upper()))
    # address arithmetic
    for a, n, want in [(0x6000007F, 1, 0x60000100), (0x60000100, 0x80, 0x60000200), (0x10000000, 0, 0x10000000)]:
        good = add(a, n) == want
        ok &= good
        print(("PASS " if good else "FAIL ") + f"add({a:08X},{n}) = {add(a, n):08X}")
    # every catalog entry round-trips its init value
    bad = [e["param"] for e in catalog() if "init" in e and
           decode_value(e, encode_value(e, e["init"])) not in (e["init"],) and
           not str(decode_value(e, encode_value(e, e["init"]))).startswith(str(e["init"]) + " ")]
    ok &= not bad
    print(("PASS " if not bad else "FAIL ") + f"catalog init round-trip ({len(catalog())} entries) {bad[:5]}")
    print("ALL PASS" if ok else "FAILURES")
    return 0 if ok else 1


# ----------------------------------------------------------------------------
# L0/L5: live client
# ----------------------------------------------------------------------------
class Katana:
    """Minimal live client.

    k = Katana(); k.connect()
    k.get("Drive(1).drive-drive"); k.set("PanelKnob.GAIN", 60); k.close()
    """

    def __init__(self, port_match="katana", timeout=2.0):
        import rtmidi  # pip install python-rtmidi
        self.mi, self.mo = rtmidi.MidiIn(), rtmidi.MidiOut()
        self.mi.ignore_types(sysex=False, timing=True, active_sense=True)
        self.dev = DEV_DEFAULT
        self.timeout = timeout
        self._buf = bytearray()
        self._waiters = []          # [(predicate, event, slot)]
        self._lock = threading.Lock()
        self._t_next = 0.0
        self.listeners = []         # callables(parsed) for unsolicited DT1 (knob turns, patch changes)
        ii = [i for i, n in enumerate(self.mi.get_ports()) if port_match.lower() in n.lower()]
        oo = [i for i, n in enumerate(self.mo.get_ports()) if port_match.lower() in n.lower()]
        if not ii or not oo:
            raise IOError(f"no MIDI port matching {port_match!r}: in={self.mi.get_ports()} out={self.mo.get_ports()}")
        self.mi.open_port(ii[0]); self.mo.open_port(oo[0])
        self.mi.set_callback(self._on_midi)

    # transport ---------------------------------------------------------------
    def _on_midi(self, ev, _=None):
        for b in ev[0]:
            if b == 0xF0:
                self._buf = bytearray([b])
            elif self._buf:
                self._buf.append(b)
                if b == 0xF7:
                    self._deliver(bytes(self._buf)); self._buf = bytearray()

    def _deliver(self, frame):
        m = parse(frame)
        with self._lock:
            for w in list(self._waiters):
                if w[0](m):
                    w[2].append(m); w[1].set(); self._waiters.remove(w)
                    return
        for cb in self.listeners:
            cb(m)

    def send(self, frame: bytes):
        # BTS pacing: wire time at 3125 bytes/s + 20 ms gap between frames
        now = time.monotonic()
        if now < self._t_next:
            time.sleep(self._t_next - now)
        self.mo.send_message(list(frame))
        self._t_next = time.monotonic() + len(frame) / 3125 + INTERVAL_S

    def _expect(self, pred, frame, timeout=None):
        ev, slot = threading.Event(), []
        with self._lock:
            self._waiters.append((pred, ev, slot))
        self.send(frame)
        if not ev.wait(timeout or self.timeout):
            with self._lock:
                if (pred, ev, slot) in self._waiters:
                    self._waiters.remove((pred, ev, slot))
            raise TimeoutError(frame.hex(" "))
        return slot[0]

    # session -----------------------------------------------------------------
    def identify(self):
        m = self._expect(lambda m: m["kind"] == "identity_rep", IDENTITY_REQUEST)
        self.dev = m["dev"]
        return m

    def read(self, addr: int, size: int) -> bytes:
        """RQ1 in chunks of <= 128 bytes (BTS dividesize), collecting the DT1 replies.
        A reply may itself be split across several DT1 frames; we follow the address."""
        out = bytearray()
        while len(out) < size:
            start = add(addr, len(out))
            n = min(MAX_FRAME, size - len(out))
            got = bytearray()
            m = self._expect(lambda m, a=start: m["kind"] == "dt1" and m["addr"] == a,
                             rq1(start, n, self.dev))
            got += m["data"]
            while len(got) < n:                      # continuation frames, if any
                nxt = add(start, len(got))
                ev, slot = threading.Event(), []
                pred = (lambda m, a=nxt: m["kind"] == "dt1" and m["addr"] == a)
                with self._lock:
                    self._waiters.append((pred, ev, slot))
                if not ev.wait(self.timeout):
                    raise TimeoutError(f"continuation at {nxt:08X}")
                got += slot[0]["data"]
            out += got[:n]
        return bytes(out)

    def write(self, addr: int, data: bytes):
        self.send(dt1(addr, data, self.dev))      # no ACK for ordinary DT1 (spec §7.2)

    def connect(self):
        """BTS handshake (spec §8.1)."""
        self.identify()
        level = self.read(0x7F000000, 1)[0]
        self.write(0x7F000001, b"\x00")
        mode = self.read(0x7F000001, 1)[0]
        if mode != 0:
            raise RuntimeError("another editor holds the amp (EDITOR_COMMUNICATION_MODE=1)")
        self.write(0x7F000001, b"\x01")
        rev = self.read(0x7F000003, 1)[0]
        return {"dev": self.dev, "level": level, "revision": rev}

    def close(self):
        try:
            self.write(0x7F000001, b"\x00")
            time.sleep(0.1)
        finally:
            self.mi.close_port(); self.mo.close_port()

    # semantics ---------------------------------------------------------------
    def get(self, name):
        e = param(name)
        return decode_value(e, self.read(e["_a"], e.get("size", 1)))

    def set(self, name, value):
        e = param(name)
        self.write(e["_a"], encode_value(e, value))

    def patch_name(self):
        return self.read(TEMP, 16).decode("ascii", "replace").rstrip()

    def read_patch(self, base=TEMP) -> dict:
        """Read a whole patch block by block, as BTS does. Returns {block_name: bytes}."""
        out = {}
        for name, off, size in patch_blocks():
            out[name] = self.read(add(base, off), size)
        return out


def live_demo():
    k = Katana()
    try:
        print("connect:", k.connect())
        print("patch name:", repr(k.patch_name()))
        g = int(k.get("Knob.panel-amp-gain"))          # temp-patch mirror of the knob
        print("gain:", g)
        k.write(param("PanelKnob.GAIN")["_a"], bytes([min(100, g + 10)])); time.sleep(0.5)
        print("gain after +10:", k.get("Knob.panel-amp-gain"))
        k.write(param("PanelKnob.GAIN")["_a"], bytes([g]))
        print("restored:", k.get("Knob.panel-amp-gain"))
    finally:
        k.close()


def live_dump():
    k = Katana()
    try:
        k.connect()
        for name, data in k.read_patch().items():
            off = dict((b, o) for b, o, _ in patch_blocks())[name]
            print(describe(parse(dt1(add(TEMP, off), data))))
    finally:
        k.close()


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(0)
    if a[0] == "decode":
        cmd_decode(a[1:])
    elif a[0] == "raw":
        cmd_decode(a[1:], raw=True)
    elif a[0] == "selftest":
        sys.exit(cmd_selftest())
    elif a[0] == "demo":
        live_demo()
    elif a[0] == "dump":
        live_dump()
    else:
        print(__doc__); sys.exit(2)
