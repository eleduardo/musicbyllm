# KatanaBass110ProtocolDefinition

**Spec version** 1.0 · 2026-11-28
**Device** Boss Katana-Bass 110 (identity model code `00`; Katana-Bass 210 = `01`, same map)
**Purpose** A transport-agnostic, language-agnostic definition of the USB-MIDI protocol. It is written so that it can be loaded as context to implement clients ("targets") layer by layer.

**Provenance**
- BOSS TONE STUDIO for KATANA BASS (macOS), from the JavaScript in its Resources folder:
  - `config/address_map.js`
  - `config/product_setting.js`
  - `businesslogic/address_const.js`
  - `common/midi_controller.js`
  - `common/parameter.js`
  - `businesslogic/midi_connect_controller.js`
  - `businesslogic/patch_controller.js`
  - `utilities/converter.js`
- `export/item.json` (UI control → parameter ID) and `export/layout.div` (labels, enum lists).
- Captures in `musicbyllm/messages/katana/bass110/`:
  - two MIDI Monitor `.mmon` files (`clearevent`, `cleareventtwo`)
  - ten annotated hex text files (`resetevent1/2`, `setEQ`, `setamp*`, `setcompressorcommands`, `setdrivecommands`, `setfx1commands`)

Reference implementation: `katana.py`. Machine-readable catalog: `addresses.json`.

> **Erratum for `pedal/features/katanabass110.md`:** the Roland checksum is **additive** (`(128 − sum % 128) % 128`), **not XOR**. Every one of the ~600 frames in the captures checks out with the additive rule. `pedal/src/katana_bass/protocol.py` already does this correctly.

---

## 0. Conventions

- **Confidence tags:**
  - **[C]** confirmed on the wire (in the captures)
  - **[S]** confirmed in the BTS app source, not yet seen on the wire
  - **[I]** inferred, likely but unproven
  - **[?]** unknown
- **Hex** is written `0x12` or as space-separated bytes `F0 41 00`. A 4-byte address is written `60 00 01 00` or `60000100`; both forms mean the same 4 wire bytes.
- **Directions:** `H→D` = host (computer / Pi / app) to device (amp). `D→H` = device to host.
- **Requirement words:** MUST / SHOULD / MAY as in RFC 2119.

## 1. Layer model

```
 L5  Session        handshake, pacing, chunked reads, patch select/write/clear     §8, §9
 L4  Semantics      named params, value offset, enums, panel-knob macros           §7
 L3  Address space  4-byte 7-bit addresses, block map, temp vs user patches        §6
 L2  Codec          DT1 / RQ1 bodies + Roland checksum                             §5
 L1  Frame          Roland SysEx envelope F0 41 dev 00 00 00 00 13 … F7            §4
 L0  Transport      USB-MIDI class-compliant port; SysEx in/out                    §3
```

Each layer only depends on the one below. §10 gives the interface for each layer, and §11 gives the test vectors.

Compared with the POD Express spec, this protocol is much simpler. There is no 7-bit packing, no fragmentation and no record stream: every value is already a 7-bit byte at a fixed address. The hard part is the **address catalog** (§6, Appendix A) and the **side effects** of a few writes (§7.3).

## 2. Device identity

| Item | Value | Tag |
|---|---|---|
| Manufacturer | Roland `0x41` | [C] |
| Device ID (`dev`) | `0x00` default; BTS reads it from the identity reply byte 2 | [C] (00 in every capture) |
| Model ID | 5 bytes `00 00 00 00 13` | [C] |
| Identity request | `F0 7E 7F 06 01 F7` (universal) | [S] |
| Identity reply match | `F0 7E dev 06 02 41 13 04 …`. BTS compares bytes 0–1 and 3–7, then reads the model code at **byte 10**: `00` = Bass 110, `01` = Bass 210. Any other code is rejected as the wrong device. | [S] |
| Editor communication level | `1` (read at `7F 00 00 00`) | [S] |
| USB port name | contains `KATANA` (macOS shows "KATANA BASS") | [C] repo `midi.py` |

## 3. L0: Transport

- USB-MIDI class compliant. No driver is needed on macOS or Linux; on the Pi Zero 2W, ALSA exposes it as a raw MIDI / sequencer port. [C]
- Only System Exclusive is used. Clock (`F8`) and active sensing (`FE`) MUST be ignored. [S]
- A SysEx message MAY arrive split across several USB-MIDI packets / rtmidi callbacks. The host MUST accumulate bytes from `F0` up to `F7`. [S]
- **Pacing [S]:** BTS sends at most one frame per tick. After a frame of `n` bytes it waits `n / 3125 s + 20 ms` (DIN-MIDI wire time plus `ProductSetting.interval`). A host SHOULD do the same. Bursts without pacing are untested.

## 4. L1: Frame

```
F0 41 dev 00 00 00 00 13 cmd  body…  cs F7
│  │  │   └── model ID ─┘ │    │      │
│  │  │                  │    │      └ checksum over body (§5.3)
│  │  │                  │    └ address (4) + data (n) | address (4) + size (4)
│  │  │                  └ 0x12 DT1 (data set) | 0x11 RQ1 (data request)
│  │  └ device ID (0x00)
│  └ Roland
└ SysEx start
```

- Every byte between `F0` and `F7` is 7-bit (≤ `0x7F`). [C]
- BTS accepts an incoming header with `dev = 7F` (broadcast) as well as its own `dev`. [S]
- The maximum frame BTS emits or requests is 128 data bytes (`SYSEX_MAXLEN`). [S] The largest frame seen on the wire is a DT1 carrying 128 data bytes, which is 143 bytes in total. [C]

## 5. L2: Codec

### 5.1 DT1 — data set (`cmd 0x12`) [C]

`body = addr[4] + data[n]`. This writes `n` consecutive bytes starting at `addr`, with addresses advancing in base 128 (§6.1).

- Sent H→D to change parameters.
- Sent D→H as the **reply to RQ1** and as **notifications** (§7.3, §8.4).

### 5.2 RQ1 — data request (`cmd 0x11`) [C]

`body = addr[4] + size[4]`. `size` uses the same four 7-bit digits as an address (for example 128 = `00 00 01 00`). The device answers with a DT1 at the **same address**, carrying `size` bytes.

### 5.3 Checksum [C]

```
cs = (128 - (sum(body) % 128)) % 128        # body = everything after cmd, before cs
```

Check: `7F 01 01 13 01` sums to 0x95 = 149; 149 % 128 = 21; 128 − 21 = 107 = `0x6B`, which matches V1.

A receiver SHOULD verify the checksum. The amp drops frames with a bad checksum. [I] (The device never NAKs.)

## 6. L3: Address space

### 6.1 Address arithmetic [S][C]

An address is four 7-bit digits, so its linear value is `a3·2²¹ + a2·2¹⁴ + a1·2⁷ + a0`. BTS calls the conversions `nibble()` (wire → linear) and `_7bitize()` (linear → wire).

- Offsets within a block MUST be added in linear space: `60 00 00 7F + 1 = 60 00 01 00`. [C] (consecutive patch reads)
- The same encoding is used for RQ1 `size`.

### 6.2 Top-level map [S]

| Base | Block | Notes |
|---|---|---|
| `00 00 00 00` | System | 41 bytes, global settings (USB audio, line out, power amp in …) [C read] |
| `00 01 00 00` | System Info / `CURRENT_PATCH_NUMBER` | 2 bytes: `00 nn` (§8.3) |
| `00 02 00 00` | System MIDI | 23 bytes [C read] |
| `10 00 00 00` … `10 06 00 00` | UserPatch(1..7) | stored patches, each laid out like Temporary |
| `60 00 00 00` | **Temporary** | the live edit buffer, i.e. what you hear |
| `7F 00 00 00` … | Command space | not memory. Writes trigger actions (§8). |

### 6.3 Patch layout (offsets from the patch base) [S][C]

| Offset | Size | Block | Content |
|---|---|---|---|
| `00 00` | 16 | PatchName | ASCII, space padded [C] |
| `00 10` | 10 | Led | LED colors (UI only) |
| `00 20` | 12 | Knob | panel knob positions: comp, drive, type, gain, volume, dry level, bass, low-mid, high-mid, treble, fx1, fx2 [C] |
| `00 30` | 16 | SelColorSw | on/off switch and G/R/Y bank select for each effect section, plus pad, shape, tweeter [C] |
| `00 40` | 3 | PedalFunction | expression pedal assignments |
| `00 50` / `00 60` / `00 70` | 12 each | CompLimiter(1/2/3) | Green / Red / Yellow comp-limiter variations [C] |
| `01 00` / `01 08` / `01 10` | 6 each | Drive(1/2/3) | G/R/Y drive variations [C] |
| `01 18` / `01 20` / `01 28` | 6 each | Blend(1/2/3) | dry/wet blend filters |
| `01 30` / `01 31` / `01 32` | 1 each | Fx1(1/2/3) | FX1 effect type per G/R/Y [C] |
| `01 38` / `01 40` / `01 48` | 4 each | Fx2(1/2/3) | FX2 mode (FX / DELAY / REVERB) and the type for each mode |
| `01 50`–`01 52` | 1 each | LowMid(1/2/3) | low-mid EQ frequency index [C] |
| `01 53`–`01 55` | 1 each | HighMid(1/2/3) | high-mid EQ frequency index [C] |
| `01 60` | 2 | Chain | signal-chain pattern [C] |
| `01 70` | 12 | PedalFxDetail | pedal wah / pedal bend |
| `02 00` | 182 | FxDetail(1) | parameters for **every** FX type, FX1 instance [C read in 128 + 54] |
| `04 00` | 182 | FxDetail(2) | same layout, FX2 instance |
| `06 00` | 24 | DelayDetail | delay (2-byte times) |
| `06 20` | 9 | ReverbDetail | |
| `06 30` | 3 | NsDetail | noise suppressor |
| `06 34` | 1 | SendReturn | |
| `06 40` | 2 | Master | harmonist key etc. |

The whole patch is 567 meaningful bytes across 35 blocks. Every row, with its range, offset, default and enum labels, is in Appendix A and `addresses.json`.

### 6.4 G / R / Y variations [C]

Each effect section (comp-limiter, drive, blend, fx1, fx2, EQ freqs) holds **three complete variations**: Green, Red and Yellow, stored as blocks (1), (2) and (3). `SelColorSw` chooses which one is active. A host that edits "the drive" MUST either:

1. read `SelColorSw.drive-select-watcher` (`60 00 00 33`) and write into the matching `Drive(n)` block, **or**
2. write the variation it wants **and** set the selector to it.

Writes to an inactive variation are stored but have no audible effect until that variation is selected. [I]

## 7. L4: Semantics

### 7.1 Value encoding [S][C]

| BTS size | Wire | Decode |
|---|---|---|
| `INTEGER1x1..1x7` | 1 byte | `value = byte − ofs` |
| `INTEGER2x7` | 2 bytes, MSB first, 7 bits each | `value = (b0 << 7 | b1) − ofs` (for example delay time 400 = `03 10`) |
| `INTEGER2x4` / `4x4` | nibble-split | not used by the Bass map |
| `PADDING\|n` | n bytes | reserved, write the init value |

- `ofs` centers signed ranges. For example, tone −50..50 has `ofs = 50`, so 0 is sent as `0x32`. [S] Captures: `drive-tone = 10` is sent as `0x3C` [C].
- Enumerations index the label lists in Appendix A (drive types, FX types, comp types …). [S][C for drive type, FX1 type, EQ freq, amp type].
- EQ frequencies (LowMid, HighMid): index 0..27 into the ISO 1/3-octave series 20 Hz … 10 kHz. Defaults are low-mid 11 = 250 Hz and high-mid 16 = 800 Hz. [C]

### 7.2 Writes are fire-and-forget [C]

Ordinary DT1 writes get **no reply**. You can see this in `cleareventtwo`, where `60 00 00 35` / `36` / `01 60` writes produce nothing back. To confirm a write, a host MAY RQ1 the same address afterwards.

### 7.3 Panel-knob commands are macros [C]

Addresses `7F 01 01 10`–`1B` (`PanelKnob.*`) act like turning the physical knob. They are **not** memory, and they cause the **amp itself** to write and announce other parameters:

| Write | Amp-side effect, sent D→H as a DT1 | Evidence |
|---|---|---|
| `PanelKnob.COMP = v` | if v = 0, the comp switch turns off. Otherwise comp-limiter-sw = 1, and the active variation's macro target (Green COMP mode: `comp-sustain`; Red/Yellow LIMITER mode: `limiter-ratio`) is set from the knob curve. | `cleareventtwo` 5–22, `setcompressorcommands` |
| `PanelKnob.TYPE = 0/1/2` | amp type VINTAGE/FLAT/MODERN; the amp re-announces `SelColorSw.panel-effects-tweeter` (`60 00 00 3B`) | `setamptype`, `cleareventtwo` 0–1 |
| `PanelKnob.GAIN/VOLUME/BASS/LOWMID/HIGHMID/TREBLE` | stored to `Knob.*` (`60 00 00 23…29`); no announcement seen | `setampgain`, `setEQ` |

