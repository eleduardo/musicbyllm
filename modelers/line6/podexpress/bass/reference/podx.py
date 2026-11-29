#!/usr/bin/env python3
"""
podx.py - POD Express (Bass) "Parker" SysEx transport: encode / decode / annotate.

Derived from static analysis of POD Express Edit 1.20 (macOS, arm64):
  fragment sender   : L6ParkerMidiMsgPortMultiplexor  @ 0x100129d94
  header builder    :                                 @ 0x100129fd8
  receiver          :                                 @ 0x10012a140
  7-bit packer      :                                 @ 0x1000b75d4

Usage:
  podx.py decode capture.syx [more.syx ...]   # raw .syx (MIDI Monitor "Save SysEx")
  podx.py decode capture.txt                  # any text with hex bytes "F0 00 01 0C ... F7"
  podx.py raw     capture.mmon                # transport-level hexdump only
  podx.py demo                                # live: needs `pip install python-rtmidi`
  podx.py selftest
"""
import json, os, re, struct, sys, zlib
from collections import defaultdict

L6_MFR = (0x00, 0x01, 0x0C)
PARKER_OP = 0x4D          # 'M'  - Parker multiplexed message
MAX_RAW_PER_FRAG = 210    # raw payload bytes per SysEx fragment (-> 240 packed)

# ---------------------------------------------------------------- 7-bit packing
def pack7(raw: bytes) -> bytes:
    """8-to-7 packing exactly as the app does it: every group of 7 raw bytes
    becomes 1 'MSB byte' + 7 low-7-bit bytes. Bit (6-k) of the MSB byte holds
    bit7 of raw byte k. The final group is always zero-padded to 7."""
    out = bytearray()
    for i in range(0, len(raw), 7):
        grp = raw[i:i + 7]
        msb = 0
        body = bytearray()
        for k in range(7):
            b = grp[k] if k < len(grp) else 0
            if b & 0x80:
                msb |= 0x40 >> k
            body.append(b & 0x7F)
        out.append(msb)
        out += body
    return bytes(out)

def unpack7(packed: bytes, raw_len: int | None = None) -> bytes:
    out = bytearray()
    for i in range(0, len(packed), 8):
        grp = packed[i:i + 8]
        msb = grp[0]
        for k, b in enumerate(grp[1:]):
            out.append(b | (0x80 if msb & (0x40 >> k) else 0))
    return bytes(out[:raw_len] if raw_len is not None else out)

# ---------------------------------------------------------------- framing
def build_fragments(family: int, dev: int, channel: int, seq: int, payload: bytes):
    """Split one logical message into Parker SysEx frames (host->device)."""
    frags = []
    chunks = [payload[i:i + MAX_RAW_PER_FRAG] for i in range(0, len(payload), MAX_RAW_PER_FRAG)] or [b""]
    for idx, chunk in enumerate(chunks):
        n = len(chunk) - 1
        hdr = bytes([0xF0, *L6_MFR, family & 0x7F, dev & 0x7F, PARKER_OP,
                     channel & 0x7F, seq & 0x7F, idx & 0x7F, (n >> 4) & 0x0F, n & 0x0F])
        frags.append(hdr + pack7(chunk) + b"\xF7")
    return frags

def parse_frame(f: bytes):
    """Return dict for a Parker frame, or None if it is some other SysEx."""
    if len(f) < 13 or f[0] != 0xF0 or tuple(f[1:4]) != L6_MFR or f[6] != PARKER_OP:
        return None
    raw_len = ((f[10] & 0x0F) << 4 | (f[11] & 0x0F)) + 1
    body = f[12:-1] if f[-1] == 0xF7 else f[12:]
    return dict(family=f[4], dev=f[5], channel=f[7], seq=f[8], frag=f[9],
                raw_len=raw_len, data=unpack7(body, raw_len))

