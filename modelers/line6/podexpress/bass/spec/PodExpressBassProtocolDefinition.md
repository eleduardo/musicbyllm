# PodExpressBassProtocolDefinition

**Spec version** 1.2 · 2026-11-29
**Device** Line 6 POD Express Bass (device ID `0x250007` / 2424839); firmware as shipped with POD Express Edit 1.20
**Purpose** A transport-agnostic, language-agnostic definition of the USB protocol. It is written so that it can be loaded as context to implement clients ("targets") layer by layer.

**Provenance**
- static analysis of the POD Express Edit 1.20 macOS binary
- `P38SymbolTable.dat` and `AssetDefs.plist` from its Resources folder
- MIDI Monitor captures from a real POD Express Bass: 01–04 and the live session; 06 selectors, 07 DEEP knob, 08 amp defaults, 10 Cab NONE (spec 1.1); 11 blocks off, 12/12b model defaults, 13/13a–c non-amp selectors (spec 1.2). Captures 07, 08, 12 and 13 hit MIDI Monitor's 1000-event limit and lost their beginning; the gaps are covered by later captures
- a UI pass in POD Express Edit (knob labels, selector positions) recorded in `catalog/ui_overrides.json`

Reference implementation: `podx.py`.

---

## 0. Conventions

- **Confidence tags:**
  - **[C]** confirmed on the wire
  - **[S]** confirmed in the app binary, not yet seen on the wire
  - **[I]** inferred, likely but unproven
  - **[?]** unknown
- **Byte order:** all multi-byte integers and floats in the application layer are **little-endian**. `u32` = unsigned 32-bit, `i32` = signed, `f32` = IEEE-754 single.
- **Hex** is written `0x4D` or as space-separated bytes `F0 00 01 0C`.
- **Directions:** "host" is the computer, phone or controller you are writing. "Device" is the POD. `H→D` = host to device, `D→H` = device to host.
- **Requirement words:** MUST / SHOULD / MAY as in RFC 2119.

## 1. Layer model

Implement and test each layer independently. Every layer's interface is defined in §10.

```
 L5  Domain model     presets, slots, models, params, symbol IDs, value types      §8
 L4  Messages         command catalog: requests, responses, events                 §7
 L3  Record stream    per-channel byte stream of [u32 cmd][u32 len][body]           §6
 L2  Codec            7-bit packing + fragmentation / reassembly                    §5
 L1  Frame            Line 6 "Parker" SysEx envelope (F0 … 4D … F7)                 §4
 L0  Transport        USB-MIDI class-compliant port; SysEx in/out                   §3
```

Session behavior (ordering, correlation, keep-alive, startup) is in §9. Conformance vectors are in §11.

## 2. Device identity

| Field | Value | Tag |
|---|---|---|
| Device ID (u32) | `0x00250007` | [C] |
| Family byte (wire) | `(id >> 16) & 0x7F` = `0x25` | [C] |
| Device byte (wire) | `id & 0x7F` = `0x07` | [C] |
| Sibling products | POD Express guitar `0x250006`, variant `0x25000A` | [S] |
| MIDI port name (macOS) | contains `POD Express Bass` | [C] |
| Line 6 SysEx manufacturer ID | `00 01 0C` | [C] |

A multi-product target SHOULD parameterize the family and device bytes. Only the Bass is confirmed on the wire.

## 3. L0: Transport

- The device enumerates as a **USB Audio/MIDI class-compliant** device. No vendor driver is required. [C]
- All protocol traffic is **MIDI System Exclusive** on the device's single MIDI in/out port pair. [C]
- There is no Note/CC traffic in this protocol. Whether the device also responds to MIDI CC is [?].
- The host OS MIDI stack (CoreMIDI, ALSA, WinMM/WinRT, WebMIDI, or a USB-host MIDI driver on an MCU) handles USB-MIDI event packets (CIN 0x4–0x7). L0 delivers and accepts **complete SysEx messages** `F0 … F7`.
  - If your stack delivers SysEx in pieces (some MCU USB-host stacks do), L0 MUST buffer until `F7`.
- Maximum frame size seen or produced: 12 + 240 + 1 = **253 bytes**, plus `F0`. [S]
- The vendor app also bundles libusb and uses only USB **control transfers**. That path belongs to other Line 6 products and firmware update. It is **not** used for normal Bass communication. [S]
- WebMIDI targets MUST request `sysex: true`.

## 4. L1: Frame ("Parker" SysEx envelope)

```
offset  0   1  2  3   4    5    6    7   8   9   10  11   12 … n-2   n-1
        F0  00 01 0C  FAM  DEV  4D   CH  SQ  FI  LH  LL   payload…   F7
```

| Off | Name | Meaning | Tag |
|---|---|---|---|
| 0 | SOX | `F0` | [C] |
| 1–3 | MFR | `00 01 0C` (Line 6) | [C] |
| 4 | FAM | family byte `0x25` | [C] |
| 5 | DEV | device byte `0x07` | [C] |
| 6 | OP | `0x4D` ('M'): Parker multiplexed message. Frames with any other OP are not part of this protocol; ignore them. | [C] |
| 7 | CH | logical channel (§6): `0` = editor, `1` = librarian | [C] |
| 8 | SQ | sequence number, 0–127, wraps | [C] |
| 9 | FI | fragment index within one logical message, from 0 | [S] (always 0 on the wire so far) |
| 10 | LH | high nibble of `rawLen − 1` (0–15) | [C] |
| 11 | LL | low nibble of `rawLen − 1` (0–15) | [C] |
| 12… | payload | 7-bit packed bytes (§5.1) | [C] |
| last | EOX | `F7` | [C] |

- `rawLen` = `(LH << 4 | LL) + 1`, from 1 to 256. It is the number of **unpacked** payload bytes in this frame. A frame always carries at least 1 raw byte.
- **SQ rules [C]:**
  - Each sender keeps **one counter per channel**: host ch0, host ch1, device ch0 and device ch1 are four independent counters.
  - The counter increments by 1 per logical message (not per fragment), modulo 128.
  - The device does not echo the host's SQ, so SQ is **not** a correlation ID.
  - Receivers MUST NOT reject frames based on SQ. They MAY use it to detect loss.
- **Receiver validation:** accept a frame iff `len ≥ 13`, `[1..3] == 00 01 0C`, `[6] == 4D` and `[5] == DEV`. The vendor app checks exactly these. [S]

## 5. L2: Codec

### 5.1 7-bit packing ("8-to-7")