The knob scale for COMP, DRIVE, DRYLEVEL, FX1 and FX2 is **0 = OFF, 1..101 = ON at level 0..100**. The annotated captures say "knob to 0" and send `01`. [C] For GAIN, VOLUME and EQ the scale is 0..100. [C]

The knob curve (knob → sustain) from `cleareventtwo`:

| knob | 24 | 27 | 30 | 32 | 35 | 38 | 40 | 43 | 46 |
|---|---|---|---|---|---|---|---|---|---|
| sustain | 38 | 41 | 43 | 45 | 47 | 50 | 51 | 54 | 56 |

From `setcompressorcommands`, knob 2 → 21, 11 → 28, 51 → 60 and 76 → 80. The curve is non-linear and is computed in the amp. **A host that wants exact values SHOULD write the detail parameters directly** (`CompLimiter(n).*`, `Drive(n).*`), and use `PanelKnob.*` only to emulate the panel.

### 7.4 Unsolicited notifications [C][S]

The device sends DT1 D→H on its own when:

- a panel macro fires (§7.3)
- the user changes the patch on the amp (`00 01 00 00 = 00 nn`, `CURRENT_PATCH_NUMBER`) [S]
- `PATCH_WRITE` completes (an echo of `7F 00 01 04`) [S]

BTS reacts to a patch change by re-reading the whole Temporary patch. A host SHOULD do the same.

**Physical knob turns:** whether the amp reports these is unconfirmed [?]. BTS has a cyclic re-read, which suggests that it does not.

## 8. L5: Commands and session

### 8.1 Handshake (BTS `startCommunication`) [S]

```
H→D  F0 7E 7F 06 01 F7                          identity request
D→H  F0 7E dev 06 02 41 13 04 … mc …  F7          check mc (byte 10) ∈ {00,01}; remember dev
H→D  RQ1 7F 00 00 00 size 1                     EDITOR_COMMUNICATION_LEVEL
D→H  DT1 7F 00 00 00 = 01                       MUST equal 1, otherwise there is a version mismatch
H→D  DT1 7F 00 00 01 = 00                       EDITOR_COMMUNICATION_MODE := 0
H→D  RQ1 7F 00 00 01 size 1
D→H  DT1 7F 00 00 01 = 00                       1 means another editor (phone app) holds the amp, so abort
H→D  DT1 7F 00 00 01 = 01                       claim editor mode
H→D  RQ1 7F 00 00 03 size 1                     EDITOR_COMMUNICATION_REVISION (informational)
H→D  RQ1 patch names, then a full Temporary read (§8.2)
```

On disconnect BTS writes `7F 00 00 01 = 00`. [S]

**The handshake is optional for parameter writes.** The repo's existing CLI and the annotated captures write DT1 directly without it, and the amp obeys. [C] Claiming editor mode is still RECOMMENDED for a long-running daemon (the Pi pedalboard), so that the BTS phone app sees the amp as busy.

### 8.2 Reading a patch [C]

BTS reads one RQ1 per block (§6.3), in address order. It splits any block larger than 128 bytes into chunks of 128 (FxDetail = 128 + 54). Each RQ1 is answered by exactly one DT1 at the same address. [C] `clearevent` reads the whole Temporary patch (37 RQ1s) in about 1.2 s with BTS pacing.

### 8.3 Patch commands [S] unless noted

| Command | Frame | Effect |
|---|---|---|
| PATCH_SELECT | DT1 `7F 00 01 00` = `00 nn` | load stored patch nn into Temporary |
| CURRENT_PATCH_NUMBER | DT1/RQ1 `00 01 00 00`, 2 bytes `00 nn` | read the current patch; also sent unsolicited |
| PATCH_WRITE | DT1 `7F 00 01 04` = `00 nn` | store Temporary into UserPatch nn; the device echoes on completion |
| PATCH_TEMP_CLEAR | DT1 `7F 01 00 03` = `00` | reset Temporary to factory defaults; **the device echoes it** [C] |
| Patch name | DT1 `60 00 00 00` + 16 ASCII | rename Temporary (BTS strips non-ASCII) [C read] |
| DELAY_TAP | DT1 `7F 01 01 09` | tap tempo |
| POWER_AMP_IN | RQ1/DT1 `7F 01 02 02` | power-amp-in mode |

Patch numbers `nn` [S]: **0 = PANEL, 1–3 = CH A1–A3, 4–6 = CH B1–B3**. These match UserPatch(1..7) at `10 00` … `10 06`. [I]

### 8.4 Factory reset of the edit buffer [C]

`resetevent1/2` and `clearevent` are the same sequence: `PATCH_TEMP_CLEAR` → echo → a full block-by-block read of Temporary. The repo's `reset.py` defaults come from that read, and Appendix A's `init` column agrees with it.

## 9. Session behavior (recommendations for targets)

1. Open the first port whose name contains `KATANA` (case-insensitive).
2. (Optional) Run the handshake in §8.1.
3. To apply a generated preset:
   1. `PATCH_TEMP_CLEAR` and wait for its echo (this gives you a known baseline).
   2. Write the `SelColorSw` selectors.
   3. Write the detail blocks. A multi-byte DT1 per block is fine; contiguous ranges cut down frames.
   4. Write the `Knob` block last.
   5. Name the patch.
   6. Optionally `PATCH_WRITE nn`.
4. Pace writes as in §3. RQ1 timeouts: BTS uses 15 s, but replies arrive within milliseconds, so 1–2 s is plenty.
5. Treat any unsolicited `CURRENT_PATCH_NUMBER` as "state changed under me" and re-read.

## 10. Layer interfaces (language-neutral)

```
L0  Transport
    open(port_match) ; send(bytes) ; on_receive(callback(bytes))      # complete F0…F7 frames
L1  Frame
    build(cmd, body) -> frame ; split(frame) -> (dev, cmd, body, cs) | not-roland
L2  Codec
    checksum(body) -> u7
    dt1(addr:u28wire, data:u7[]) -> frame ; rq1(addr, size) -> frame
    parse(frame) -> {kind: dt1|rq1|identity_req|identity_rep|other, addr, data|size, ok}
L3  Address
    to_linear(wire) ; to_wire(linear) ; add(wire, n) -> wire
    lookup(wire) -> catalog entry ; user_patch(n) -> base ; TEMP = 0x60000000
L4  Semantics
    encode(entry, value|label) -> bytes ; decode(entry, bytes) -> value(+label)
    param(name) -> entry   (names as in addresses.json "param")
L5  Session
    connect() ; read(addr, size) -> bytes (≤128 per RQ1) ; write(addr, bytes)
    get(name) ; set(name, value) ; read_patch() ; clear_temp() ; select(nn) ; write_patch(nn)
    on_notify(callback(dt1))
```

| Target | L0 binding | Notes |
|---|---|---|
| Python (desktop, **Pi Zero 2W**) | `python-rtmidi` (ALSA seq) | reference `katana.py`; ~30 MB RSS, fine in 512 MB |
| Go (`backend/`) | `gitlab.com/gomidi/midi/v2` + rtmididrv | only if the backend ever drives an amp directly |
| Rust | `midir` | |
| Swift / iOS | CoreMIDI `MIDISendEventList` | SysEx via UMP or legacy `MIDISendSysex` |
| Browser (`spa/`) | WebMIDI `navigator.requestMIDIAccess({sysex:true})` | Chrome/Edge only; needs HTTPS |
| Linux CLI, no Python | `amidi -p hw:X -S 'F0 …'` | handy for smoke tests |

**Not targeted:** Raspberry Pi Pico / MicroPython (per CLAUDE.md).

## 11. Conformance test vectors

Every vector is a verbatim frame from a capture unless it is tagged [S]. `katana.py selftest` checks V1–V9, V10 (H→D half), V12 and V13, plus address arithmetic and an init-value round-trip for all 615 catalog entries.

| # | Meaning | Frame | Src |
|---|---|---|---|
| V1 | PanelKnob.GAIN = 1 | `F0 41 00 00 00 00 00 13 12 7F 01 01 13 01 6B F7` | setampgain [C] |
| V2 | PanelKnob.GAIN = 100 | `F0 41 00 00 00 00 00 13 12 7F 01 01 13 64 08 F7` | setampgain [C] |
| V3 | PATCH_TEMP_CLEAR (H→D, then identical echo D→H) | `F0 41 00 00 00 00 00 13 12 7F 01 00 03 00 7D F7` | clearevent 0–1 [C] |
| V4 | RQ1 patch name, 16 bytes | `F0 41 00 00 00 00 00 13 11 60 00 00 00 00 00 00 10 10 F7` | clearevent 2 [C] |
| V5 | RQ1 Knob block, 12 bytes | `F0 41 00 00 00 00 00 13 11 60 00 00 20 00 00 00 0C 74 F7` | clearevent 6 [C] |
| V6 | DT1 name reply "KATANA BASS     " | `F0 41 00 00 00 00 00 13 12 60 00 00 00 4B 41 54 41 4E 41 20 42 41 53 53 20 20 20 20 20 07 F7` | clearevent 3 [C] |
| V7 | Knob block reply (defaults: comp 51, drive 51, type 0, gain 50 …) | `F0 41 00 00 00 00 00 13 12 60 00 00 20 33 33 00 32 32 00 32 32 32 32 33 33 08 F7` | clearevent 7 [C] |
| V8 | Drive(1).type = 12 (BASS DI) | `F0 41 00 00 00 00 00 13 12 60 00 01 00 0C 13 F7` | setdrivecommands [C] |
| V9 | LowMid(1).freq = 26 (8 kHz) | `F0 41 00 00 00 00 00 13 12 60 00 01 50 1A 35 F7` | setEQ [C] |
| V10 | PanelKnob.TYPE = MODERN → amp announces tweeter = 0 | H→D `… 12 7F 01 01 12 02 6B F7`, then D→H `… 12 60 00 00 3B 00 65 F7` | cleareventtwo 0–1 [C] |
| V11 | PanelKnob.COMP = 24 → amp announces comp-sustain = 38 | H→D `… 12 7F 01 01 10 18 57 F7`, then D→H `… 12 60 00 00 52 26 28 F7` | cleareventtwo 5–6 [C] |
| V12 | Chain pattern = 1 | `F0 41 00 00 00 00 00 13 12 60 00 01 60 01 3E F7` | cleareventtwo 4 [C] |
| V13 | RQ1 FxDetail(1) first chunk, 128 bytes (size `00 00 01 00`) | `F0 41 00 00 00 00 00 13 11 60 00 02 00 00 00 01 00 1D F7` | clearevent [C] |
| V14 | DelayDetail.delaytime = 400 (2-byte) | `F0 41 00 00 00 00 00 13 12 60 00 06 00 03 10 07 F7` | [S] codec |
| V15 | EDITOR_COMMUNICATION_MODE := 1 | `F0 41 00 00 00 00 00 13 12 7F 00 00 01 01 7F F7` | [S] codec |
| V16 | PATCH_SELECT 1 (A1) | `F0 41 00 00 00 00 00 13 12 7F 00 01 00 00 01 7F F7` | [S] codec |
| V17 | Address carry: `add(60 00 00 7F, 1)` = `60 00 01 00` | — | arithmetic |

**Negative vectors (bad checksum, the receiver MUST flag them):** two lines in `setdrivecommands.midi`:
- `… 60 00 01 02 01 1D F7`: the correct checksum is `1C`
- `… 60 00 01 02 0A 14 F7`: the correct checksum is `13`

These look hand-edited. The amp would ignore them, so fix them in the repo file.

**Capture label mismatch:** `setEQ.midi` labels the last high-mid frame "10KHz", but it sends index 25 (6.3 kHz). 10 kHz is index 27 (`1B`).

## 12. Open questions (next captures to take)

1. The identity reply bytes on the wire (run `katana.py demo` once and log). Is family `13 04` correct?
2. Does the amp send a DT1 when a **physical** knob or button is used? (Capture with BTS closed while you turn knobs.)
3. PATCH_SELECT / PATCH_WRITE on the wire, plus the exact echo format of PATCH_WRITE.
4. The `PanelKnob.DRIVE`, `DRYLEVEL`, `FX1` and `FX2` macro targets per variation (which detail parameter each one moves).
5. The meaning of the `Led` block bytes and of `Chain` values beyond 0/1.
6. The Blend LPF/HPF frequency table (0..27). Is it the same ISO series as the EQ? [?]
7. Whether unpaced bursts of DT1 are safe. This matters for fast preset loads on the Pi.