def reassemble(frames):
    """Join fragments into logical messages. A message starts at fragment 0;
    later fragments with the same (direction, channel, seq) are appended.
    (seq is only 7-bit and wraps, so it is not used as a global key.)"""
    msgs, open_ = [], {}
    for direction, fr in frames:
        p = parse_frame(fr)
        if p is None:
            msgs.append(dict(direction=direction, other=fr))
            continue
        k = (direction, p["channel"])
        cur = open_.get(k)
        if p["frag"] == 0 or cur is None or cur["seq"] != p["seq"]:
            cur = dict(direction=direction, family=p["family"], dev=p["dev"], channel=p["channel"],
                       seq=p["seq"], nfrags=0, payload=b"")
            open_[k] = cur
            msgs.append(cur)
        cur["nfrags"] += 1
        cur["payload"] += p["data"]
    return msgs

def records(msgs):
    """Application layer: per (direction, channel) byte stream of
    little-endian records  [u32 cmd][u32 len][len bytes body]."""
    bufs, out = {}, []
    for m in msgs:
        if "payload" not in m:
            continue
        k = (m["direction"], m["channel"])
        b = bufs.get(k, b"") + m["payload"]
        while len(b) >= 8:
            cmd, ln = struct.unpack_from("<II", b, 0)
            if len(b) < 8 + ln:
                break
            out.append(dict(direction=m["direction"], channel=m["channel"], cmd=cmd, body=b[8:8 + ln]))
            b = b[8 + ln:]
        bufs[k] = b
    return out

# ---------------------------------------------------------------- application layer
# Wire IDs for models and params are INDEXES into P38SymbolTable.dat
# (shipped in POD Express Edit.app/Contents/Resources). symbols.json holds that table.
_SYMS = None
def symbols():
    global _SYMS
    if _SYMS is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog", "symbols.json")
        _SYMS = json.load(open(p)) if os.path.exists(p) else []
    return _SYMS

def sym(i):
    S = symbols()
    return S[i] if 0 <= i < len(S) else f"#{i}"

def sym_id(name):
    return symbols().index(name)

# The model catalog (tools/extract_pod_catalog.py): per-slot null models (spec §8.3)
# and every param's wire type (spec §8.4).
_CAT = None
def catalog():
    global _CAT
    if _CAT is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog", "models.json")
        if not os.path.exists(p):
            raise FileNotFoundError(f"model catalog not found: {p} (run tools/extract_pod_catalog.py)")
        _CAT = json.load(open(p))
    return _CAT

def slot_info(slot):
    for s in catalog()["slots"]:
        if s["index"] == slot:
            return s
    raise ValueError(f"slot {slot} is not in the catalog (slot 1 is unknown, spec §8.2)")

def null_model(slot):
    """The model ID that turns `slot` off (spec §8.3). Raises if the slot cannot be off
    or if its null model is unknown; never guesses."""
    s = slot_info(slot)
    if not s["can_be_off"]:
        raise ValueError(f"slot {slot} ({s['block']}) cannot be turned off (spec §8.3)")
    if s["null_model"] is None:
        raise ValueError(f"slot {slot} ({s['block']}): its null model is unknown (spec §8.3 [?])")
    return s["null_model"]

VT_OF = {"int": 0x02, "bool": 0x03, "float": 0x04}   # catalog type -> wire value type (spec §8.4)

def wire_type(slot, param, model=None):
    """Wire value type for `param` in `slot`, from the catalog. `model` (symbol or ID)
    picks the model; without it, every model allowed in the slot that has the param
    must agree, otherwise the call is ambiguous (e.g. Comp Ratio: DELUXE int, LIMITER float)."""
    pid = sym_id(param) if isinstance(param, str) else param
    models = catalog()["models"]
    if model is not None:
        mid = sym_id(model) if isinstance(model, str) else model
        cands = [models[str(mid)]] if str(mid) in models else []
    else:
        cands = [models[str(m)] for m in slot_info(slot)["allowed_models"]]
    types = {p["type"] for m in cands for p in m["params"] if p["id"] == pid}
    if not types:
        raise ValueError(f"param {sym(pid)} is not a param of {sym(model) if isinstance(model, int) else model or 'any model in slot %d' % slot}")
    if len(types) > 1:
        raise ValueError(f"param {sym(pid)} has different wire types in slot {slot} ({sorted(types)}); pass model=")
    return VT_OF[types.pop()]