Raw bytes are processed in groups of 7. Each group is emitted as **8** bytes:

```
out[0]   = MSB collector:  bit (6-k) = bit 7 of raw[k], for k = 0..6
out[1+k] = raw[k] & 0x7F
```

The final group is **zero-padded to 7 raw bytes**. Encoded length is always `8 × ceil(rawLen / 7)`.

```
pack(raw):
  out = []
  for i in 0, 7, 14, …:
    g = raw[i : i+7] padded with 0x00 to 7
    msb = 0
    for k in 0..6: if g[k] & 0x80: msb |= 0x40 >> k
    out += [msb] + [b & 0x7F for b in g]
  return out

unpack(enc, rawLen):
  out = []
  for i in 0, 8, 16, …:
    msb = enc[i]
    for k in 0..6: out += [enc[i+1+k] | (0x80 if msb & (0x40 >> k) else 0)]
  return out[0 : rawLen]          # drop padding
```

### 5.2 Fragmentation [S]

- A logical message with `N` raw bytes is split into `ceil(N / 210)` frames of at most **210 raw bytes** each (210 raw → 240 packed).
- All fragments carry the same CH and SQ, and FI counts up from 0.
- The vendor app sleeps about 5 ms between fragments of one message.
- Every message seen on the wire so far was ≤ 33 raw bytes, so a single fragment. Targets MUST still implement reassembly, because preset dumps and similar transfers are expected to be larger.

### 5.3 Reassembly

- Key the reassembly state by **(direction, CH)**.
  - A frame with `FI == 0` starts a new logical message and discards any incomplete one on that channel.
  - A frame with `FI > 0` and the same SQ appends to it.
- Completion: there is no explicit "last fragment" flag [?]. Because L3 is a length-prefixed stream, a target SHOULD forward each fragment's raw bytes to L3 as they arrive and let L3's length field decide when a record is complete. `podx.py` does this.

## 6. L3: Channels and record stream

### 6.1 Channels [C]

| CH | Name | Carries |
|---|---|---|
| 0 | **Editor** | edit-buffer reads and writes (slots, models, params), tempo, globals, keep-alive, and every unsolicited event |
| 1 | **Librarian** | preset select, preset names (and presumably preset storage) |

### 6.2 Record stream

For each (direction, channel) the concatenated unpacked payload bytes form a **byte stream of records**:

```
+--------+--------+-----------------+
| u32 cmd| u32 len| body[len] bytes |
+--------+--------+-----------------+
```

- Message and record boundaries are **independent** [C]:
  - The vendor app usually sends the 8-byte header in one SysEx message and the body in the next. This is how the app sent SET_PARAM.
  - Short records (body ≤ 4 bytes) are sometimes sent whole in a single message, e.g. SELECT_PRESET.
  - Device responses arrive as one message per record.
- Senders MAY use either style. Receivers MUST parse the stream and MUST NOT assume one record per message.
- `len` may be 0 (e.g. PING).

## 7. L4: Messages

### 7.1 Request/response model [C]

- Every **H→D** record is a request. The device answers each with exactly **one** `RESPONSE` record (cmd `0x01`) **on the same channel**.
- Responses on a channel come back **in the order the requests were sent**. Correlate them FIFO per channel; there is no transaction ID.
- Unsolicited **D→H events** (cmd ≠ `0x01`) can interleave anywhere and are never responses.

`RESPONSE` body:

| Form | Layout | When |
|---|---|---|
| Status only | `u32 status` | writes, SELECT_PRESET |
| Model ID | `u32 status, u32 symbolId` | GET_SLOT_MODEL |
| Typed value | `u32 status, u32 type, value…` | GET_PARAM, GET_TEMPO, GET_GLOBAL, GET_PRESET_NAME |
| Keep-alive | 4 opaque bytes, seen as `00 00 00 02` or `00 00 00 00` | PING [?] |

- `status == 0` means success. Non-zero codes have not been observed [?]. Treat them as errors and surface the value.
- Value types are listed in §8.4.

### 7.2 Editor channel (CH 0): host → device

| cmd | Name | Request body | Response | Tag |
|---|---|---|---|---|
| `0x01` | PING | *(empty)* | 4 opaque bytes | [C] |
| `0x07` | GET_SLOT_MODEL | `u32 slot` | `status, u32 modelId` | [C] |
| `0x08` | SET_SLOT_MODEL | `u32 slot, u32 modelId` | `status`, then events `0x03` | [C] |
| `0x09` | GET_PARAM | `u32 slot, u32 paramId` | `status, u32 type, value` | [C] |
| `0x0A` | SET_PARAM | `u32 slot, u32 paramId, u32 type, value` | `status`, then event `0x04` | [C] |
| `0x0B` | GET_TEMPO | `u32 0` | `status, type=4, f32 bpm` (seen 120.0 and 160.0) | [I] |
| `0x0D` | GET_GLOBAL | `u32 globalId`. Only `12` seen, which returns the **current preset index** (int). | `status, u32 type, value` | [C] for id 12; [I] for the general form |

Notes:
- The PING response is opaque. The app pings about every 5 s while idle and does not appear to care about the value.
- The app sends SET_PARAM up to roughly every 10 ms during a knob sweep. The device keeps up, but targets SHOULD coalesce updates (latest-value-wins) at about 50–100 Hz.

### 7.3 Librarian channel (CH 1): host → device

| cmd | Name | Request body | Response | Tag |
|---|---|---|---|---|
| `0x06` | GET_PRESET_NAME | `u32 presetIndex` | `status, type=0x11, char[17]` | [C] |
| `0x0E` | SELECT_PRESET | `u32 presetIndex` (0–6 seen) | `status`, then events on CH 0 | [C] |

### 7.4 Device → host events (all seen on CH 0)

| cmd | Name | Body | Trigger | Tag |
|---|---|---|---|---|
| `0x02` | PRESET_CHANGED | `u32 2, u32 presetIndex, u32 3, u32 0`. Only presetIndex is understood. | after SELECT_PRESET, and presumably the hardware footswitch | [C] / fields [?] |
| `0x03` | SLOT_MODEL_CHANGED | `u32 slot, u32 modelId` | after SET_SLOT_MODEL. An amp change emits **two**: Cab (auto-paired cab) first, then Amp. | [C] |
| `0x04` | PARAM_CHANGED | identical to the SET_PARAM body | after any param change, **including the host's own writes** | [C] |
| `0x06` | STATE | `u32 id, u32 type(=3 bool), u32 value`. ids 15–18, each sent twice on preset load, all 0 in captures. | preset load | [C] / meaning [?] (footswitch or LED state?) |