## Appendix A: Address catalog

Generated from `addresses.json`. Read it as follows:

- **Patch blocks:** shown at their Temporary (`60 …`) addresses. The same offsets apply under `UserPatch(n)` at `10 0n-1 …`.
- **Range:** the user value range. **wire = value + ofs**.
- **Red/Yellow copies:** blocks numbered (2)/(3) are the Red/Yellow copies of (1) (Green); BTS names come from (1).
- **Unnamed rows:** `pNN` marks a byte that has a range in BTS but no UI control.
- **Tags:** everything here is **[S]** (read from BTS). Rows exercised in the captures are listed in §11.

### System

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `00 00 00 00` | usb-audio-to-effect-level | -20..20 | 20 | 0 |  |
| `00 00 00 01` | usb-audio-effect-out-level | 0..100 | 0 | 50 |  |
| `00 00 00 02` | usb-audio-mix-level | 0..100 | 0 | 25 |  |
| `00 00 00 03` | usb-audio-loop-back-sw | 0..1 | 0 | 0 |  |
| `00 00 00 04` | usb-audio-dry-out-level | 0..100 | 0 | 50 |  |
| `00 00 00 05` | line-out-setting-line-out-mode | 0..2 | 0 | 0 | 0=REC; 1=LIVE; 2=BLEND |
| `00 00 00 06` | power-amp-in-setting-cab-eq-type | 0..4 | 0 | 0 |  |
| `00 00 00 07` | power-amp-in-setting-cab-eq-freq | 0..99 | 0 | 0 |  |
| `00 00 00 08` | power-amp-in-setting-cab-eq-level | -20..20 | 20 | 0 |  |
| `00 00 00 09` | power-amp-in-setting-tweeter-sw | 0..1 | 0 | 0 |  |
| `00 00 00 0A` | send-return-mode | 0..1 | 0 | 0 | 0=SERIES; 1=PARALLEL |
| `00 00 00 0B` | send-return-send-level | 0..100 | 0 | 50 |  |
| `00 00 00 0C` | send-return-level | 0..100 | 0 | 50 |  |
| `00 00 00 10` | global-eq-sw | 0..1 | 0 | 0 |  |
| `00 00 00 11` | global-eq-type | 0..1 | 0 | 0 | 0=PARAMETRIC EQ; 1=GE-10 |
| `00 00 00 12` | global-eq-position | 0..1 | 0 | 1 | 0=INPUT; 1=OUTPUT |
| `00 00 00 13` | global-eq-peq-low-cut | 0..17 | 0 | 0 |  |
| `00 00 00 14` | global-eq-peq-low-gain | -20..20 | 20 | 0 |  |
| `00 00 00 15` | global-eq-peq-low-mid-freq | 0..27 | 0 | 13 |  |
| `00 00 00 16` | global-eq-peq-low-mid-q | 0..5 | 0 | 1 |  |
| `00 00 00 17` | global-eq-peq-low-mid-gain | -20..20 | 20 | 0 |  |
| `00 00 00 18` | global-eq-peq-high-mid-freq | 0..27 | 0 | 23 |  |
| `00 00 00 19` | global-eq-peq-high-mid-q | 0..5 | 0 | 1 |  |
| `00 00 00 1A` | global-eq-peq-high-mid-gain | -20..20 | 20 | 0 |  |
| `00 00 00 1B` | global-eq-peq-high-gain | -20..20 | 20 | 0 |  |
| `00 00 00 1C` | global-eq-peq-high-cut | 0..14 | 0 | 14 |  |
| `00 00 00 1D` | global-eq-peq-level | -20..20 | 20 | 0 |  |
| `00 00 00 1E` | global-eq-geq-31hz | -24..24 | 24 | 0 |  |
| `00 00 00 1F` | global-eq-geq-62hz | -24..24 | 24 | 0 |  |
| `00 00 00 20` | global-eq-geq-125hz | -24..24 | 24 | 0 |  |
| `00 00 00 21` | global-eq-geq-250hz | -24..24 | 24 | 0 |  |
| `00 00 00 22` | global-eq-geq-500hz | -24..24 | 24 | 0 |  |
| `00 00 00 23` | global-eq-geq-1khz | -24..24 | 24 | 0 |  |
| `00 00 00 24` | global-eq-geq-2khz | -24..24 | 24 | 0 |  |
| `00 00 00 25` | global-eq-geq-4khz | -24..24 | 24 | 0 |  |
| `00 00 00 26` | global-eq-geq-8khz | -24..24 | 24 | 0 |  |
| `00 00 00 27` | global-eq-geq-16khz | -24..24 | 24 | 0 |  |
| `00 00 00 28` | global-eq-geq-level | -24..24 | 24 | 0 |  |

### Info

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `00 01 00 00` | user-patch | 0..6 | 0 | 0 | 2 bytes (14-bit, MSB first).  |

### Command

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `00 01 00 00` | CURRENT_PATCH_NUMBER |  |  |  | 2 bytes (14-bit, MSB first). RQ1 size 2 / DT1 00 nn; unsolicited DT1 when patch changes on the amp |
| `7F 00 00 00` | EDITOR_COMMUNICATION_LEVEL |  |  |  | RQ1 -> 1 expected |
| `7F 00 00 01` | EDITOR_COMMUNICATION_MODE |  |  |  | 0=off 1=editor attached |
| `7F 00 00 02` | RUNNING_MODE |  |  |  |  |
| `7F 00 00 03` | EDITOR_COMMUNICATION_REVISION |  |  |  |  |
| `7F 00 01 00` | PATCH_SELECT |  |  |  | 2 bytes (14-bit, MSB first). DT1 00 nn: select patch nn (0=PANEL,1..) |
| `7F 00 01 04` | PATCH_WRITE |  |  |  | 2 bytes (14-bit, MSB first). DT1 00 nn: write temp patch into user patch nn; device echoes |
| `7F 01 00 03` | PATCH_TEMP_CLEAR |  |  |  | DT1 00: reset temp patch to defaults; device echoes |
| `7F 01 01 09` | DELAY_TAP |  |  |  |  |
| `7F 01 02 02` | POWER_AMP_IN |  |  |  |  |

### Midi

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `00 02 00 00` | midi-setting-rx-channel | 0..15 | 0 | 0 | 0=Ch.1; 1=Ch.2; 2=Ch.3; 3=Ch.4; 4=Ch.5; 5=Ch.6; 6=Ch.7; 7=Ch.8; 8=Ch.9; 9=Ch.10; 10=Ch.11; 11=Ch.12; 12=Ch.13; 13=Ch.14; 14=Ch.15; 15=Ch.16 |
| `00 02 00 01` | midi-setting-rx-cc-comp-sw | 1..63 | 0 | 16 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 02` | midi-setting-rx-cc-driver-sw | 1..63 | 0 | 17 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 03` | midi-setting-rx-cc-fx1-sw | 1..63 | 0 | 18 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 04` | midi-setting-rx-cc-fx2-sw | 1..63 | 0 | 19 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 05` | midi-setting-rx-cc-sr-sw | 1..63 | 0 | 20 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 06` | midi-setting-rx-cc-pdl-sw | 1..63 | 0 | 21 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 07` | midi-setting-rx-cc-exp-pedal | 1..63 | 0 | 48 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 08` | midi-setting-rx-cc-gafc-exp1 | 1..63 | 0 | 49 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 09` | midi-setting-rx-cc-gafc-exp2 | 1..63 | 0 | 50 | 0=; 1=CC#1; 2=CC#2; 3=CC#3; 4=CC#4; 5=CC#5; 6=CC#6; 7=CC#7; 8=CC#8; 9=CC#9; 10=CC#10; 11=CC#11; 12=CC#12; 13=CC#13; 14=CC#14; 15=CC#15; 16=CC#16; 17=CC#17; 18=CC#18; 19=CC#19; 20=CC#20; 21=CC#21; 22=CC#22; 23=CC#23; 24=CC#24; 25=CC#25; 26=CC#26; 27=CC#27; 28=CC#28; 29=CC#29; 30=CC#30; 31=CC#31; 32=CC#64; 33=CC#65; 34=CC#66; 35=CC#67; 36=CC#68; 37=CC#69; 38=CC#70; 39=CC#71; 40=CC#72; 41=CC#73; 42=CC#74; 43=CC#75; 44=CC#76; 45=CC#77; 46=CC#78; 47=CC#79; 48=CC#80; 49=CC#81; 50=CC#82; 51=CC#83; 52=CC#84; 53=CC#85; 54=CC#86; 55=CC#87; 56=CC#88; 57=CC#89; 58=CC#90; 59=CC#91; 60=CC#92; 61=CC#93; 62=CC#94; 63=CC#95 |
| `00 02 00 10` | midi-setting-rx-pc-p0 | 0..127 | 0 | 3 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |
| `00 02 00 11` | midi-setting-rx-pc-p1 | 0..127 | 0 | 0 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |
| `00 02 00 12` | midi-setting-rx-pc-p2 | 0..127 | 0 | 1 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |
| `00 02 00 13` | midi-setting-rx-pc-p3 | 0..127 | 0 | 2 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |
| `00 02 00 14` | midi-setting-rx-pc-p5 | 0..127 | 0 | 4 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |
| `00 02 00 15` | midi-setting-rx-pc-p6 | 0..127 | 0 | 5 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |
| `00 02 00 16` | midi-setting-rx-pc-p7 | 0..127 | 0 | 6 | 0=1; 1=2; 2=3; 3=4; 4=5; 5=6; 6=7; 7=8; 8=9; 9=10; 10=11; 11=12; 12=13; 13=14; 14=15; 15=16; 16=17; 17=18; 18=19; 19=20; 20=21; 21=22; 22=23; 23=24; 24=25; 25=26; 26=27; 27=28; 28=29; 29=30; 30=31; 31=32; 32=33; 33=34; 34=35; 35=36; 36=37; 37=38; 38=39; 39=40; 40=41; 41=42; 42=43; 43=44; 44=45; 45=46; 46=47; 47=48; 48=49; 49=50; 50=51; 51=52; 52=53; 53=54; 54=55; 55=56; 56=57; 57=58; 58=59; 59=60; 60=61; 61=62; 62=63; 63=64; 64=65; 65=66; 66=67; 67=68; 68=69; 69=70; 70=71; 71=72; 72=73; 73=74; 74=75; 75=76; 76=77; 77=78; 78=79; 79=80; 80=81; 81=82; 82=83; 83=84; 84=85; 85=86; 86=87; 87=88; 88=89; 89=90; 90=91; 91=92; 92=93; 93=94; 94=95; 95=96; 96=97; 97=98; 98=99; 99=100; 100=101; 101=102; 102=103; 103=104; 104=105; 105=106; 106=107; 107=108; 108=109; 109=110; 110=111; 111=112; 112=113; 113=114; 114=115; 115=116; 116=117; 117=118; 118=119; 119=120; 120=121; 121=122; 122=123; 123=124; 124=125; 125=126; 126=127; 127=128 |

### Led

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 10` | p00 | 0..3 | 0 | 0 |  |
| `60 00 00 11` | p01 | 0..3 | 0 | 0 |  |
| `60 00 00 12` | p02 | 0..1 | 0 | 0 |  |
| `60 00 00 13` | p03 | 0..3 | 0 | 0 |  |
| `60 00 00 14` | p04 | 0..3 | 0 | 0 |  |
| `60 00 00 15` | p05 | 0..3 | 0 | 0 |  |
| `60 00 00 16` | p06 | 0..3 | 0 | 0 |  |
| `60 00 00 17` | p07 | 0..3 | 0 | 0 |  |
| `60 00 00 18` | p08 | 0..3 | 0 | 0 |  |
| `60 00 00 19` | p09 | 0..1 | 0 | 0 |  |

### Knob

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 20` | panel-input-efx-comp | 0..101 | 0 | 51 |  |
| `60 00 00 21` | panel-input-efx-drive | 0..101 | 0 | 51 |  |
| `60 00 00 22` | panel-amp-type | 0..2 | 0 | 0 |  |
| `60 00 00 23` | panel-amp-gain | 0..100 | 0 | 50 |  |
| `60 00 00 24` | panel-amp-volume | 0..100 | 0 | 50 |  |
| `60 00 00 25` | panel-dry-level | 0..101 | 0 | 0 |  |
| `60 00 00 26` | panel-eq-bass | 0..100 | 0 | 50 |  |
| `60 00 00 27` | panel-eq-low-mid | 0..100 | 0 | 50 |  |
| `60 00 00 28` | panel-eq-high-mid | 0..100 | 0 | 50 |  |
| `60 00 00 29` | panel-eq-treble | 0..100 | 0 | 50 |  |
| `60 00 00 2A` | panel-effects-fx1 | 0..101 | 0 | 51 |  |
| `60 00 00 2B` | panel-effects-fx2 | 0..101 | 0 | 51 |  |

