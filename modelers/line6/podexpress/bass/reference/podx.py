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
def set_param(slot, param, value: float):
    pid = sym_id(param) if isinstance(param, str) else param
    return record(CMD["SET_PARAM"], struct.pack("<IIIf", slot, pid, VT_FLOAT, value))
def get_param(slot, param):
    pid = sym_id(param) if isinstance(param, str) else param
    return record(CMD["GET_PARAM"], struct.pack("<II", slot, pid))
def set_slot_model(slot, model):
    mid = sym_id(model) if isinstance(model, str) else model
    return record(CMD["SET_SLOT_MODEL"], struct.pack("<II", slot, mid))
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
        pod.set_param(2, "Drive", 0.7)   # slot 2 = Amp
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
    def set_slot_model(self, s, m):    return self._value(self.request(set_slot_model(s, m)))
    def get_param(self, slot, p):      return self._value(self.request(get_param(slot, p)))
    def set_param(self, slot, p, v):   return self._value(self.request(set_param(slot, p, v)))


def live_demo():
    pod = PodExpress()
    print("ping:", pod.ping().hex(" "))
    for s, n in SLOTS.items():
        try: print(f"slot {s} {n:6s}: {pod.slot_model(s)}")
        except Exception as e: print(f"slot {s}: {e}")
    d = pod.get_param(2, "Drive"); print("Amp Drive =", d)
    pod.set_param(2, "Drive", min(1.0, d + 0.1)); print("Amp Drive ->", pod.get_param(2, "Drive"))
    pod.set_param(2, "Drive", d); print("restored")