Note that cmd numbers are scoped by **direction and channel**: `0x06` is GET_PRESET_NAME on CH 1 H→D, but STATE on CH 0 D→H.

### 7.5 Observed app behavior (a recipe, not a requirement)

After SELECT_PRESET, the vendor app refreshes its UI by sending, in order:
1. `GET_GLOBAL 12`
2. `GET_PRESET_NAME n` (CH 1)
3. `GET_TEMPO 0`
4. for slots 2, 3, 0, 4, 5, 6, 7: `GET_SLOT_MODEL` followed by `GET_PARAM` for each of that model's params
5. `GET_GLOBAL 12`

After SET_SLOT_MODEL on the Amp it re-reads the Amp and Cab params the same way.

## 8. L5: Domain model

### 8.1 Symbol IDs [C]

- Every model ID and param ID on the wire is the **index of a name in the symbol table** `P38SymbolTable.dat` (720 entries for this firmware/app).
- Examples:
  - 1 = `Drive`, 17 = `Bass`
  - 124 = `HD2_AmpTucknGo`
  - 607 = `MM_AppNullModel_Mono`
- `symbols.json` is that table as a JSON array: `symbols[id] == name`.
- Because the table could change between firmware versions, a target SHOULD ship the table as data, not hard-code it.

`P38SymbolTable.dat` format (little-endian):
```
u32 count                       // 720
u32 poolSize
count × { u32 offset, u32 crc32(name), u32 length }   // offset into pool
char pool[]                     // NUL-separated ASCII names
```
The CRC32 field allows lookups by hash. IDs are the entry **index**, not the hash.

### 8.2 Slots [C]

| Slot | Block | Allowed models (Bass) | Mono/stereo |
|---|---|---|---|
| 0 | Gate | `MM_GateNoiseGateMono` (667) | mono |
| 1 | ? | not queried by the app [?] | |
| 2 | Amp | AMP list (Appendix A) | mono |
| 3 | Cab | CAB list. Auto-set when the Amp changes. | mono |
| 4 | Comp (preset key `FX0`) | COMP list | mono |
| 5 | Synth / Octave (`FX1`) | SYNTH list | mono |
| 6 | Drive / Dist (`FX2`) | DIST list | mono |
| 7 | Mod / Delay (`FX3`) | MOD + DELAY lists [I for delay] | stereo |

### 8.3 Turning blocks on and off [C]

- There is no enable flag on the wire. A block is turned **off** by setting its slot to a **null model**. The null model is **per slot**, not per mono/stereo:

  | Slot | Null model | Evidence |
  |---|---|---|
  | 2 Amp | `HD2_AppNullModelMono` = **82** | [C] capture 11 |
  | 3 Cab | `HD2_AppNullModelMono` = **82** | [C] capture 10 (Cab NONE) |
  | 4 Comp | `MM_AppNullModel_Mono` = **607** | [C] capture 02, vector V5; 12b |
  | 5 Synth, 6 Drive | `MM_AppNullModel_Mono` = **607** | [C] captures 11, 12 |
  | 7 Mod/Delay | `MM_AppNullModel_Stereo` = **349** | [C] captures 11, 12 |
  | 0 Gate | **cannot be turned off** in the app | [C] UI; the slot always holds `MM_GateNoiseGateMono` |

- A target MUST use the null model for the slot it is turning off. The Amp and Cab (the HD2 blocks) use 82; the effect slots use the `MM_` null models. Sending 607 to the Amp or Cab is not known to work.
- Turning it back **on** means setting a real model again. The device restores that model's last or default params [I].
- The editor's "NONE" entries (`NoComp`, `NoSynth`, …) are UI-only and do not exist in the symbol table.
- Preset JSON files contain `graphSlot_EnabledState`. Whether that is also a wire param is [?].

### 8.4 Value types [C]

| Code | Type | Encoding (4 bytes unless noted) |
|---|---|---|
| `0x02` | int | `i32` |
| `0x03` | bool | `u32` 0/1 |
| `0x04` | float | `f32` |
| `0x11` | string | fixed buffer (17 bytes seen). Content ends at the first NUL; bytes after it are junk. |

- For SET_PARAM a target MUST send the type the device uses for that param. The safest approach is to GET the param first and reuse the returned type.
- Continuous knobs are `float` (`0x04`).
- [C] (captures 06, 08) **Selectors** with three or more positions are `int` (`0x02`), numbered 0..n-1 in the order the app shows them: GRIT `MidFreq`, MODERN `Grunt`, `Attack`, `LoMidFreq`, `HiMidFreq`, DEEP `Voice`.
- [C] **Two-position controls are `bool` (`0x03`)**, even when they are not on/off: VINTAGE `Bright`, PUNCH `Contour`, MODERN `Distortion`, LA COMP `Type` (0 = Compress, 1 = Limit), `TempoSync1` (SYNC) on every Synth and Mod/Delay model, CHORUS `Mode`, MUTANT `Range` and `Drive`, BOOST `Boost` and `Bright` (1.2).
- [C] (1.2) Non-amp selectors are `int`: DELUXE `Ratio` 0..5, MUTANT `Mode` 0..2 (three positions; the plist says bool), DELAY `BitDepth` and `SampleRate` 0..7, and `SyncSelect1` (Note) **1..19 on every model**, Synth included (the plist says 0..18 for GROWL and STRING).
- [C] (captures 04, live session) The device also reports CHORUS `TempoSync1` and `Mode`, and BOOST `Boost` and `Bright`, as `bool` (0x03) on GET; CHORUS `SyncSelect1` and DELUXE `Ratio` as `int` (0x02).
- [I] Every other two-position param is `bool` by the same rule: `TempoSync1` on GROWL, STRING, FLANGER, PHASER and DELAY; MUTANT `Mode`, `Range` and `Drive`. None of them has been seen on the wire yet.
- The wire type cannot be inferred from the range: `AssetDefs.plist` calls all of these `int`. Appendix A's `type` column gives the **wire** type for every param.

### 8.5 Param value ranges

- Float params use **engine units**: most knobs are 0.0–1.0, but some use real units.
  - `Level` is in dB, −60 to +6.
  - Cab `LowCut` and `HighCut` are in Hz.
  - Gate `Threshold` is in dB.
  - Rates and speeds are in Hz.
- Ranges and defaults per model are in Appendix A.
- The device does not appear to clamp out-of-range values [?]. Targets SHOULD clamp.

### 8.6 Presets [C]