### SelColorSw

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 30` | comp-limiter-sw | 0..1 | 0 | 0 |  |
| `60 00 00 31` | comp-limiter-select-watcher | 0..2 | 0 | 0 |  |
| `60 00 00 32` | drive-sw | 0..1 | 0 | 0 |  |
| `60 00 00 33` | drive-select-watcher | 0..2 | 0 | 0 |  |
| `60 00 00 34` | panel-amp-pad | 0..1 | 0 | 0 |  |
| `60 00 00 35` | panel-amp-shape-sw | 0..1 | 0 | 0 |  |
| `60 00 00 36` | panel-amp-shape | 0..3 | 0 | 0 | 0=G 1=R 2=Y; BTS also writes 3 when shape is switched off [C] |
| `60 00 00 37` | blend-sw | 0..1 | 0 | 0 |  |
| `60 00 00 38` | panel-blend-hidden-watcher | 0..2 | 0 | 0 |  |
| `60 00 00 39` | panel-eq-low-mid | 0..2 | 0 | 0 |  |
| `60 00 00 3A` | panel-eq-high-mid | 0..2 | 0 | 0 |  |
| `60 00 00 3B` | panel-effects-tweeter | 0..1 | 0 | 0 |  |
| `60 00 00 3C` | modfx-fx-sw | 0..1 | 0 | 0 |  |
| `60 00 00 3D` | fx1-select-watcher | 0..2 | 0 | 0 |  |
| `60 00 00 3E` | modfx2-fx-sw | 0..1 | 0 | 0 |  |
| `60 00 00 3F` | fx2-select-watcher | 0..2 | 0 | 0 |  |

### PedalFunction

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 40` | asgn-foot-cl-exp-pedal | 0..2 | 0 | 0 | 0=VOLUME; 1=FOOT VOLUME; 2=PEDAL FX |
| `60 00 00 41` | asgn-ga-fc-exp1 | 0..2 | 0 | 1 | 0=VOLUME; 1=FOOT VOLUME; 2=PEDAL FX |
| `60 00 00 42` | asgn-ga-fc-exp2 | 0..2 | 0 | 2 | 0=VOLUME; 1=FOOT VOLUME; 2=PEDAL FX |

### CompLimiter(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 50` | comp-limiter-sel | 0..1 | 0 | 0 | 0=COMP; 1=LIMITER |
| `60 00 00 51` | comp-type | 0..6 | 0 | 0 | 0=BOSS COMP; 1=HI-BAND; 2=LIGHT; 3=D-COMP; 4=ORANGE; 5=FAT; 6=MILD |
| `60 00 00 52` | comp-sustain | 0..100 | 0 | 50 |  |
| `60 00 00 53` | comp-attack | 0..100 | 0 | 50 |  |
| `60 00 00 54` | comp-tone | -50..50 | 50 | 0 |  |
| `60 00 00 55` | comp-level | 0..100 | 0 | 50 |  |
| `60 00 00 56` | limiter-type | 0..2 | 0 | 0 | 0=BOSS LIMITER; 1=RACK 160D; 2=VTG RACK U |
| `60 00 00 57` | limiter-attack | 0..100 | 0 | 0 |  |
| `60 00 00 58` | limiter-threshold | 0..100 | 0 | 60 |  |
| `60 00 00 59` | limiter-ratio | 0..17 | 0 | 11 |  |
| `60 00 00 5A` | limiter-release | 0..100 | 0 | 20 |  |
| `60 00 00 5B` | limiter-level | 0..100 | 0 | 25 |  |

### CompLimiter(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 60` | comp-limiter-sel | 0..1 | 0 | 0 | 0=COMP; 1=LIMITER |
| `60 00 00 61` | comp-type | 0..6 | 0 | 0 | 0=BOSS COMP; 1=HI-BAND; 2=LIGHT; 3=D-COMP; 4=ORANGE; 5=FAT; 6=MILD |
| `60 00 00 62` | comp-sustain | 0..100 | 0 | 50 |  |
| `60 00 00 63` | comp-attack | 0..100 | 0 | 50 |  |
| `60 00 00 64` | comp-tone | -50..50 | 50 | 0 |  |
| `60 00 00 65` | comp-level | 0..100 | 0 | 50 |  |
| `60 00 00 66` | limiter-type | 0..2 | 0 | 0 | 0=BOSS LIMITER; 1=RACK 160D; 2=VTG RACK U |
| `60 00 00 67` | limiter-attack | 0..100 | 0 | 0 |  |
| `60 00 00 68` | limiter-threshold | 0..100 | 0 | 60 |  |
| `60 00 00 69` | limiter-ratio | 0..17 | 0 | 11 |  |
| `60 00 00 6A` | limiter-release | 0..100 | 0 | 20 |  |
| `60 00 00 6B` | limiter-level | 0..100 | 0 | 25 |  |

### CompLimiter(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 00 70` | comp-limiter-sel | 0..1 | 0 | 0 | 0=COMP; 1=LIMITER |
| `60 00 00 71` | comp-type | 0..6 | 0 | 0 | 0=BOSS COMP; 1=HI-BAND; 2=LIGHT; 3=D-COMP; 4=ORANGE; 5=FAT; 6=MILD |
| `60 00 00 72` | comp-sustain | 0..100 | 0 | 50 |  |
| `60 00 00 73` | comp-attack | 0..100 | 0 | 50 |  |
| `60 00 00 74` | comp-tone | -50..50 | 50 | 0 |  |
| `60 00 00 75` | comp-level | 0..100 | 0 | 50 |  |
| `60 00 00 76` | limiter-type | 0..2 | 0 | 0 | 0=BOSS LIMITER; 1=RACK 160D; 2=VTG RACK U |
| `60 00 00 77` | limiter-attack | 0..100 | 0 | 0 |  |
| `60 00 00 78` | limiter-threshold | 0..100 | 0 | 60 |  |
| `60 00 00 79` | limiter-ratio | 0..17 | 0 | 11 |  |
| `60 00 00 7A` | limiter-release | 0..100 | 0 | 20 |  |
| `60 00 00 7B` | limiter-level | 0..100 | 0 | 25 |  |

### Drive(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 00` | drive-type | 0..12 | 0 | 6 | 0=BLUES OD; 1=NATURAL; 2=GUV DS; 3=METAL ZONE; 4=MUFF FUZZ; 5=BOOSTER; 6=BASS OD; 7=BASS DS; 8=BASS MT; 9=BASS FUZZ; 10=HIBAND DRV; 11=BASS DRV; 12=BASS DI |
| `60 00 01 01` | drive-drive | 0..120 | 0 | 50 |  |
| `60 00 01 02` | drive-bottom | 0..100 | 0 | 10 |  |
| `60 00 01 03` | drive-tone | -50..50 | 50 | 0 |  |
| `60 00 01 04` | drive-effect-level | 0..100 | 0 | 40 |  |
| `60 00 01 05` | drive-direct-mix | 0..100 | 0 | 0 |  |

### Drive(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 08` | drive-type | 0..12 | 0 | 6 | 0=BLUES OD; 1=NATURAL; 2=GUV DS; 3=METAL ZONE; 4=MUFF FUZZ; 5=BOOSTER; 6=BASS OD; 7=BASS DS; 8=BASS MT; 9=BASS FUZZ; 10=HIBAND DRV; 11=BASS DRV; 12=BASS DI |
| `60 00 01 09` | drive-drive | 0..120 | 0 | 50 |  |
| `60 00 01 0A` | drive-bottom | 0..100 | 0 | 10 |  |
| `60 00 01 0B` | drive-tone | -50..50 | 50 | 0 |  |
| `60 00 01 0C` | drive-effect-level | 0..100 | 0 | 40 |  |
| `60 00 01 0D` | drive-direct-mix | 0..100 | 0 | 0 |  |

### Drive(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 10` | drive-type | 0..12 | 0 | 6 | 0=BLUES OD; 1=NATURAL; 2=GUV DS; 3=METAL ZONE; 4=MUFF FUZZ; 5=BOOSTER; 6=BASS OD; 7=BASS DS; 8=BASS MT; 9=BASS FUZZ; 10=HIBAND DRV; 11=BASS DRV; 12=BASS DI |
| `60 00 01 11` | drive-drive | 0..120 | 0 | 50 |  |
| `60 00 01 12` | drive-bottom | 0..100 | 0 | 10 |  |
| `60 00 01 13` | drive-tone | -50..50 | 50 | 0 |  |
| `60 00 01 14` | drive-effect-level | 0..100 | 0 | 40 |  |
| `60 00 01 15` | drive-direct-mix | 0..100 | 0 | 0 |  |

### Blend(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 18` | blend-dry-input-efx-sw | 0..1 | 0 | 0 |  |
| `60 00 01 19` | blend-dry-eq-sw | 0..1 | 0 | 1 |  |
| `60 00 01 1A` | blend-dry-lpf-type | 0..4 | 0 | 0 |  |
| `60 00 01 1B` | blend-dry-lpf-freq | 0..27 | 0 | 7 |  |
| `60 00 01 1C` | blend-wet-hpf-type | 0..4 | 0 | 0 |  |
| `60 00 01 1D` | blend-wet-hpf-freq | 0..27 | 0 | 7 |  |

### Blend(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 20` | blend-dry-input-efx-sw | 0..1 | 0 | 0 |  |
| `60 00 01 21` | blend-dry-eq-sw | 0..1 | 0 | 1 |  |
| `60 00 01 22` | blend-dry-lpf-type | 0..4 | 0 | 0 |  |
| `60 00 01 23` | blend-dry-lpf-freq | 0..27 | 0 | 7 |  |
| `60 00 01 24` | blend-wet-hpf-type | 0..4 | 0 | 0 |  |
| `60 00 01 25` | blend-wet-hpf-freq | 0..27 | 0 | 7 |  |

### Blend(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 28` | blend-dry-input-efx-sw | 0..1 | 0 | 0 |  |
| `60 00 01 29` | blend-dry-eq-sw | 0..1 | 0 | 1 |  |
| `60 00 01 2A` | blend-dry-lpf-type | 0..4 | 0 | 0 |  |
| `60 00 01 2B` | blend-dry-lpf-freq | 0..27 | 0 | 7 |  |
| `60 00 01 2C` | blend-wet-hpf-type | 0..4 | 0 | 0 |  |
| `60 00 01 2D` | blend-wet-hpf-freq | 0..27 | 0 | 7 |  |

### Fx1(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 30` | modfx-type | 0..23 | 0 | 22 | 0=CHORUS; 1=FLANGER; 2=PHASER; 3=UNI-V; 4=TREMOLO; 5=VIBRATO; 6=ROTARY; 7=RING MOD; 8=SLOW GEAR; 9=T. WAH; 10=GRAPHIC EQ; 11=PARAMETRIC EQ; 12=OCTAVE; 13=PITCH SHIFTER; 14=HARMONIST; 15=HUMANIZER; 16=ENHANCER; 17=BASS SIMULATOR; 18=DEFRETTER; 19=BASS SYNTH; 20=AUTO WAH; 21=PEDAL WAH; 22=HEAVY OCTAVE; 23=SLICER |

### Fx1(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 31` | modfx-type | 0..23 | 0 | 22 | 0=CHORUS; 1=FLANGER; 2=PHASER; 3=UNI-V; 4=TREMOLO; 5=VIBRATO; 6=ROTARY; 7=RING MOD; 8=SLOW GEAR; 9=T. WAH; 10=GRAPHIC EQ; 11=PARAMETRIC EQ; 12=OCTAVE; 13=PITCH SHIFTER; 14=HARMONIST; 15=HUMANIZER; 16=ENHANCER; 17=BASS SIMULATOR; 18=DEFRETTER; 19=BASS SYNTH; 20=AUTO WAH; 21=PEDAL WAH; 22=HEAVY OCTAVE; 23=SLICER |

### Fx1(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 32` | modfx-type | 0..23 | 0 | 22 | 0=CHORUS; 1=FLANGER; 2=PHASER; 3=UNI-V; 4=TREMOLO; 5=VIBRATO; 6=ROTARY; 7=RING MOD; 8=SLOW GEAR; 9=T. WAH; 10=GRAPHIC EQ; 11=PARAMETRIC EQ; 12=OCTAVE; 13=PITCH SHIFTER; 14=HARMONIST; 15=HUMANIZER; 16=ENHANCER; 17=BASS SIMULATOR; 18=DEFRETTER; 19=BASS SYNTH; 20=AUTO WAH; 21=PEDAL WAH; 22=HEAVY OCTAVE; 23=SLICER |