def encode_value(vt, value):
    if vt == VT_FLOAT:
        return struct.pack("<f", value)
    if vt in (VT_INT, VT_BOOL):
        if isinstance(value, bool) or int(value) != value:
            raise ValueError(f"value {value!r} is not an integer for wire type {vt:#04x}")
        if vt == VT_BOOL and value not in (0, 1):
            raise ValueError(f"bool value must be 0 or 1, got {value!r}")
        return struct.pack("<i", int(value))
    raise ValueError(f"cannot encode wire type {vt:#04x}")

CMD = dict(PING=0x01, GET_PRESET_NAME=0x06, GET_SLOT_MODEL=0x07, SET_SLOT_MODEL=0x08,
           GET_PARAM=0x09, SET_PARAM=0x0A, GET_TEMPO=0x0B, GET_GLOBAL=0x0D, SELECT_PRESET=0x0E)
# device -> host
EVT = dict(RESPONSE=0x01, PRESET_CHANGED=0x02, SLOT_MODEL_CHANGED=0x03, PARAM_CHANGED=0x04, STATE_06=0x06)
CMD_NAME = {v: k for k, v in CMD.items()}
EVT_NAME = {v: k for k, v in EVT.items()}
VT_INT, VT_BOOL, VT_FLOAT, VT_STRING = 0x02, 0x03, 0x04, 0x11
SLOTS = {0: "Gate", 1: "slot1?", 2: "Amp", 3: "Cab", 4: "Comp", 5: "Synth", 6: "Drive", 7: "ModDelay"}

def record(cmd, body=b""):
    return struct.pack("<II", cmd, len(body)) + body

def typed_value(vt, raw):
    if vt == VT_FLOAT: return struct.unpack("<f", raw[:4])[0]
    if vt in (VT_INT, VT_BOOL): return struct.unpack("<i", raw[:4])[0]
    if vt == VT_STRING: return raw.split(b"\0")[0].decode("latin1")
    return raw.hex(" ")

def describe(rec):
    d, c, b = rec["direction"], rec["cmd"], rec["body"]
    w = lambda i: struct.unpack_from("<I", b, 4 * i)[0]
    if d == "out":
        n = CMD_NAME.get(c, f"CMD_{c:02X}")
        if rec.get("channel") == 1: n = {0x06: "LIB_GET_PRESET_NAME", 0x0E: "LIB_SELECT_PRESET"}.get(c, f"LIB_CMD_{c:02X}")
        if c in (CMD["SET_SLOT_MODEL"],) and len(b) == 8: return f"{n} slot={SLOTS.get(w(0))} model={sym(w(1))}"
        if c == CMD["GET_PARAM"] and len(b) == 8: return f"{n} slot={SLOTS.get(w(0))} param={sym(w(1))}"
        if c == CMD["SET_PARAM"] and len(b) >= 16: return f"{n} slot={SLOTS.get(w(0))} param={sym(w(1))} = {typed_value(w(2), b[12:])}"
        if c == CMD["GET_SLOT_MODEL"]: return f"{n} slot={SLOTS.get(w(0))}"
        if len(b) == 4: return f"{n} {w(0)}"
        return f"{n} {b.hex(' ')}"
    n = EVT_NAME.get(c, f"EVT_{c:02X}")
    if c == EVT["RESPONSE"]:
        if len(b) == 4: return f"RESPONSE status={w(0)}" if w(0) < 0x100 else f"RESPONSE {b.hex(' ')}"
        if len(b) == 8: return f"RESPONSE status={w(0)} model={sym(w(1))}"
        return f"RESPONSE status={w(0)} value={typed_value(w(1), b[8:])!r}"
    if c == EVT["SLOT_MODEL_CHANGED"] and len(b) == 8: return f"{n} slot={SLOTS.get(w(0))} model={sym(w(1))}"
    if c == EVT["PARAM_CHANGED"] and len(b) >= 16: return f"{n} slot={SLOTS.get(w(0))} param={sym(w(1))} = {typed_value(w(2), b[12:])}"
    if c == EVT["PRESET_CHANGED"] and len(b) == 16: return f"{n} preset={w(1)} ({b.hex(' ')})"
    if c == EVT["STATE_06"] and len(b) == 12: return f"{n} id={w(0)} {typed_value(w(1), b[8:])}"
    return f"{n} {b.hex(' ')}"