- Presets are indexed from 0. Seven were observed (0–6), with names such as Punch, Grit, Vintage, Modern, Studio and Deep.
- The current preset index is available through `GET_GLOBAL 12`.
- Saving or renaming presets has not been captured yet [?].

## 9. Session behavior

1. **Open:** open the MIDI in/out ports whose name contains `POD Express Bass` and enable SysEx reception.
2. **Handshake:** none observed. The device answered requests immediately in mid-session captures. The vendor app's initial connect sequence has not been captured [?]. A target SHOULD:
   - start with `PING`, then `GET_GLOBAL 12`
   - treat a timeout as "not connected"
3. **Correlation:** keep one FIFO of outstanding requests per channel and match each `RESPONSE` to the oldest one on that channel.
   - Do not pipeline so deeply that the device's input queue overflows. The app keeps fewer than about 10 requests in flight.
   - A timeout of 1 s per request is reasonable.
4. **Events:** deliver every non-`0x01` record to an event sink. `PARAM_CHANGED` echoes your own writes, so a UI should de-duplicate by (slot, param, value).
5. **Keep-alive:** send `PING` about every 5 s when idle (the app does this). Whether the device needs it is [?].
6. **Coexistence:** the vendor app and your target will both receive device responses. Run only one controller at a time.

## 10. Layer interfaces (language-neutral)

```
L0 Transport
  open(portMatch) / close()
  send(sysex: bytes)                      // complete F0..F7
  onReceive(cb: (sysex: bytes) -> void)

L1 Frame
  encodeFrame(fam, dev, ch, sq, fi, rawLen, packed) -> bytes
  decodeFrame(bytes) -> {fam, dev, ch, sq, fi, rawLen, packed} | NotParker

L2 Codec
  pack(raw) -> packed ;  unpack(packed, rawLen) -> raw
  fragment(fam, dev, ch, sq, raw) -> [frame]      // ≤210 raw per frame
  Reassembler.push(frame) -> raw bytes for L3      // keyed by (dir, ch)

L3 Records
  RecordWriter(ch): write(cmd, body) -> raw bytes (header+body; may be split into two messages)
  RecordReader(ch): push(raw) -> [ {cmd, body} ]   // stream parser

L4 Messages
  Request encoders:  ping(), getSlotModel(slot), setSlotModel(slot, id), getParam(slot, id),
                     setParam(slot, id, type, value), getTempo(), getGlobal(id),
                     lib.getPresetName(i), lib.selectPreset(i)
  Decoders:          Response{status, kind, value}, Event{PresetChanged|SlotModelChanged|ParamChanged|State}
  Session:           request(ch, record) -> Future<Response>; events: Stream<Event>

L5 Domain
  SymbolTable(id <-> name), SlotMap, ModelCatalog (Appendix A), typed parameter API:
    pod.amp.drive = 0.7 ;  pod.comp.off() ;  pod.selectPreset(3) ;  pod.preset.name
```

Notes on likely targets:

| Target | L0 | Notes |
|---|---|---|
| Python | python-rtmidi / mido | the reference implementation is `podx.py` |
| Rust | `midir` | `sysex` is enabled by default on input; `ignore(Ignore::None)` |
| Go | `gitlab.com/gomidi/midi/v2` with the rtmidi or portmidi driver | |
| Swift / iOS / macOS | CoreMIDI `MIDISendSysex` / `MIDIInputPortCreateWithProtocol` | iOS needs a USB-C or Camera Connection adapter |
| Web | Web MIDI `navigator.requestMIDIAccess({sysex:true})` | Chrome/Edge only; HTTPS is required |
| MCU (ESP32-S3, RP2040, Teensy 4.x) | USB-host MIDI (TinyUSB host MIDI, USBHost_t36) | L0 must assemble SysEx across 3-byte USB-MIDI packets. Use static buffers of 256 bytes or more. |

## 11. Conformance test vectors

These are taken verbatim from the captures, with `F0`/`F7` included. An implementation MUST decode every vector to the stated meaning and MUST encode the H→D vectors byte-for-byte, given the same CH and SQ.

**V1: SET_PARAM Amp Drive, header message** (CH 0, SQ 0x3C)
```
F0 00 01 0C 25 07 4D 00 3C 00 00 07 00 0A 00 00 00 10 00 00 00 00 00 00 00 00 00 00 F7
raw = 0A 00 00 00 10 00 00 00          → cmd 0x0A, len 16
```

**V2: SET_PARAM body** (CH 0, SQ 0x3D)
```
F0 00 01 0C 25 07 4D 00 3D 00 00 0F 00 02 00 00 00 01 00 00 02 00 04 00 00 00 13 5D 00 1B 39 00 00 00 00 00 F7
raw = 02 00 00 00 01 00 00 00 04 00 00 00 93 5D 1B 39
    → slot 2 (Amp), param 1 (Drive), type 4 (float), f32 = 1.4817e-4
```
Note the packing in group 2: msb `0x02` restores bit 7 on raw byte 5 (`0x93`).

**V3: RESPONSE OK** (D→H, CH 0)
```
F0 00 01 0C 25 07 4D 00 51 00 00 0B 00 01 00 00 00 04 00 00 00 00 00 00 00 00 00 00 F7
raw = 01 00 00 00 04 00 00 00 00 00 00 00   → RESPONSE status 0
```

**V4: PARAM_CHANGED event** (D→H, CH 0, rawLen 24)
```
F0 00 01 0C 25 07 4D 00 52 00 01 07 00 04 00 00 00 10 00 00 00 00 02 00 00 00 01 00 01 00 00 04 00 00 00 13 00 5D 1B 39 00 00 00 00 F7
raw = 04 00 00 00 10 00 00 00 | 02 00 00 00 01 00 00 00 04 00 00 00 93 5D 1B 39
```

**V5: Comp off** (SET_SLOT_MODEL slot 4 → 607, header then body)
```
F0 00 01 0C 25 07 4D 00 31 00 00 07 00 08 00 00 00 08 00 00 00 00 00 00 00 00 00 00 F7
F0 00 01 0C 25 07 4D 00 32 00 00 07 00 04 00 00 00 5F 02 00 00 00 00 00 00 00 00 00 F7
```
Device replies with RESPONSE status 0, then SLOT_MODEL_CHANGED:
```
F0 00 01 0C 25 07 4D 00 47 00 00 0F 00 03 00 00 00 08 00 00 00 00 04 00 00 00 5F 02 00 00 00 00 00 00 00 00 F7
```