### Fx2(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 38` | modfx2-fx-sel | 0..2 | 0 | 0 | 0=FX; 1=DELAY; 2=REVERB |
| `60 00 01 39` | modfx2-fx-type | 0..23 | 0 | 0 | 0=CHORUS; 1=FLANGER; 2=PHASER; 3=UNI-V; 4=TREMOLO; 5=VIBRATO; 6=ROTARY; 7=RING MOD; 8=SLOW GEAR; 9=T. WAH; 10=GRAPHIC EQ; 11=PARAMETRIC EQ; 12=OCTAVE; 13=PITCH SHIFTER; 14=HARMONIST; 15=HUMANIZER; 16=ENHANCER; 17=BASS SIMULATOR; 18=DEFRETTER; 19=BASS SYNTH; 20=AUTO WAH; 21=PEDAL WAH; 22=HEAVY OCTAVE; 23=SLICER |
| `60 00 01 3A` | modfx2-delay-type | 0..5 | 0 | 0 | 0=DIGITAL; 1=ANALOG; 2=TAPE ECHO; 3=REVERSE; 4=MODULATE; 5=SDE-3000 |
| `60 00 01 3B` | modfx2-reverb-type | 0..4 | 0 | 0 | 0=PLATE; 1=ROOM; 2=HALL; 3=SPRING; 4=MODULATE |

### Fx2(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 40` | modfx2-fx-sel | 0..2 | 0 | 0 | 0=FX; 1=DELAY; 2=REVERB |
| `60 00 01 41` | modfx2-fx-type | 0..23 | 0 | 0 | 0=CHORUS; 1=FLANGER; 2=PHASER; 3=UNI-V; 4=TREMOLO; 5=VIBRATO; 6=ROTARY; 7=RING MOD; 8=SLOW GEAR; 9=T. WAH; 10=GRAPHIC EQ; 11=PARAMETRIC EQ; 12=OCTAVE; 13=PITCH SHIFTER; 14=HARMONIST; 15=HUMANIZER; 16=ENHANCER; 17=BASS SIMULATOR; 18=DEFRETTER; 19=BASS SYNTH; 20=AUTO WAH; 21=PEDAL WAH; 22=HEAVY OCTAVE; 23=SLICER |
| `60 00 01 42` | modfx2-delay-type | 0..5 | 0 | 0 | 0=DIGITAL; 1=ANALOG; 2=TAPE ECHO; 3=REVERSE; 4=MODULATE; 5=SDE-3000 |
| `60 00 01 43` | modfx2-reverb-type | 0..4 | 0 | 0 | 0=PLATE; 1=ROOM; 2=HALL; 3=SPRING; 4=MODULATE |

### Fx2(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 48` | modfx2-fx-sel | 0..2 | 0 | 0 | 0=FX; 1=DELAY; 2=REVERB |
| `60 00 01 49` | modfx2-fx-type | 0..23 | 0 | 0 | 0=CHORUS; 1=FLANGER; 2=PHASER; 3=UNI-V; 4=TREMOLO; 5=VIBRATO; 6=ROTARY; 7=RING MOD; 8=SLOW GEAR; 9=T. WAH; 10=GRAPHIC EQ; 11=PARAMETRIC EQ; 12=OCTAVE; 13=PITCH SHIFTER; 14=HARMONIST; 15=HUMANIZER; 16=ENHANCER; 17=BASS SIMULATOR; 18=DEFRETTER; 19=BASS SYNTH; 20=AUTO WAH; 21=PEDAL WAH; 22=HEAVY OCTAVE; 23=SLICER |
| `60 00 01 4A` | modfx2-delay-type | 0..5 | 0 | 0 | 0=DIGITAL; 1=ANALOG; 2=TAPE ECHO; 3=REVERSE; 4=MODULATE; 5=SDE-3000 |
| `60 00 01 4B` | modfx2-reverb-type | 0..4 | 0 | 0 | 0=PLATE; 1=ROOM; 2=HALL; 3=SPRING; 4=MODULATE |

### LowMid(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 50` | eq-lowmidfreq | 0..27 | 0 | 11 | 0=20Hz; 1=25Hz; 2=31.5Hz; 3=40Hz; 4=50Hz; 5=63Hz; 6=80Hz; 7=100Hz; 8=125Hz; 9=160Hz; 10=200Hz; 11=250Hz; 12=315Hz; 13=400Hz; 14=500Hz; 15=630Hz; 16=800Hz; 17=1kHz; 18=1.25kHz; 19=1.6kHz; 20=2kHz; 21=2.5kHz; 22=3.15kHz; 23=4kHz; 24=5kHz; 25=6.3kHz; 26=8kHz; 27=10kHz |

### LowMid(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 51` | eq-lowmidfreq | 0..27 | 0 | 11 | 0=20Hz; 1=25Hz; 2=31.5Hz; 3=40Hz; 4=50Hz; 5=63Hz; 6=80Hz; 7=100Hz; 8=125Hz; 9=160Hz; 10=200Hz; 11=250Hz; 12=315Hz; 13=400Hz; 14=500Hz; 15=630Hz; 16=800Hz; 17=1kHz; 18=1.25kHz; 19=1.6kHz; 20=2kHz; 21=2.5kHz; 22=3.15kHz; 23=4kHz; 24=5kHz; 25=6.3kHz; 26=8kHz; 27=10kHz |

### LowMid(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 52` | eq-lowmidfreq | 0..27 | 0 | 11 | 0=20Hz; 1=25Hz; 2=31.5Hz; 3=40Hz; 4=50Hz; 5=63Hz; 6=80Hz; 7=100Hz; 8=125Hz; 9=160Hz; 10=200Hz; 11=250Hz; 12=315Hz; 13=400Hz; 14=500Hz; 15=630Hz; 16=800Hz; 17=1kHz; 18=1.25kHz; 19=1.6kHz; 20=2kHz; 21=2.5kHz; 22=3.15kHz; 23=4kHz; 24=5kHz; 25=6.3kHz; 26=8kHz; 27=10kHz |

### HighMid(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 53` | eq-highmidfreq | 0..27 | 0 | 16 | 0=20Hz; 1=25Hz; 2=31.5Hz; 3=40Hz; 4=50Hz; 5=63Hz; 6=80Hz; 7=100Hz; 8=125Hz; 9=160Hz; 10=200Hz; 11=250Hz; 12=315Hz; 13=400Hz; 14=500Hz; 15=630Hz; 16=800Hz; 17=1kHz; 18=1.25kHz; 19=1.6kHz; 20=2kHz; 21=2.5kHz; 22=3.15kHz; 23=4kHz; 24=5kHz; 25=6.3kHz; 26=8kHz; 27=10kHz |

### HighMid(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 54` | eq-highmidfreq | 0..27 | 0 | 16 | 0=20Hz; 1=25Hz; 2=31.5Hz; 3=40Hz; 4=50Hz; 5=63Hz; 6=80Hz; 7=100Hz; 8=125Hz; 9=160Hz; 10=200Hz; 11=250Hz; 12=315Hz; 13=400Hz; 14=500Hz; 15=630Hz; 16=800Hz; 17=1kHz; 18=1.25kHz; 19=1.6kHz; 20=2kHz; 21=2.5kHz; 22=3.15kHz; 23=4kHz; 24=5kHz; 25=6.3kHz; 26=8kHz; 27=10kHz |

### HighMid(3)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 55` | eq-highmidfreq | 0..27 | 0 | 16 | 0=20Hz; 1=25Hz; 2=31.5Hz; 3=40Hz; 4=50Hz; 5=63Hz; 6=80Hz; 7=100Hz; 8=125Hz; 9=160Hz; 10=200Hz; 11=250Hz; 12=315Hz; 13=400Hz; 14=500Hz; 15=630Hz; 16=800Hz; 17=1kHz; 18=1.25kHz; 19=1.6kHz; 20=2kHz; 21=2.5kHz; 22=3.15kHz; 23=4kHz; 24=5kHz; 25=6.3kHz; 26=8kHz; 27=10kHz |