# convenience builders (host -> device)
def set_param(slot, param, value, model=None, vt=None):
    """SET_PARAM with the catalog's wire type for the param (spec §8.4):
    int -> 0x02, bool -> 0x03, float -> 0x04. `vt` overrides it (experiments only)."""
    pid = sym_id(param) if isinstance(param, str) else param
    if vt is None:
        vt = wire_type(slot, pid, model)
    return record(CMD["SET_PARAM"], struct.pack("<III", slot, pid, vt) + encode_value(vt, value))
def get_param(slot, param):
    pid = sym_id(param) if isinstance(param, str) else param
    return record(CMD["GET_PARAM"], struct.pack("<II", slot, pid))
def set_slot_model(slot, model):
    """`model` None turns the slot off with that slot's null model (spec §8.3)."""
    if model is None:
        mid = null_model(slot)
    else:
        mid = sym_id(model) if isinstance(model, str) else model
    return record(CMD["SET_SLOT_MODEL"], struct.pack("<II", slot, mid))
def turn_off(slot): return set_slot_model(slot, None)
def get_slot_model(slot): return record(CMD["GET_SLOT_MODEL"], struct.pack("<I", slot))
def select_preset(i): return record(CMD["SELECT_PRESET"], struct.pack("<I", i))
def get_preset_name(i): return record(CMD["GET_PRESET_NAME"], struct.pack("<I", i))
def ping(): return record(CMD["PING"])

def hexdump(b: bytes, width=16):
    return "\n".join(f"    {i:04x}  {b[i:i+width].hex(' ')}" for i in range(0, len(b), width))

# ---------------------------------------------------------------- input parsing
def read_mmon(path):
    """MIDI Monitor document -> [(direction, frame_bytes, t_seconds)]."""
    import plistlib
    doc = plistlib.load(open(path, "rb"))
    objs = plistlib.loads(doc["messageData"])["$objects"]
    out = []
    for o in objs:
        if isinstance(o, dict) and "data" in o and o.get("statusByte") == 0xF0:
            ep = objs[o["originatingEndpoint"].data]
            d = objs[o["data"].data]
            direction = "out" if str(ep).startswith("To") else "in"
            out.append((direction, b"\xF0" + bytes(d) + b"\xF7", o.get("clockTimeStamp", 0.0)))
    return out

def read_sysex(path):
    data = open(path, "rb").read()
    if path.lower().endswith((".syx", ".bin")) or data[:1] == b"\xF0":
        stream = data
    else:  # text: pull every hex byte token
        toks = re.findall(r"\b[0-9A-Fa-f]{2}\b", data.decode("utf-8", "replace"))
        stream = bytes(int(t, 16) for t in toks)
    frames, cur = [], None
    for b in stream:
        if b == 0xF0:
            cur = bytearray([b])
        elif cur is not None:
            cur.append(b)
            if b == 0xF7:
                frames.append(bytes(cur)); cur = None
    return frames