**V6: SELECT_PRESET 0 on the librarian channel** (whole record in one message, CH 1)
```
F0 00 01 0C 25 07 4D 01 1A 00 00 0B 00 0E 00 00 00 04 00 00 00 00 00 00 00 00 00 00 F7
```

**V7: GET_PRESET_NAME response** (D→H, CH 1, rawLen 33)
```
F0 00 01 0C 25 07 4D 01 1B 00 02 00 00 01 00 00 00 19 00 00 00 00 00 00 00 00 11 00 00 00 00 50 75 6E 63 68 00 00 65 73 65 74 00 00 00 00 00 00 00 00 00 00 F7
raw = 01 00 00 00 19 00 00 00 | 00 00 00 00 11 00 00 00 "Punch\0\0eset\0…"  → "Punch"
```

**V8: Encoder check.** SET_PARAM Amp Drive = 0.5, CH 0, SQ 0 then 1:
```
F0 00 01 0C 25 07 4D 00 00 00 00 07 00 0A 00 00 00 10 00 00 00 00 00 00 00 00 00 00 F7
F0 00 01 0C 25 07 4D 00 01 00 00 0F 00 02 00 00 00 01 00 00 00 00 04 00 00 00 00 00 00 00 3F 00 00 00 00 00 F7
```

**Codec unit vectors (L2):**
```
pack([])                          → []        (FI frames always carry ≥1 byte)
pack([01 02 03])                  → [00 01 02 03 00 00 00 00]
pack([80])                        → [40 00 00 00 00 00 00 00]
pack([FF FF FF FF FF FF FF])      → [7F 7F 7F 7F 7F 7F 7F 7F]
pack(8 bytes of 0x80)             → [7F 00 00 00 00 00 00 00 40 00 00 00 00 00 00 00]
```

## 12. Open questions (next captures to take)

1. Connect handshake: capture with MIDI Monitor running **before** launching POD Express Edit.
2. Saving, renaming and storing a preset (librarian CH 1), and backup/restore (larger multi-fragment transfers).
3. What slot 1 is, and whether delay models live in slot 7.
4. ~~Writing an int-typed param to learn the wire type.~~ Resolved in 1.1 and 1.2 (§8.4): every non-float param has now been read or written on the wire.
5. Meaning of the PRESET_CHANGED fields `2` and `3`, of the STATE ids 15–18, and of the PING response.
6. Tempo write (probably `0x0C`?) and tap tempo; tuner (`EditBuffer_TunerEnable` / `TunerValue` exist in the app).
7. Whether hardware knob turns emit PARAM_CHANGED (turn a knob on the unit while capturing).
8. Non-zero status codes: send an invalid slot or param on purpose.
9. ~~Null models for Amp, Synth, Drive, Mod/Delay.~~ Resolved in 1.2 (§8.3).
10. ~~Defaults of every model.~~ Resolved in 1.2: every model's defaults were read back (captures 06, 08, 11, 12, 12b, 13c). Option labels for the non-amp selectors (DELUXE Ratio, MUTANT Mode/Range/Drive, Note values, Bit Depth, Sample Rate) still come from the UI pass.

---

## Appendix A: Bass model catalog

Generated from `AssetDefs.plist` (assets whose `compatibleDevices` contains 2424839) and `P38SymbolTable.dat`.
- **id** = symbol index (wire ID).
- **type** is the **wire** type (§8.4): `float`, `int` (0x02) or `bool` (0x03). Where the plist disagrees, the wire wins. Every two-position (0..1) param is `bool`: [C] for the amps, LA COMP `Type`, CHORUS `TempoSync1`/`Mode` and BOOST `Boost`/`Bright` (read back as 0x03 in captures 04 and the live session); [I] for the other `TempoSync1`s and MUTANT `Mode`/`Range`/`Drive`.
- **default** is the device's value after selecting the model, read back on the wire for **every** model (1.1: amps; 1.2: all other blocks) and corrected where the plist is wrong [C].
- **UI** is the app's label. Selectors list their positions in wire order (0, 1, …). `(hidden)` = no control in the app; the param still exists and keeps its default.
- Gate is not in the catalog. Its params, from the wire: `Threshold` 601 (dB, −48 seen), `Decay` 357, `Level` 138.
- Amp params as seen on the wire (some models only): `Boost` 111, `Contour` 112 (bool), `Mid` 18, `MidFreq` 130.

### SYNTH — slot 5 (FX1)

- **NONE** (`NoSynth`): UI-only "none". On the wire, use the null model for the slot (see §8.3).


**OCTAVE**: `MM_BassOctaver_Mono` = **627**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Normal | 551 | float | 0..1 | 1 | Normal |
| Octave | 626 | float | 0..1 | 0.85 | Octave |
| Level | 138 | float | -60..6 | 0 | Level |
| Tone | 198 | float | 0..1 | 0.5 | Tone |

**GROWL**: `MM_Growler_Mono` = **625**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| TempoSync1 | 351 | bool | 0..1 | 0 | SYNC |
| Speed | 431 | float | 0..15 | 0.84 | Speed |
| SyncSelect1 | 352 | int | 1..19 | 6 | Note |
| Freq | 621 | float | 0..1 | 0.39 | Freq |
| Q | 624 | float | 0..1 | 0.84 | Q |
| Pitch | 622 | float | 0..1 | 0 | Pitch |
| Mix | 363 | float | 0..1 | 1 | Mix |
| Level | 138 | float | -60..6 | 0 | Level |

**STRING**: `MM_SynthString_Mono` = **623**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| TempoSync1 | 351 | bool | 0..1 | 1 | SYNC |
| Speed | 431 | float | 0..15 | 0.69 | Speed |
| SyncSelect1 | 352 | int | 1..19 | 6 | Note |
| Freq | 621 | float | 0..1 | 0.89 | Freq |
| Attack | 137 | float | 0..1 | 1 | Attack |
| Pitch | 622 | float | 0..1 | 0 | Pitch |
| Mix | 363 | float | 0..1 | 1 | Mix |
| Level | 138 | float | -60..6 | 0 | Level |

**MUTANT**: `MM_Mutant_Mono` = **620**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Mode | 440 | int | 0..2 | 1 | Mode |
| Peak | 616 | float | 0..1 | 0.8 | Peak |
| Gain | 99 | float | 0..1 | 0.15 | Gain |
| Range | 617 | bool | 0..1 | 0 | Range |
| Drive | 1 | bool | 0..1 | 1 | Drive |
| Mix | 363 | float | 0..1 | 1 | Mix |
| Level | 138 | float | -60..6 | 1 | Level |