### Chain

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 60` | chain-ptn-select | 0..1 | 0 | 0 |  |
| `60 00 01 61` | p01 | 0..1 | 0 | 0 |  |

### PedalFxDetail

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 01 70` | pedalfx-sw | 0..1 | 0 | 0 |  |
| `60 00 01 71` | pedalfx-fxtype | 0..1 | 0 | 0 | 0=PEDAL WAH; 1=PEDAL BEND |
| `60 00 01 72` | pedalfx-pedalwah-type | 0..5 | 0 | 0 | 0=CRY WAH; 1=VO WAH; 2=FAT WAH; 3=LIGHT WAH; 4=BASS WAH; 5=RESO WAH |
| `60 00 01 73` | pedalfx-pedalwah-pedal-pos | 0..100 | 0 | 100 |  |
| `60 00 01 74` | pedalfx-pedalwah-pedal-min | 0..100 | 0 | 0 |  |
| `60 00 01 75` | pedalfx-pedalwah-pedal-max | 0..100 | 0 | 100 |  |
| `60 00 01 76` | pedalfx-pedalwah-effect-level | 0..100 | 0 | 100 |  |
| `60 00 01 77` | pedalfx-pedalwah-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 01 78` | pedalfx-pedalbend-pitch | -24..24 | 24 | 12 |  |
| `60 00 01 79` | pedalfx-pedalbend-pedal-pos | 0..100 | 0 | 50 |  |
| `60 00 01 7A` | pedalfx-pedalbend-effect-level | 0..100 | 0 | 100 |  |
| `60 00 01 7B` | pedalfx-pedalbend-direct-mix | 0..100 | 0 | 0 |  |

### FxDetail(1)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 02 00` | modfx-chorus-xover-freq | 0..16 | 0 | 6 |  |
| `60 00 02 01` | modfx-chorus-low-rate | 0..100 | 0 | 35 |  |
| `60 00 02 02` | modfx-chorus-low-depth | 0..100 | 0 | 35 |  |
| `60 00 02 03` | modfx-chorus-low-pre-delay | 0..80 | 0 | 6 |  |
| `60 00 02 04` | modfx-chorus-low-level | 0..100 | 0 | 15 |  |
| `60 00 02 05` | modfx-chorus-high-rate | 0..100 | 0 | 25 |  |
| `60 00 02 06` | modfx-chorus-high-depth | 0..100 | 0 | 48 |  |
| `60 00 02 07` | modfx-chorus-high-pre-delay | 0..80 | 0 | 3 |  |
| `60 00 02 08` | modfx-chorus-high-level | 0..100 | 0 | 72 |  |
| `60 00 02 09` | modfx-chorus-direct-mix | 0..100 | 0 | 85 |  |
| `60 00 02 0A` | modfx-flanger-rate | 0..100 | 0 | 24 |  |
| `60 00 02 0B` | modfx-flanger-depth | 0..100 | 0 | 58 |  |
| `60 00 02 0C` | modfx-flanger-manual | 0..100 | 0 | 55 |  |
| `60 00 02 0D` | modfx-flanger-resonance | 0..100 | 0 | 80 |  |
| `60 00 02 0F` | modfx-flanger-low-cut | 0..10 | 0 | 6 |  |
| `60 00 02 10` | modfx-flanger-effect-level | 0..100 | 0 | 50 |  |
| `60 00 02 11` | modfx-flanger-direct-mix | 0..100 | 0 | 15 |  |
| `60 00 02 12` | modfx-phaser-type | 0..3 | 0 | 0 | 0=4STAGE; 1=8STAGE; 2=12STAGE; 3=BiPHASE |
| `60 00 02 13` | modfx-phaser-rate | 0..100 | 0 | 70 |  |
| `60 00 02 14` | modfx-phaser-depth | 0..100 | 0 | 40 |  |
| `60 00 02 15` | modfx-phaser-manual | 0..100 | 0 | 55 |  |
| `60 00 02 16` | modfx-phaser-resonance | 0..100 | 0 | 0 |  |
| `60 00 02 17` | modfx-phaser-step-rate | -1..100 | 1 | -1 |  |
| `60 00 02 18` | modfx-phaser-effect-level | 0..100 | 0 | 100 |  |
| `60 00 02 19` | modfx-phaser-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 02 1A` | modfx-univ-rate | 0..100 | 0 | 70 |  |
| `60 00 02 1B` | modfx-univ-depth | 0..100 | 0 | 60 |  |
| `60 00 02 1C` | modfx-univ-level | 0..100 | 0 | 100 |  |
| `60 00 02 1D` | modfx-tremolo-wave-shape | 0..100 | 0 | 70 |  |
| `60 00 02 1E` | modfx-tremolo-rate | 0..100 | 0 | 85 |  |
| `60 00 02 1F` | modfx-tremolo-depth | 0..100 | 0 | 65 |  |
| `60 00 02 20` | modfx-tremolo-level | 0..100 | 0 | 50 |  |
| `60 00 02 21` | modfx-vibrato-rate | 0..100 | 0 | 80 |  |
| `60 00 02 22` | modfx-vibrato-depth | 0..100 | 0 | 45 |  |
| `60 00 02 23` | modfx-vibrato-level | 0..100 | 0 | 50 |  |
| `60 00 02 24` | modfx-rotary-rate | 0..100 | 0 | 85 |  |
| `60 00 02 25` | modfx-rotary-depth | 0..100 | 0 | 60 |  |
| `60 00 02 26` | modfx-rotary-level | 0..100 | 0 | 50 |  |
| `60 00 02 27` | modfx-ringmod-mode | 0..1 | 0 | 0 | 0=NORMAL; 1=INTELLIGENT |
| `60 00 02 28` | modfx-ringmod-freq | 0..100 | 0 | 50 |  |
| `60 00 02 29` | modfx-ringmod-effect-level | 0..100 | 0 | 100 |  |
| `60 00 02 2A` | modfx-ringmod-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 02 2B` | modfx-slowgear-sens | 0..100 | 0 | 45 |  |
| `60 00 02 2C` | modfx-slowgear-rise-time | 0..100 | 0 | 50 |  |
| `60 00 02 2D` | modfx-slowgear-level | 0..100 | 0 | 60 |  |
| `60 00 02 2E` | modfx-twah-mode | 0..1 | 0 | 0 |  |
| `60 00 02 2F` | modfx-twah-polar | 0..1 | 0 | 1 |  |
| `60 00 02 30` | modfx-twah-sens | 0..100 | 0 | 50 |  |
| `60 00 02 31` | modfx-twah-freq | 0..100 | 0 | 50 |  |
| `60 00 02 32` | modfx-twah-peak | 0..100 | 0 | 80 |  |
| `60 00 02 33` | modfx-twah-direct-mix | 0..100 | 0 | 10 |  |
| `60 00 02 34` | modfx-twah-effect-level | 0..100 | 0 | 50 |  |
| `60 00 02 35` | modfx-geq-31hz | -20..20 | 20 | 0 |  |
| `60 00 02 36` | modfx-geq-62hz | -20..20 | 20 | 0 |  |
| `60 00 02 37` | modfx-geq-125hz | -20..20 | 20 | 0 |  |
| `60 00 02 38` | modfx-geq-250hz | -20..20 | 20 | 0 |  |
| `60 00 02 39` | modfx-geq-500hz | -20..20 | 20 | 0 |  |
| `60 00 02 3A` | modfx-geq-1khz | -20..20 | 20 | 0 |  |
| `60 00 02 3B` | modfx-geq-2khz | -20..20 | 20 | 0 |  |
| `60 00 02 3C` | modfx-geq-4khz | -20..20 | 20 | 0 |  |
| `60 00 02 3D` | modfx-geq-8khz | -20..20 | 20 | 0 |  |
| `60 00 02 3E` | modfx-geq-16khz | -20..20 | 20 | 0 |  |
| `60 00 02 3F` | modfx-geq-level | -20..20 | 20 | 0 |  |
| `60 00 02 40` | modfx-peq-low-cut | 0..17 | 0 | 0 |  |
| `60 00 02 41` | modfx-peq-low-gain | -20..20 | 20 | 0 |  |
| `60 00 02 42` | modfx-peq-low-mid-freq | 0..27 | 0 | 13 |  |
| `60 00 02 43` | modfx-peq-low-mid-q | 0..5 | 0 | 1 |  |
| `60 00 02 44` | modfx-peq-low-mid-gain | -20..20 | 20 | 0 |  |
| `60 00 02 45` | modfx-peq-high-mid-freq | 0..27 | 0 | 23 |  |
| `60 00 02 46` | modfx-peq-high-mid-q | 0..5 | 0 | 1 |  |
| `60 00 02 47` | modfx-peq-high-mid-gain | -20..20 | 20 | 0 |  |
| `60 00 02 48` | modfx-peq-high-gain | -20..20 | 20 | 0 |  |
| `60 00 02 49` | modfx-peq-high-cut | 0..14 | 0 | 14 |  |
| `60 00 02 4A` | modfx-peq-level | -20..20 | 20 | 0 |  |
| `60 00 02 4B` | modfx-octave-1oct-level | 0..100 | 0 | 100 |  |
| `60 00 02 4C` | modfx-octave-2oct-level | 0..100 | 0 | 0 |  |
| `60 00 02 4D` | modfx-octave-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 02 4E` | modfx-pshift-voice | 0..1 | 0 | 0 | 0=1VOICE; 1=2VOICE |
| `60 00 02 4F` | modfx-pshift-mode1 | 0..3 | 0 | 1 |  |
| `60 00 02 50` | modfx-pshift-pitch1 | -24..24 | 24 | 0 |  |
| `60 00 02 51` | modfx-pshift-fine1 | -50..50 | 50 | 10 |  |
| `60 00 02 52` | modfx-pshift-pre-delay1 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 02 54` | modfx-pshift-level1 | 0..100 | 0 | 70 |  |
| `60 00 02 55` | modfx-pshift-mode2 | 0..3 | 0 | 1 |  |
| `60 00 02 56` | modfx-pshift-pitch2 | -24..24 | 24 | 0 |  |
| `60 00 02 57` | modfx-pshift-fine2 | -50..50 | 50 | -10 |  |
| `60 00 02 58` | modfx-pshift-pre-delay2 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 02 5A` | modfx-pshift-level2 | 0..100 | 0 | 70 |  |
| `60 00 02 5B` | modfx-pshift-feedback | 0..100 | 0 | 0 |  |
| `60 00 02 5C` | modfx-pshift-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 02 5D` | modfx-harmonist-voice | 0..1 | 0 | 1 | 0=1VOICE; 1=2VOICE |
| `60 00 02 5E` | modfx-harmonist-harmony1 | 0..29 | 0 | 12 |  |
| `60 00 02 5F` | modfx-harmonist-pre-delay1 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 02 61` | modfx-harmonist-level1 | 0..100 | 0 | 70 |  |
| `60 00 02 62` | modfx-harmonist-harmony2 | 0..29 | 0 | 7 |  |
| `60 00 02 63` | modfx-harmonist-pre-delay2 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 02 65` | modfx-harmonist-level2 | 0..100 | 0 | 80 |  |
| `60 00 02 66` | modfx-harmonist-feedback | 0..100 | 0 | 0 |  |
| `60 00 02 67` | modfx-harmonist-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 02 68` | modfx-harmonist-v1-harm1 | -24..24 | 24 | 0 |  |
| `60 00 02 69` | modfx-harmonist-v1-harm2 | -24..24 | 24 | 0 |  |
| `60 00 02 6A` | modfx-harmonist-v1-harm3 | -24..24 | 24 | 0 |  |
| `60 00 02 6B` | modfx-harmonist-v1-harm4 | -24..24 | 24 | 0 |  |
| `60 00 02 6C` | modfx-harmonist-v1-harm5 | -24..24 | 24 | 0 |  |
| `60 00 02 6D` | modfx-harmonist-v1-harm6 | -24..24 | 24 | 0 |  |
| `60 00 02 6E` | modfx-harmonist-v1-harm7 | -24..24 | 24 | 0 |  |
| `60 00 02 6F` | modfx-harmonist-v1-harm8 | -24..24 | 24 | 0 |  |
| `60 00 02 70` | modfx-harmonist-v1-harm9 | -24..24 | 24 | 0 |  |
| `60 00 02 71` | modfx-harmonist-v1-harm10 | -24..24 | 24 | 0 |  |
| `60 00 02 72` | modfx-harmonist-v1-harm11 | -24..24 | 24 | 0 |  |
| `60 00 02 73` | modfx-harmonist-v1-harm12 | -24..24 | 24 | 0 |  |
| `60 00 02 74` | modfx-harmonist-v2-harm1 | -24..24 | 24 | 0 |  |
| `60 00 02 75` | modfx-harmonist-v2-harm2 | -24..24 | 24 | 0 |  |
| `60 00 02 76` | modfx-harmonist-v2-harm3 | -24..24 | 24 | 0 |  |
| `60 00 02 77` | modfx-harmonist-v2-harm4 | -24..24 | 24 | 0 |  |
| `60 00 02 78` | modfx-harmonist-v2-harm5 | -24..24 | 24 | 0 |  |
| `60 00 02 79` | modfx-harmonist-v2-harm6 | -24..24 | 24 | 0 |  |
| `60 00 02 7A` | modfx-harmonist-v2-harm7 | -24..24 | 24 | 0 |  |
| `60 00 02 7B` | modfx-harmonist-v2-harm8 | -24..24 | 24 | 0 |  |
| `60 00 02 7C` | modfx-harmonist-v2-harm9 | -24..24 | 24 | 0 |  |
| `60 00 02 7D` | modfx-harmonist-v2-harm10 | -24..24 | 24 | 0 |  |
| `60 00 02 7E` | modfx-harmonist-v2-harm11 | -24..24 | 24 | 0 |  |
| `60 00 02 7F` | modfx-harmonist-v2-harm12 | -24..24 | 24 | 0 |  |
| `60 00 03 00` | modfx-humanizer-mode | 0..1 | 0 | 1 | 0=PICKING; 1=AUTO |
| `60 00 03 01` | modfx-humanizer-vowel1 | 0..4 | 0 | 0 |  |
| `60 00 03 02` | modfx-humanizer-vowel2 | 0..4 | 0 | 2 |  |
| `60 00 03 03` | modfx-humanizer-sens | 0..100 | 0 | 50 |  |
| `60 00 03 04` | modfx-humanizer-rate | 0..100 | 0 | 80 |  |
| `60 00 03 05` | modfx-humanizer-depth | 0..100 | 0 | 100 |  |
| `60 00 03 06` | modfx-humanizer-manual | 0..100 | 0 | 50 |  |
| `60 00 03 07` | modfx-humanizer-level | 0..100 | 0 | 100 |  |
| `60 00 03 08` | modx-enhancer-sens | 0..100 | 0 | 0 |  |
| `60 00 03 09` | modx-enhancer-low | 0..100 | 0 | 0 |  |
| `60 00 03 0A` | modx-enhancer-high | 0..100 | 0 | 0 |  |
| `60 00 03 0B` | modx-enhancer-low-freq | 0..6 | 0 | 0 |  |
| `60 00 03 0C` | modx-enhancer-high-freq | 0..10 | 0 | 0 |  |
| `60 00 03 0D` | modfx-basssimulator-type | 0..6 | 0 | 0 | 0=PAS->ACT; 1=ACT->PAS; 2=SGL->HUM; 3=HUM->SGL; 4=SLD->HLW; 5=SGL->AC; 6=HUM->AC |
| `60 00 03 0E` | modfx-basssimulator-low | -50..50 | 50 | 0 |  |
| `60 00 03 0F` | modfx-basssimulator-high | -50..50 | 50 | 0 |  |
| `60 00 03 10` | modfx-basssimulator-level | 0..100 | 0 | 0 |  |
| `60 00 03 11` | modfx-basssimulator-body | 0..100 | 0 | 0 |  |
| `60 00 03 12` | modfx-defretter-tone | -50..50 | 50 | 0 |  |
| `60 00 03 13` | modfx-defretter-sens | 0..100 | 0 | 50 |  |
| `60 00 03 14` | modfx-defretter-attack | 0..100 | 0 | 70 |  |
| `60 00 03 15` | p95 | 0..100 | 0 | 0 |  |
| `60 00 03 16` | p96 | 0..100 | 0 | 50 |  |
| `60 00 03 17` | modfx-defretter-effect-level | 0..100 | 0 | 100 |  |
| `60 00 03 18` | modfx-defretter-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 03 19` | modfx-basssynth-wave | 0..1 | 0 | 0 | 0=SAW; 1=SQUARE |
| `60 00 03 1A` | modfx-basssynth-cutoff | 0..100 | 0 | 50 |  |
| `60 00 03 1B` | modfx-basssynth-resonance | 0..100 | 0 | 70 |  |
| `60 00 03 1C` | modfx-basssynth-filter-sens | 0..100 | 0 | 50 |  |
| `60 00 03 1D` | modfx-basssynth-filter-decay | 0..100 | 0 | 10 |  |
| `60 00 03 1E` | modfx-basssynth-filter-depth | 0..100 | 0 | 50 |  |
| `60 00 03 1F` | modfx-basssynth-synth-level | 0..100 | 0 | 50 |  |
| `60 00 03 20` | modfx-basssynth-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 03 21` | modfx-autowah-mode | 0..1 | 0 | 1 |  |
| `60 00 03 22` | modfx-autowah-freq | 0..100 | 0 | 35 |  |
| `60 00 03 23` | modfx-autowah-peak | 0..100 | 0 | 50 |  |
| `60 00 03 24` | modfx-autowah-rate | 0..100 | 0 | 50 |  |
| `60 00 03 25` | modfx-autowah-depth | 0..100 | 0 | 60 |  |
| `60 00 03 26` | modfx-autowah-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 03 27` | modfx-autowah-effect-level | 0..100 | 0 | 50 |  |
| `60 00 03 28` | modfx-pedalwah-type | 0..5 | 0 | 0 | 0=CRY WAH; 1=VO WAH; 2=FAT WAH; 3=LIGHT WAH; 4=BASS WAH; 5=RESO WAH |
| `60 00 03 29` | modfx-pedalwah-pedal-pos | 0..100 | 0 | 100 |  |
| `60 00 03 2A` | modfx-pedalwah-pedal-min | 0..100 | 0 | 0 |  |
| `60 00 03 2B` | modfx-pedalwah-pedal-max | 0..100 | 0 | 100 |  |
| `60 00 03 2C` | modfx-pedalwah-effect-level | 0..100 | 0 | 100 |  |
| `60 00 03 2D` | modfx-pedalwah-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 03 2E` | modfx-heavyoct-1oct-level | 0..100 | 0 | 50 |  |
| `60 00 03 2F` | modfx-heavyoct-2cot-level | 0..100 | 0 | 0 |  |
| `60 00 03 30` | modfx-heavyoct-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 03 31` | modfx-slicer-pattern | 0..19 | 0 | 0 |  |
| `60 00 03 32` | modfx-slicer-rate | 0..100 | 0 | 50 |  |
| `60 00 03 33` | modfx-slicer-trigger-sens | 0..100 | 0 | 50 |  |
| `60 00 03 34` | modfx-slicer-effect-level | 0..100 | 0 | 50 |  |
| `60 00 03 35` | modfx-slicer-direct-mix | 0..100 | 0 | 0 |  |