def cmd_decode(paths, raw=False):
    frames = []
    for p in paths:
        if p.endswith(".mmon"):
            frames += [(d, f) for d, f, _ in read_mmon(p)]
        else:
            frames += [("?", f) for f in read_sysex(p)]
    msgs = reassemble(frames)
    if raw:
        for m in msgs:
            if "payload" in m:
                print(f"[{m['direction']}] ch={m['channel']} seq={m['seq']}"); print(hexdump(m["payload"]))
        return
    for r in records(msgs):
        print(f"ch{r['channel']} {'->' if r['direction']=='out' else '<-'} {describe(r)}")

def cmd_selftest():
    import random
    rnd = random.Random(1)
    for n in (1, 6, 7, 8, 209, 210, 211, 500, 1000):
        pl = bytes(rnd.randrange(256) for _ in range(n))
        frs = build_fragments(0x25, 0x07, 3, 42, pl)
        assert all(max(f[1:-1]) < 0x80 for f in frs), "non-7-bit byte in frame"
        msgs = reassemble([("out", f) for f in frs])
        assert msgs[0]["payload"] == pl, n
    # app layer: matches a captured Drive write
    assert set_param(2, "Drive", 0.5)[:20] == bytes.fromhex("0a000000100000000200000001000000040000 00".replace(" ",""))

    def frames(rec, seq):  # the app sends header and body as two SysEx messages, consecutive SQ
        return build_fragments(0x25, 0x07, 0, seq, rec[:8]) + build_fragments(0x25, 0x07, 0, seq + 1, rec[8:])
    def vec(*hexes): return [bytes.fromhex(h) for h in hexes]

    # V8 (spec §11): SET_PARAM Amp Drive = 0.5, float, SQ 0 then 1
    assert frames(set_param(2, "Drive", 0.5), 0) == vec(
        "F0 00 01 0C 25 07 4D 00 00 00 00 07 00 0A 00 00 00 10 00 00 00 00 00 00 00 00 00 00 F7",
        "F0 00 01 0C 25 07 4D 00 01 00 00 0F 00 02 00 00 00 01 00 00 00 00 04 00 00 00 00 00 00 00 3F 00 00 00 00 00 F7")
    # V5 (spec §11): Comp off = SET_SLOT_MODEL slot 4 -> 607, SQ 0x31/0x32
    assert frames(turn_off(4), 0x31) == vec(
        "F0 00 01 0C 25 07 4D 00 31 00 00 07 00 08 00 00 00 08 00 00 00 00 00 00 00 00 00 00 F7",
        "F0 00 01 0C 25 07 4D 00 32 00 00 07 00 04 00 00 00 5F 02 00 00 00 00 00 00 00 00 00 F7")
    # Cab off = SET_SLOT_MODEL slot 3 -> 82 (HD2_AppNullModelMono), verbatim from capture 10, SQ 0x59/0x5A
    assert frames(turn_off(3), 0x59) == vec(
        "F0 00 01 0C 25 07 4D 00 59 00 00 07 00 08 00 00 00 08 00 00 00 00 00 00 00 00 00 00 F7",
        "F0 00 01 0C 25 07 4D 00 5A 00 00 07 00 03 00 00 00 52 00 00 00 00 00 00 00 00 00 00 F7")
    #   ... and the device's SLOT_MODEL_CHANGED reply decodes to slot 3 = 82
    ev = records(reassemble([("in", bytes.fromhex(
        "F0 00 01 0C 25 07 4D 00 18 00 00 0F 00 03 00 00 00 08 00 00 00 00 03 00 00 00 52 00 00 00 00 00 00 00 00 00 F7"))]))
    assert describe(ev[0]) == "SLOT_MODEL_CHANGED slot=Cab model=HD2_AppNullModelMono", describe(ev[0])
    # Amp off = SET_SLOT_MODEL slot 2 -> 82 (HD2_AppNullModelMono, like the Cab), verbatim from capture 11, SQ 0x55/0x56
    assert frames(turn_off(2), 0x55) == vec(
        "F0 00 01 0C 25 07 4D 00 55 00 00 07 00 08 00 00 00 08 00 00 00 00 00 00 00 00 00 00 F7",
        "F0 00 01 0C 25 07 4D 00 56 00 00 07 00 02 00 00 00 52 00 00 00 00 00 00 00 00 00 00 F7")
    ev = records(reassemble([("in", bytes.fromhex(
        "F0 00 01 0C 25 07 4D 00 78 00 00 0F 00 03 00 00 00 08 00 00 00 00 02 00 00 00 52 00 00 00 00 00 00 00 00 00 F7"))]))
    assert describe(ev[0]) == "SLOT_MODEL_CHANGED slot=Amp model=HD2_AppNullModelMono", describe(ev[0])
    # int wire type (0x02): GRIT MidFreq = 2, verbatim from capture 06, SQ 0x64/0x65
    assert frames(set_param(2, "MidFreq", 2), 0x64) == vec(
        "F0 00 01 0C 25 07 4D 00 64 00 00 07 00 0A 00 00 00 10 00 00 00 00 00 00 00 00 00 00 F7",
        "F0 00 01 0C 25 07 4D 00 65 00 00 0F 04 02 00 00 00 02 00 00 00 00 02 00 00 00 02 00 00 00 00 00 00 00 00 00 F7")
    # bool wire type (0x03): LA COMP Type = 1 (Limit), verbatim from capture 06, SQ 0x5A/0x5B
    assert frames(set_param(4, "Type", 1), 0x5A) == vec(
        "F0 00 01 0C 25 07 4D 00 5A 00 00 07 00 0A 00 00 00 10 00 00 00 00 00 00 00 00 00 00 F7",
        "F0 00 01 0C 25 07 4D 00 5B 00 00 0F 04 04 00 00 00 02 02 00 00 00 03 00 00 00 01 00 00 00 00 00 00 00 00 00 F7")
    # every slot's off model comes from the catalog (spec 1.2 §8.3, all [C]); the Gate cannot be off
    assert [null_model(s) for s in (2, 3, 4, 5, 6, 7)] == [82, 82, 607, 607, 607, 349]
    for bad in (lambda: turn_off(0), lambda: set_param(4, "Ratio", 3),
                lambda: set_param(2, "MidFreq", 1.5), lambda: set_param(2, "Contour", 2)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    assert set_param(4, "Ratio", 3, model="MM_DeluxeComp_Mono")[16:20] == b"\x02\x00\x00\x00"     # DELUXE: int
    assert set_param(4, "Ratio", 3, model="MM_RochesterComp_Mono")[16:20] == b"\x04\x00\x00\x00"  # LIMITER: float
    print("selftest OK; example frame:", build_fragments(0x25, 0x07, 1, 0, b"\x01\x02\x03")[0].hex(" "))

if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "selftest":
        cmd_selftest()
    elif len(sys.argv) >= 3 and sys.argv[1] in ("decode", "raw"):
        cmd_decode(sys.argv[2:], raw=sys.argv[1] == "raw")
    elif len(sys.argv) >= 2 and sys.argv[1] == "demo":
        live_demo()
    else:
        print(__doc__)


# ---------------------------------------------------------------- live client
class PodExpress:
    """Minimal synchronous client via python-rtmidi.
    Channel 0 = editor (edit buffer: slots/params), channel 1 = librarian (presets).
    Each channel has its own record stream, sequence counter and in-order responses.

        pod = PodExpress()
        pod.select_preset(2)
        pod.set_param(2, "Drive", 0.7)   # slot 2 = Amp; wire type from the catalog
        pod.turn_off(3)                  # Cab off: the slot's own null model (82)
    """
    FAMILY, DEV = 0x25, 0x07
    EDITOR, LIBRARIAN = 0, 1

    def __init__(self, port_match="POD Express", timeout=1.0):
        import rtmidi, queue
        self.mo, self.mi = rtmidi.MidiOut(), rtmidi.MidiIn()
        self.mi.ignore_types(sysex=False)
        pick = lambda ports: next(i for i, n in enumerate(ports) if port_match in n)
        self.mo.open_port(pick(self.mo.get_ports()))
        self.mi.open_port(pick(self.mi.get_ports()))
        self.timeout = timeout
        self._q = {0: queue.Queue(), 1: queue.Queue()}
        self._buf = {0: b"", 1: b""}
        self._seq = {0: 0, 1: 0}
        self.events = []                       # unsolicited notifications
        self.mi.set_callback(lambda ev, _: self._on_midi(ev[0]))

    def _on_midi(self, msg):
        p = parse_frame(bytes(msg))
        if not p or p["dev"] != self.DEV:
            return
        ch = p["channel"]
        buf = self._buf.get(ch, b"") + p["data"]
        while len(buf) >= 8:
            cmd, ln = struct.unpack_from("<II", buf)
            if len(buf) < 8 + ln:
                break
            rec = dict(direction="in", channel=ch, cmd=cmd, body=buf[8:8 + ln])
            buf = buf[8 + ln:]
            if cmd == EVT["RESPONSE"] and ch in self._q:
                self._q[ch].put(rec)
            else:
                self.events.append(rec)
        self._buf[ch] = buf

    def _send(self, ch, payload):
        for fr in build_fragments(self.FAMILY, self.DEV, ch, self._seq[ch], payload):
            self.mo.send_message(list(fr))
        self._seq[ch] = (self._seq[ch] + 1) & 0x7F

    def request(self, rec_bytes, ch=0):
        self._send(ch, rec_bytes[:8])          # header and body as separate SysEx, like the app
        if len(rec_bytes) > 8:
            self._send(ch, rec_bytes[8:])
        return self._q[ch].get(timeout=self.timeout)

    def _value(self, resp):
        b = resp["body"]
        st = struct.unpack_from("<I", b)[0]
        if st != 0: raise RuntimeError(f"device status {st}")
        if len(b) == 8: return sym(struct.unpack_from("<I", b, 4)[0])
        if len(b) > 8: return typed_value(struct.unpack_from("<I", b, 4)[0], b[8:])
        return None

    def ping(self):                    return self.request(ping())["body"]
    def select_preset(self, i):        return self._value(self.request(select_preset(i), self.LIBRARIAN))
    def preset_name(self, i):          return self._value(self.request(get_preset_name(i), self.LIBRARIAN))
    def slot_model(self, slot):        return self._value(self.request(get_slot_model(slot)))
    def set_slot_model(self, s, m):    return self._value(self.request(set_slot_model(s, m)))   # m None = off
    def turn_off(self, s):             return self._value(self.request(turn_off(s)))
    def get_param(self, slot, p):      return self._value(self.request(get_param(slot, p)))
    def set_param(self, slot, p, v, model=None):
        if model is None:   # resolve the wire type for the model actually in the slot
            try:
                return self._value(self.request(set_param(slot, p, v)))
            except ValueError:
                model = self.slot_model(slot)
        return self._value(self.request(set_param(slot, p, v, model=model)))


def live_demo():
    pod = PodExpress()
    print("ping:", pod.ping().hex(" "))
    for s, n in SLOTS.items():
        try: print(f"slot {s} {n:6s}: {pod.slot_model(s)}")
        except Exception as e: print(f"slot {s}: {e}")
    d = pod.get_param(2, "Drive"); print("Amp Drive =", d)
    pod.set_param(2, "Drive", min(1.0, d + 0.1)); print("Amp Drive ->", pod.get_param(2, "Drive"))
    pod.set_param(2, "Drive", d); print("restored")