### COMP — slot 4 (FX0)

- **NONE** (`NoCompressor`): UI-only "none". On the wire, use the null model for the slot (see §8.3).


**OPTICAL**: `MM_AmpegOctoComp_Mono` = **650**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Compression | 649 | float | 0..1 | 0.5 | Compress |
| Release | 635 | float | 0..1 | 0.25 | Release |
| Blend | 139 | float | 0..1 | 1 | Mix |
| Level | 138 | float | 0..1 | 0.65 | Level |

**LA COMP**: `MM_LAStudioComp_Mono` = **648**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| PeakReduction | 639 | float | 0..1 | 0.78 | Peak Reduc. |
| Gain | 99 | float | 0..1 | 0.62 | Gain |
| Type | 642 | bool | 0..1 | 0 | Type (Compress / Limit) |
| Emphasis | 646 | float | 0..1 | 0.09 | (hidden) |
| Mix | 363 | float | 0..1 | 1 | (hidden) |
| Level | 138 | float | -120..12 | 0 | (hidden) |

**DELUXE**: `MM_DeluxeComp_Mono` = **638**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Threshold | 601 | float | -60..0 | -37.1 | Threshold |
| Ratio | 628 | int | 0..5 | 3 | Ratio |
| Attack | 137 | float | 0..0.2 | 0.038 | Attack |
| Release | 635 | float | 0.05..2.5 | 0.2 | Release |
| Mix | 363 | float | 0..1 | 1 | Mix |
| Level | 138 | float | -60..36 | 7 | Level |
| Knee | 637 | float | 0..20 | 6 | Knee |

**LIMITER**: `MM_RochesterComp_Mono` = **655**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Gain | 99 | float | -15..15 | 3 | Gain |
| Threshold | 601 | float | -40..22 | -24 | Threshold |
| Ratio | 628 | float | 1..40 | 10 | Ratio |
| Attack | 137 | float | 0..0.01999999955296516 | 0.01 | Attack |
| Release | 635 | float | 0.1000000014901161..3 | 0.1 | Release |
| Level | 138 | float | -20..20 | 10 | Level |
| Knee | 637 | float | 0..20 | 0.44 | Knee |
| Mix | 363 | float | 0..1 | 1 | Mix |

### REVERB — slot —

- **NONE** (`NoReverb`): UI-only "none". On the wire, use the null model for the slot (see §8.3).


### MOD — slot 7 (FX3)

- **NONE** (`NoModulation`): UI-only "none". On the wire, use the null model for the slot (see §8.3).


**CHORUS**: `MM_PlastiChorus_Stereo` = **442**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| TempoSync1 | 351 | bool | 0..1 | 1 | SYNC |
| Rate | 428 | float | 0..1 | 0.1 | Rate |
| SyncSelect1 | 352 | int | 1..19 | 3 | Note |
| Depth | 71 | float | 0..1 | 0.45 | Depth |
| Mode | 440 | bool | 0..1 | 0 | Mode |
| Tone | 198 | float | 0..1 | 0.75 | Tone |
| Mix | 363 | float | 0..1 | 0.5 | Mix |
| Level | 138 | float | -60..6 | 0 | Level |
| Headroom | 415 | float | -12..12 | 0 | Headroom |
| Spread | 384 | float | 0..1 | 1 | Spread |

**FLANGER**: `MM_GrayFlanger_Stereo` = **439**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| TempoSync1 | 351 | bool | 0..1 | 1 | SYNC |
| Rate | 428 | float | 0..1 | 0.16 | Rate |
| SyncSelect1 | 352 | int | 1..19 | 3 | Note |
| Width | 436 | float | 0..1 | 0.78 | Width |
| Manual | 437 | float | 0..1 | 0.77 | Manual |
| Regen | 438 | float | 0..1 | 0.56 | Regen |
| Spread | 384 | float | 0..1 | 0.125 | Spread |
| Mix | 363 | float | 0..1 | 0.5 | Mix |
| Level | 138 | float | -60..6 | 0 | Level |
| Headroom | 415 | float | -12..12 | 0 | Headroom |

**PHASER**: `MM_ScriptModPhaser_Stereo` = **435**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| TempoSync1 | 351 | bool | 0..1 | 1 | SYNC |
| Rate | 428 | float | 0..1 | 0.19 | Rate |
| SyncSelect1 | 352 | int | 1..19 | 6 | Note |
| Spread | 384 | float | 0..1 | 0 | Spread |
| Mix | 363 | float | 0..1 | 0.5 | Mix |
| Level | 138 | float | -60..6 | 1 | Level |

### DIST — slot 6 (FX2)

- **NONE** (`NoDistortion`): UI-only "none". On the wire, use the null model for the slot (see §8.3).


**BOOST**: `MM_KinkyBoost_Mono` = **609**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.55 | Drive |
| Boost | 111 | bool | 0..1 | 0 | Boost |
| Bright | 118 | bool | 0..1 | 0 | Bright |

**OVERDRIVE**: `MM_Minotaur_Mono` = **598**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Gain | 99 | float | 0..1 | 0.42 | Gain |
| Tone | 198 | float | 0..1 | 0.53 | Tone |
| Level | 138 | float | 0..1 | 0.6 | Level |

**DISTORT**: `MM_ZeroAmpBassDI_Mono` = **608**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.65 | Drive |
| Bass | 17 | float | 0..1 | 0.59 | Bass |
| Treble | 19 | float | 0..1 | 0.3 | Treble |
| Presence | 20 | float | 0..1 | 0.5 | Presence |
| Blend | 139 | float | 0..1 | 0.4 | Blend |
| Level | 138 | float | 0..1 | 0.48 | Level |

**FUZZ**: `MM_Bighorn_Mono` = **587**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Sustain | 586 | float | 0..1 | 0.5 | Sustain |
| Tone | 198 | float | 0..1 | 0.5 | Tone |
| Level | 138 | float | 0..1 | 0.5 | Level |

### DELAY — slot 7 (FX3)?