### FxDetail(2)

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 04 00` | modfx-chorus-xover-freq | 0..16 | 0 | 6 |  |
| `60 00 04 01` | modfx-chorus-low-rate | 0..100 | 0 | 35 |  |
| `60 00 04 02` | modfx-chorus-low-depth | 0..100 | 0 | 35 |  |
| `60 00 04 03` | modfx-chorus-low-pre-delay | 0..80 | 0 | 6 |  |
| `60 00 04 04` | modfx-chorus-low-level | 0..100 | 0 | 15 |  |
| `60 00 04 05` | modfx-chorus-high-rate | 0..100 | 0 | 25 |  |
| `60 00 04 06` | modfx-chorus-high-depth | 0..100 | 0 | 48 |  |
| `60 00 04 07` | modfx-chorus-high-pre-delay | 0..80 | 0 | 3 |  |
| `60 00 04 08` | modfx-chorus-high-level | 0..100 | 0 | 72 |  |
| `60 00 04 09` | modfx-chorus-direct-mix | 0..100 | 0 | 85 |  |
| `60 00 04 0A` | modfx-flanger-rate | 0..100 | 0 | 24 |  |
| `60 00 04 0B` | modfx-flanger-depth | 0..100 | 0 | 58 |  |
| `60 00 04 0C` | modfx-flanger-manual | 0..100 | 0 | 55 |  |
| `60 00 04 0D` | modfx-flanger-resonance | 0..100 | 0 | 80 |  |
| `60 00 04 0F` | modfx-flanger-low-cut | 0..10 | 0 | 6 |  |
| `60 00 04 10` | modfx-flanger-effect-level | 0..100 | 0 | 50 |  |
| `60 00 04 11` | modfx-flanger-direct-mix | 0..100 | 0 | 15 |  |
| `60 00 04 12` | modfx-phaser-type | 0..3 | 0 | 0 | 0=4STAGE; 1=8STAGE; 2=12STAGE; 3=BiPHASE |
| `60 00 04 13` | modfx-phaser-rate | 0..100 | 0 | 70 |  |
| `60 00 04 14` | modfx-phaser-depth | 0..100 | 0 | 40 |  |
| `60 00 04 15` | modfx-phaser-manual | 0..100 | 0 | 55 |  |
| `60 00 04 16` | modfx-phaser-resonance | 0..100 | 0 | 0 |  |
| `60 00 04 17` | modfx-phaser-step-rate | -1..100 | 1 | -1 |  |
| `60 00 04 18` | modfx-phaser-effect-level | 0..100 | 0 | 100 |  |
| `60 00 04 19` | modfx-phaser-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 04 1A` | modfx-univ-rate | 0..100 | 0 | 70 |  |
| `60 00 04 1B` | modfx-univ-depth | 0..100 | 0 | 60 |  |
| `60 00 04 1C` | modfx-univ-level | 0..100 | 0 | 100 |  |
| `60 00 04 1D` | modfx-tremolo-wave-shape | 0..100 | 0 | 70 |  |
| `60 00 04 1E` | modfx-tremolo-rate | 0..100 | 0 | 85 |  |
| `60 00 04 1F` | modfx-tremolo-depth | 0..100 | 0 | 65 |  |
| `60 00 04 20` | modfx-tremolo-level | 0..100 | 0 | 50 |  |
| `60 00 04 21` | modfx-vibrato-rate | 0..100 | 0 | 80 |  |
| `60 00 04 22` | modfx-vibrato-depth | 0..100 | 0 | 45 |  |
| `60 00 04 23` | modfx-vibrato-level | 0..100 | 0 | 50 |  |
| `60 00 04 24` | modfx-rotary-rate | 0..100 | 0 | 85 |  |
| `60 00 04 25` | modfx-rotary-depth | 0..100 | 0 | 60 |  |
| `60 00 04 26` | modfx-rotary-level | 0..100 | 0 | 50 |  |
| `60 00 04 27` | modfx-ringmod-mode | 0..1 | 0 | 0 | 0=NORMAL; 1=INTELLIGENT |
| `60 00 04 28` | modfx-ringmod-freq | 0..100 | 0 | 50 |  |
| `60 00 04 29` | modfx-ringmod-effect-level | 0..100 | 0 | 100 |  |
| `60 00 04 2A` | modfx-ringmod-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 04 2B` | modfx-slowgear-sens | 0..100 | 0 | 45 |  |
| `60 00 04 2C` | modfx-slowgear-rise-time | 0..100 | 0 | 50 |  |
| `60 00 04 2D` | modfx-slowgear-level | 0..100 | 0 | 60 |  |
| `60 00 04 2E` | modfx-twah-mode | 0..1 | 0 | 0 |  |
| `60 00 04 2F` | modfx-twah-polar | 0..1 | 0 | 1 |  |
| `60 00 04 30` | modfx-twah-sens | 0..100 | 0 | 50 |  |
| `60 00 04 31` | modfx-twah-freq | 0..100 | 0 | 50 |  |
| `60 00 04 32` | modfx-twah-peak | 0..100 | 0 | 80 |  |
| `60 00 04 33` | modfx-twah-direct-mix | 0..100 | 0 | 10 |  |
| `60 00 04 34` | modfx-twah-effect-level | 0..100 | 0 | 50 |  |
| `60 00 04 35` | modfx-geq-31hz | -20..20 | 20 | 0 |  |
| `60 00 04 36` | modfx-geq-62hz | -20..20 | 20 | 0 |  |
| `60 00 04 37` | modfx-geq-125hz | -20..20 | 20 | 0 |  |
| `60 00 04 38` | modfx-geq-250hz | -20..20 | 20 | 0 |  |
| `60 00 04 39` | modfx-geq-500hz | -20..20 | 20 | 0 |  |
| `60 00 04 3A` | modfx-geq-1khz | -20..20 | 20 | 0 |  |
| `60 00 04 3B` | modfx-geq-2khz | -20..20 | 20 | 0 |  |
| `60 00 04 3C` | modfx-geq-4khz | -20..20 | 20 | 0 |  |
| `60 00 04 3D` | modfx-geq-8khz | -20..20 | 20 | 0 |  |
| `60 00 04 3E` | modfx-geq-16khz | -20..20 | 20 | 0 |  |
| `60 00 04 3F` | modfx-geq-level | -20..20 | 20 | 0 |  |
| `60 00 04 40` | modfx-peq-low-cut | 0..17 | 0 | 0 |  |
| `60 00 04 41` | modfx-peq-low-gain | -20..20 | 20 | 0 |  |
| `60 00 04 42` | modfx-peq-low-mid-freq | 0..27 | 0 | 13 |  |
| `60 00 04 43` | modfx-peq-low-mid-q | 0..5 | 0 | 1 |  |
| `60 00 04 44` | modfx-peq-low-mid-gain | -20..20 | 20 | 0 |  |
| `60 00 04 45` | modfx-peq-high-mid-freq | 0..27 | 0 | 23 |  |
| `60 00 04 46` | modfx-peq-high-mid-q | 0..5 | 0 | 1 |  |
| `60 00 04 47` | modfx-peq-high-mid-gain | -20..20 | 20 | 0 |  |
| `60 00 04 48` | modfx-peq-high-gain | -20..20 | 20 | 0 |  |
| `60 00 04 49` | modfx-peq-high-cut | 0..14 | 0 | 14 |  |
| `60 00 04 4A` | modfx-peq-level | -20..20 | 20 | 0 |  |
| `60 00 04 4B` | modfx-octave-1oct-level | 0..100 | 0 | 100 |  |
| `60 00 04 4C` | modfx-octave-2oct-level | 0..100 | 0 | 0 |  |
| `60 00 04 4D` | modfx-octave-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 04 4E` | modfx-pshift-voice | 0..1 | 0 | 0 | 0=1VOICE; 1=2VOICE |
| `60 00 04 4F` | modfx-pshift-mode1 | 0..3 | 0 | 1 |  |
| `60 00 04 50` | modfx-pshift-pitch1 | -24..24 | 24 | 0 |  |
| `60 00 04 51` | modfx-pshift-fine1 | -50..50 | 50 | 10 |  |
| `60 00 04 52` | modfx-pshift-pre-delay1 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 04 54` | modfx-pshift-level1 | 0..100 | 0 | 70 |  |
| `60 00 04 55` | modfx-pshift-mode2 | 0..3 | 0 | 1 |  |
| `60 00 04 56` | modfx-pshift-pitch2 | -24..24 | 24 | 0 |  |
| `60 00 04 57` | modfx-pshift-fine2 | -50..50 | 50 | -10 |  |
| `60 00 04 58` | modfx-pshift-pre-delay2 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 04 5A` | modfx-pshift-level2 | 0..100 | 0 | 70 |  |
| `60 00 04 5B` | modfx-pshift-feedback | 0..100 | 0 | 0 |  |
| `60 00 04 5C` | modfx-pshift-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 04 5D` | modfx-harmonist-voice | 0..1 | 0 | 1 | 0=1VOICE; 1=2VOICE |
| `60 00 04 5E` | modfx-harmonist-harmony1 | 0..29 | 0 | 12 |  |
| `60 00 04 5F` | modfx-harmonist-pre-delay1 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 04 61` | modfx-harmonist-level1 | 0..100 | 0 | 70 |  |
| `60 00 04 62` | modfx-harmonist-harmony2 | 0..29 | 0 | 7 |  |
| `60 00 04 63` | modfx-harmonist-pre-delay2 | 0..300 | 0 | 0 | 2 bytes (14-bit, MSB first).  |
| `60 00 04 65` | modfx-harmonist-level2 | 0..100 | 0 | 80 |  |
| `60 00 04 66` | modfx-harmonist-feedback | 0..100 | 0 | 0 |  |
| `60 00 04 67` | modfx-harmonist-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 04 68` | modfx-harmonist-v1-harm1 | -24..24 | 24 | 0 |  |
| `60 00 04 69` | modfx-harmonist-v1-harm2 | -24..24 | 24 | 0 |  |
| `60 00 04 6A` | modfx-harmonist-v1-harm3 | -24..24 | 24 | 0 |  |
| `60 00 04 6B` | modfx-harmonist-v1-harm4 | -24..24 | 24 | 0 |  |
| `60 00 04 6C` | modfx-harmonist-v1-harm5 | -24..24 | 24 | 0 |  |
| `60 00 04 6D` | modfx-harmonist-v1-harm6 | -24..24 | 24 | 0 |  |
| `60 00 04 6E` | modfx-harmonist-v1-harm7 | -24..24 | 24 | 0 |  |
| `60 00 04 6F` | modfx-harmonist-v1-harm8 | -24..24 | 24 | 0 |  |
| `60 00 04 70` | modfx-harmonist-v1-harm9 | -24..24 | 24 | 0 |  |
| `60 00 04 71` | modfx-harmonist-v1-harm10 | -24..24 | 24 | 0 |  |
| `60 00 04 72` | modfx-harmonist-v1-harm11 | -24..24 | 24 | 0 |  |
| `60 00 04 73` | modfx-harmonist-v1-harm12 | -24..24 | 24 | 0 |  |
| `60 00 04 74` | modfx-harmonist-v2-harm1 | -24..24 | 24 | 0 |  |
| `60 00 04 75` | modfx-harmonist-v2-harm2 | -24..24 | 24 | 0 |  |
| `60 00 04 76` | modfx-harmonist-v2-harm3 | -24..24 | 24 | 0 |  |
| `60 00 04 77` | modfx-harmonist-v2-harm4 | -24..24 | 24 | 0 |  |
| `60 00 04 78` | modfx-harmonist-v2-harm5 | -24..24 | 24 | 0 |  |
| `60 00 04 79` | modfx-harmonist-v2-harm6 | -24..24 | 24 | 0 |  |
| `60 00 04 7A` | modfx-harmonist-v2-harm7 | -24..24 | 24 | 0 |  |
| `60 00 04 7B` | modfx-harmonist-v2-harm8 | -24..24 | 24 | 0 |  |
| `60 00 04 7C` | modfx-harmonist-v2-harm9 | -24..24 | 24 | 0 |  |
| `60 00 04 7D` | modfx-harmonist-v2-harm10 | -24..24 | 24 | 0 |  |
| `60 00 04 7E` | modfx-harmonist-v2-harm11 | -24..24 | 24 | 0 |  |
| `60 00 04 7F` | modfx-harmonist-v2-harm12 | -24..24 | 24 | 0 |  |
| `60 00 05 00` | modfx-humanizer-mode | 0..1 | 0 | 1 | 0=PICKING; 1=AUTO |
| `60 00 05 01` | modfx-humanizer-vowel1 | 0..4 | 0 | 0 |  |
| `60 00 05 02` | modfx-humanizer-vowel2 | 0..4 | 0 | 2 |  |
| `60 00 05 03` | modfx-humanizer-sens | 0..100 | 0 | 50 |  |
| `60 00 05 04` | modfx-humanizer-rate | 0..100 | 0 | 80 |  |
| `60 00 05 05` | modfx-humanizer-depth | 0..100 | 0 | 100 |  |
| `60 00 05 06` | modfx-humanizer-manual | 0..100 | 0 | 50 |  |
| `60 00 05 07` | modfx-humanizer-level | 0..100 | 0 | 100 |  |
| `60 00 05 08` | modx-enhancer-sens | 0..100 | 0 | 0 |  |
| `60 00 05 09` | modx-enhancer-low | 0..100 | 0 | 0 |  |
| `60 00 05 0A` | modx-enhancer-high | 0..100 | 0 | 0 |  |
| `60 00 05 0B` | modx-enhancer-low-freq | 0..6 | 0 | 0 |  |
| `60 00 05 0C` | modx-enhancer-high-freq | 0..10 | 0 | 0 |  |
| `60 00 05 0D` | modfx-basssimulator-type | 0..6 | 0 | 0 | 0=PAS->ACT; 1=ACT->PAS; 2=SGL->HUM; 3=HUM->SGL; 4=SLD->HLW; 5=SGL->AC; 6=HUM->AC |
| `60 00 05 0E` | modfx-basssimulator-low | -50..50 | 50 | 0 |  |
| `60 00 05 0F` | modfx-basssimulator-high | -50..50 | 50 | 0 |  |
| `60 00 05 10` | modfx-basssimulator-level | 0..100 | 0 | 0 |  |
| `60 00 05 11` | modfx-basssimulator-body | 0..100 | 0 | 0 |  |
| `60 00 05 12` | modfx-defretter-tone | -50..50 | 50 | 0 |  |
| `60 00 05 13` | modfx-defretter-sens | 0..100 | 0 | 50 |  |
| `60 00 05 14` | modfx-defretter-attack | 0..100 | 0 | 70 |  |
| `60 00 05 15` | p95 | 0..100 | 0 | 0 |  |
| `60 00 05 16` | p96 | 0..100 | 0 | 50 |  |
| `60 00 05 17` | modfx-defretter-effect-level | 0..100 | 0 | 100 |  |
| `60 00 05 18` | modfx-defretter-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 05 19` | modfx-basssynth-wave | 0..1 | 0 | 0 | 0=SAW; 1=SQUARE |
| `60 00 05 1A` | modfx-basssynth-cutoff | 0..100 | 0 | 50 |  |
| `60 00 05 1B` | modfx-basssynth-resonance | 0..100 | 0 | 70 |  |
| `60 00 05 1C` | modfx-basssynth-filter-sens | 0..100 | 0 | 50 |  |
| `60 00 05 1D` | modfx-basssynth-filter-decay | 0..100 | 0 | 10 |  |
| `60 00 05 1E` | modfx-basssynth-filter-depth | 0..100 | 0 | 50 |  |
| `60 00 05 1F` | modfx-basssynth-synth-level | 0..100 | 0 | 50 |  |
| `60 00 05 20` | modfx-basssynth-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 05 21` | modfx-autowah-mode | 0..1 | 0 | 1 |  |
| `60 00 05 22` | modfx-autowah-freq | 0..100 | 0 | 35 |  |
| `60 00 05 23` | modfx-autowah-peak | 0..100 | 0 | 50 |  |
| `60 00 05 24` | modfx-autowah-rate | 0..100 | 0 | 50 |  |
| `60 00 05 25` | modfx-autowah-depth | 0..100 | 0 | 60 |  |
| `60 00 05 26` | modfx-autowah-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 05 27` | modfx-autowah-effect-level | 0..100 | 0 | 50 |  |
| `60 00 05 28` | modfx-pedalwah-type | 0..5 | 0 | 0 | 0=CRY WAH; 1=VO WAH; 2=FAT WAH; 3=LIGHT WAH; 4=BASS WAH; 5=RESO WAH |
| `60 00 05 29` | modfx-pedalwah-pedal-pos | 0..100 | 0 | 100 |  |
| `60 00 05 2A` | modfx-pedalwah-pedal-min | 0..100 | 0 | 0 |  |
| `60 00 05 2B` | modfx-pedalwah-pedal-max | 0..100 | 0 | 100 |  |
| `60 00 05 2C` | modfx-pedalwah-effect-level | 0..100 | 0 | 100 |  |
| `60 00 05 2D` | modfx-pedalwah-direct-mix | 0..100 | 0 | 0 |  |
| `60 00 05 2E` | modfx-heavyoct-1oct-level | 0..100 | 0 | 50 |  |
| `60 00 05 2F` | modfx-heavyoct-2cot-level | 0..100 | 0 | 0 |  |
| `60 00 05 30` | modfx-heavyoct-direct-mix | 0..100 | 0 | 100 |  |
| `60 00 05 31` | modfx-slicer-pattern | 0..19 | 0 | 0 |  |
| `60 00 05 32` | modfx-slicer-rate | 0..100 | 0 | 50 |  |
| `60 00 05 33` | modfx-slicer-trigger-sens | 0..100 | 0 | 50 |  |
| `60 00 05 34` | modfx-slicer-effect-level | 0..100 | 0 | 50 |  |
| `60 00 05 35` | modfx-slicer-direct-mix | 0..100 | 0 | 0 |  |