**DELAY**: `MM_VintageDigitalDelay_Stereo` = **473**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| TempoSync1 | 351 | bool | 0..1 | 1 | SYNC |
| Time | 377 | float | 0..4 | 0.5 | Time |
| SyncSelect1 | 352 | int | 1..19 | 6 | Note |
| Feedback | 381 | float | 0..1 | 0.45 | Feedback |
| BitDepth | 443 | int | 0..7 | 4 | Bit Depth |
| SampleRate | 454 | int | 0..7 | 3 | Sample Rate |
| Mix | 363 | float | 0..1 | 0.45 | Mix |
| Level | 138 | float | -60..6 | 0 | Level |
| Rate | 428 | float | 0.1000000014901161..8 | 0.2 | Rate |
| Depth | 71 | float | 0..1 | 0.2 | Depth |
| Scale | 414 | float | 0..1 | 0.75 | Scale |
| Headroom | 415 | float | -12..12 | 0 | Headroom |

**LOOPER**: `P38_Looper_OneSwitch_Stereo` = **474**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Playback | 475 | float | -60..0 | 0 | Playback |
| Overdub | 477 | float | -60..0 | 0 | Overdub |
| lowCut | 479 | float | 19.89999961853027..500 | 20 | Low Cut |
| highCut | 480 | float | 500..20100.0 | 20000 | High Cut |

### CAB — slot 3

- **NONE** (`NoCab`): UI-only "none". On the wire: `HD2_AppNullModelMono` = **82** (§8.3) [C].


**1x15 Ampeg B15**: `HD2_CabMicIr_1x15AmpegB15` = **310**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

**8x10 SVT AV**: `HD2_CabMicIr_8x10SVTAV` = **318**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

**2x15 US Dripman**: `HD2_CabMicIr_2x15USDripman` = **320**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

**4x10 Ampeg Pro**: `HD2_CabMicIr_4x10AmpegPro` = **313**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

**4x10 Garden**: `HD2_CabMicIr_4x10Garden` = **316**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

**1x12 Epicenter**: `HD2_CabMicIr_1x12Epicenter` = **297**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

**6x10 Cali Power**: `HD2_CabMicIr_6x10CaliPower` = **323**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| LowCut | 278 | float | 19.89999961853027..500 | 19.9 | Low Cut |
| HighCut | 281 | float | 500..20100 | 20100 | High Cut |
| Level | 138 | float | -60..6 | 0 | Level |

### AMP — slot 2

- **NONE** (`NoAmp`): UI-only "none". On the wire, use the null model for the slot (see §8.3).


**ROUND**: `HD2_AmpTucknGo` = **124**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.45 | Drive |
| Bass | 17 | float | 0..1 | 0.65 | Bass |
| LowMid | 110 | float | 0..1 | 0.5 | Low Mid |
| HighMid | 90 | float | 0..1 | 0.5 | High Mid |
| Treble | 19 | float | 0..1 | 0.7 | Treble |
| ChVol | 23 | float | 0..1 | 1 | Ch Vol |
| Master | 26 | float | 0..1 | 1 | Master |
| Sag | 27 | float | 0..1 | 0.5 | Sag |
| Hum | 28 | float | 0..1 | 0.5 | Hum |
| Ripple | 29 | float | 0..1 | 0.5 | Ripple |
| Bias | 30 | float | 0..1 | 0.66 | Bias |
| BiasX | 31 | float | 0..1 | 0.5 | Bias X |

**GRIT**: `P38_AmpSVBeastNrm` = **128**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.53 | Drive |
| Bass | 17 | float | 0..1 | 0.52 | Bass |
| Mid | 18 | float | 0..1 | 0.67 | Mid |
| MidFreq | 130 | int | 0..2 | 1 | Mid Freq (220 Hz / 800 Hz / 3000 Hz) |
| Treble | 19 | float | 0..1 | 0.68 | Treble |
| ChVol | 23 | float | 0..1 | 0.8 | Ch Vol |
| Master | 26 | float | 0..1 | 0.9 | Master |
| Sag | 27 | float | 0..1 | 0.5 | Sag |
| Hum | 28 | float | 0..1 | 0.33 | Hum |
| Ripple | 29 | float | 0..1 | 0.375 | Ripple |
| Bias | 30 | float | 0..1 | 0.5 | Bias |
| BiasX | 31 | float | 0..1 | 0.5 | Bias X |

**VINTAGE**: `HD2_AmpUSDripmanNorm` = **114**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Norm Drive | 117 | float | 0..1 | 0.3 | Drive |
| Bass | 17 | float | 0..1 | 0.5 | Bass |
| Mid | 18 | float | 0..1 | 0.68 | Mid |
| Treble | 19 | float | 0..1 | 0.5 | Treble |
| Bright | 118 | bool | 0..1 | 1 | Bright (Off / On) |
| ChVol | 23 | float | 0..1 | 0.7 | Ch Vol |
| Master | 26 | float | 0..1 | 1 | Master |
| Sag | 27 | float | 0..1 | 0.5 | Sag |
| Hum | 28 | float | 0..1 | 0.5 | Hum |
| Ripple | 29 | float | 0..1 | 0.5 | Ripple |
| Bias | 30 | float | 0..1 | 0.5 | Bias |
| BiasX | 31 | float | 0..1 | 0.5 | Bias X |

**PUNCH**: `HD2_AmpGCougar800` = **105**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.26 | Drive |
| Bass | 17 | float | 0..1 | 0.65 | Bass |
| LowMid | 110 | float | 0..1 | 0.25 | Low Mid |
| HighMid | 90 | float | 0..1 | 0.7 | High Mid |
| Treble | 19 | float | 0..1 | 0.6 | Treble |
| ChVol | 23 | float | 0..1 | 0.88 | Ch Vol |
| Master | 26 | float | 0..1 | 1 | Master |
| Boost | 111 | float | 0..1 | 0.47 | Boost |
| Contour | 112 | bool | 0..1 | 1 | Contour (Off / On) |

**MODERN**: `P38_AmpObsidian7000` = **135**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.65 | Drive Gain |
| Level | 138 | float | 0..1 | 0.6 | Drive Level |
| Grunt | 136 | int | 0..2 | 1 | Grunt (Cut / Flat / Boost) |
| Attack | 137 | int | 0..2 | 1 | Attack (Cut / Flat / Boost) |
| Blend | 139 | float | 0..1 | 0.6 | Drive Blend |
| Bass | 17 | float | -20..20 | 5 | Bass (dB) |
| LoMidFreq | 153 | int | 0..2 | 1 | Lo Mid Freq (250 Hz / 500 Hz / 1 kHz) |
| LoMid | 159 | float | -15..15 | -3 | Lo Mid (dB) |
| HiMidFreq | 161 | int | 0..2 | 1 | Hi Mid Freq (750 Hz / 1.5 kHz / 3 kHz) |
| HiMid | 85 | float | -15..15 | 3 | Hi Mid (dB) |
| Treble | 19 | float | -20..20 | 4 | Treble (dB) |
| Distortion | 168 | bool | 0..1 | 1 | (hidden) |
| Master | 26 | float | 0..1 | 0.5 | Master |
| ChVol | 23 | float | 0..1 | 0.8 | Ch Vol |

**STUDIO**: `HD2_AmpAguaSledge` = **98**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Gain | 99 | float | 0..1 | 0.32 | Gain |
| Drive | 1 | float | 0..1 | 0 | Drive |
| Bass | 17 | float | 0..1 | 0.5 | Bass |
| Mid | 18 | float | 0..1 | 0.5 | Mid |
| Treble | 19 | float | 0..1 | 0.5 | Treble |
| Ch Vol | 25 | float | 0..1 | 1 | Ch Vol |
| Master | 26 | float | 0..1 | 0.5 | Master |
| Mid Freq | 103 | float | 0..1 | 0.5 | Mid Freq |

**DEEP**: `HD2_AmpCaliBass` = **83**

| param | id | type | engine min..max | default | UI |
|---|---|---|---|---|---|
| Drive | 1 | float | 0..1 | 0.29 | Drive |
| Bass | 17 | float | 0..1 | 0.64 | Bass |
| Mid | 18 | float | 0..1 | 0.56 | Mid |
| HighMid | 90 | float | 0..1 | 0.75 | High Mid |
| Treble | 19 | float | 0..1 | 0.86 | Treble |
| ChVol | 23 | float | 0..1 | 0.8 | Ch Vol |
| Master | 26 | float | 0..1 | 0.6 | Master |
| Sag | 27 | float | 0..1 | 0.3 | Sag |
| Voice | 61 | int | 0..4 | 3 | Voice (1 / 2 / 3 / 4 / 5) |
---

## Appendix B: Change log

- **1.2 (2026-11-29)**: captures 11, 12, 12b, 13a–c.
  - §8.3: every slot's null model is confirmed. **The Amp uses `HD2_AppNullModelMono` (82)**, the same as the Cab; Synth and Drive use 607; Mod/Delay uses 349.
  - §8.4: every non-float param seen on the wire. MUTANT `Mode` is an `int` 0..2 (the plist says bool). `SyncSelect1` is 1..19 on GROWL and STRING too (the plist says 0..18).
  - Appendix A defaults corrected from read-back:
    - LA COMP `PeakReduction` 0.78; LIMITER `Attack` 0.01
    - MUTANT `Range` 0, `Level` 1
    - CHORUS `SyncSelect1` 3, `Rate` 0.1, `Level` 0
    - FLANGER `SyncSelect1` 3, `Rate` 0.16, `Level` 0
    - PHASER `SyncSelect1` 6, `Rate` 0.19, `Spread` 0, `Mix` 0.5
    - LOOPER `lowCut` 20, `highCut` 20000
  - Models whose defaults match the plist: ROUND, GRIT, VINTAGE, PUNCH, STUDIO, OPTICAL, DELUXE, OCTAVE, GROWL, STRING, all four Drive models, DELAY. The Gate was not re-read.
  - DEEP has no Mid Freq control (human, UI); its 9 params are complete.

- **1.1 (2026-11-28)**: UI pass over the amps and captures 06, 07, 08 and 10.
  - §8.3: null models are per slot. Cab NONE is `HD2_AppNullModelMono` (82), not 607. The Gate cannot be turned off.
  - §8.4: the int wire type is resolved. Selectors are `int` (0x02), two-position controls are `bool` (0x03). Appendix A `type` is now the wire type.
  - Appendix A: GRIT `MidFreq`, MODERN `Grunt` and `Attack` are 0..2, not 0..1. `Bright`, `Contour` and LA COMP `Type` are `bool`. MODERN gains the hidden param `Distortion` (168, bool, default 1), which is not in the plist. Amp defaults corrected from read-back: MODERN `Drive` 0.65, `Blend` 0.6, `Bass` 5, `HiMidFreq` 1, `HiMid` 3; DEEP `HighMid` 0.75, `Voice` 3; LA COMP `Type` 0. GRIT, VINTAGE, PUNCH and STUDIO match the plist exactly. UI column gained selector positions and `(hidden)`.
  - Supersedes the 1.0 note on int params with invalid defaults.
  - 2026-11-29 (still 1.1, before release): every two-position non-amp param is `bool`, not `int`. CHORUS `TempoSync1`/`Mode` and BOOST `Boost`/`Bright` are [C]: they read back as 0x03 in captures 04 and the live session, which the first 1.1 table contradicted. The other `TempoSync1`s and MUTANT `Mode`/`Range`/`Drive` are [I] by the §8.4 rule. §12 item 4 is narrowed to those.

- 1.0 (2026-11-28): initial definition from static analysis of POD Express Edit 1.20 and five captures (drive sweep, comp off, amp changes, preset switching, live session).
- 1.0 notes (2026-11-28, plan 0002b): findings from deriving `catalog/models.json` out of `AssetDefs.plist` and `P38SymbolTable.dat`. No definition is changed and the version stays 1.0. They will be folded into §8.1 / Appendix A in a later spec revision.
  - §8.1 [C]: the header's second u32, documented as `poolSize`, equals the **total file length** (16383 for 720 entries), not the pool size. Readers do not need it: the names are at `8 + 12·count + offset`.
  - Appendix A [C]: the Gate **is** in `AssetDefs.plist` (`MM_GateNoiseGateMono`, `GATE` category), but with no `compatibleDevices`, and with friendlyName "PV Panama", copied from another asset. Its params match the wire: `Threshold` −96..0, default −48; `Decay` 0.01..1, default 0.5; `Level` −60..6, default 0.55.
  - Appendix A [C]: the "Amp params as seen on the wire" are per-model plist params, not wire-only. `Boost` and `Contour` are on PUNCH; `Mid` and `MidFreq` are on GRIT (plus `Mid` on VINTAGE, STUDIO and DEEP). In `04_presets_switching`, the app reads exactly each model's plist param list.
  - Appendix A [C]: three int params have defaults that are not valid ints: LA COMP `Type` 0.25, DEEP `Voice` 0.3, and MODERN `HiMidFreq` −3, which is outside 0..2. On the wire these params read back as in-range integers. The preset schema rounds and clamps the defaults to 0.
  - [?]: the app's `default_preset_bass.json` carries params that are in neither the plist nor the captures: Cab `Mic`, `Position`, `Distance` and `Angle`, and OPTICAL comp `Mix`. Whether the device accepts them is unknown.