### DelayDetail

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 06 00` | modfx2-delay-delaytime | 1..2000 | 0 | 400 | 2 bytes (14-bit, MSB first).  |
| `60 00 06 02` | modfx2-delay-feedback | 0..100 | 0 | 22 |  |
| `60 00 06 03` | modfx2-delay-highcut | 0..14 | 0 | 10 |  |
| `60 00 06 04` | modfx2-delay-effectlevel | 0..120 | 0 | 50 |  |
| `60 00 06 05` | modfx2-delay-directmix | 0..100 | 0 | 100 |  |
| `60 00 06 06` | p06 | 0..100 | 0 | 50 |  |
| `60 00 06 07` | p07 | 1..1000 | 0 | 100 | 2 bytes (14-bit, MSB first).  |
| `60 00 06 09` | p09 | 0..100 | 0 | 22 |  |
| `60 00 06 0A` | p0A | 0..14 | 0 | 10 |  |
| `60 00 06 0B` | p0B | 0..120 | 0 | 50 |  |
| `60 00 06 0C` | p0C | 1..1000 | 0 | 400 | 2 bytes (14-bit, MSB first).  |
| `60 00 06 0E` | p0E | 0..100 | 0 | 22 |  |
| `60 00 06 0F` | p0F | 0..14 | 0 | 10 |  |
| `60 00 06 10` | p10 | 0..120 | 0 | 50 |  |
| `60 00 06 11` | modfx2-delay-modrate | 0..100 | 0 | 40 |  |
| `60 00 06 12` | modfx2-delay-moddepth | 0..100 | 0 | 55 |  |
| `60 00 06 13` | modfx2-delay-range | 0..1 | 0 | 1 |  |
| `60 00 06 14` | modfx2-delay-filter | 0..1 | 0 | 0 |  |
| `60 00 06 15` | modfx2-delay-feedbackphase | 0..1 | 0 | 0 |  |
| `60 00 06 16` | modfx2-delay-delayphase | 0..1 | 0 | 0 |  |
| `60 00 06 17` | modfx2-delay-mod-sw | 0..1 | 0 | 0 |  |

### ReverbDetail

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 06 20` | fx2-tap-time | 1..100 | -1 | 30 |  |
| `60 00 06 21` | modfx2-reverb-predelay | 0..500 | 0 | 10 | 2 bytes (14-bit, MSB first).  |
| `60 00 06 23` | modfx2-reverb-lowcut | 0..17 | 0 | 14 |  |
| `60 00 06 24` | modfx2-reverb-highcut | 0..14 | 0 | 8 |  |
| `60 00 06 25` | modfx2-reverb-density | 0..10 | 0 | 8 |  |
| `60 00 06 26` | modfx2-reverb-effectlevel | 0..100 | 0 | 35 |  |
| `60 00 06 27` | modfx2-reverb-directmix | 0..100 | 0 | 100 |  |
| `60 00 06 28` | modfx2-reverb-color | 0..100 | 0 | 100 |  |

### NsDetail

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 06 30` | ns-sw | 0..1 | 0 | 0 |  |
| `60 00 06 31` | ns-threshold | 0..100 | 0 | 5 |  |
| `60 00 06 32` | ns-release | 0..100 | 0 | 50 |  |

### SendReturn

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 06 34` | panel-effects-loop | 0..1 | 0 | 1 |  |

### Master

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `60 00 06 40` | modfx-harmonist-master-key | 0..11 | 0 | 0 |  |
| `60 00 06 41` | p01 | 0..100 | 0 | 100 |  |

### PanelKnob

| Addr | Param | Range | ofs | init | Values / note |
|---|---|---|---|---|---|
| `7F 01 01 10` | COMP | 0..101 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x20; 0 = effect OFF, 1..101 = effect ON at level 0..100 |
| `7F 01 01 11` | DRIVE | 0..101 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x21; 0 = effect OFF, 1..101 = effect ON at level 0..100 |
| `7F 01 01 12` | TYPE | 0..2 | 0 |  | 0=VINTAGE; 1=FLAT; 2=MODERN — panel knob: live write, mirrors Temporary%Knob 0x22 |
| `7F 01 01 13` | GAIN | 0..100 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x23 |
| `7F 01 01 14` | VOLUME | 0..100 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x24 |
| `7F 01 01 15` | DRYLEVEL | 0..101 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x25; 0 = effect OFF, 1..101 = effect ON at level 0..100 |
| `7F 01 01 16` | BASS | 0..100 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x26 |
| `7F 01 01 17` | LOWMID | 0..100 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x27 |
| `7F 01 01 18` | HIGHMID | 0..100 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x28 |
| `7F 01 01 19` | TREBLE | 0..100 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x29 |
| `7F 01 01 1A` | FX1 | 0..101 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x2A; 0 = effect OFF, 1..101 = effect ON at level 0..100 |
| `7F 01 01 1B` | FX2 | 0..101 | 0 |  | panel knob: live write, mirrors Temporary%Knob 0x2B; 0 = effect OFF, 1..101 = effect ON at level 0..100 |

## Appendix B: Change log

- **1.0 (2026-11-28):** first version. Built from BTS for KATANA BASS and the 12 captures in `messages/katana/bass110/`. 615 catalog entries.
  - Corrections against the repo:
    - the checksum is additive, not XOR
    - two bad-checksum frames in `setdrivecommands.midi`
    - one mislabeled frame in `setEQ.midi`
