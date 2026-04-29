---
title: "Product Brief Distillate: musicbyllm"
type: llm-distillate
source: "product-brief-musicbyllm.md"
created: "2026-04-11"
purpose: "Token-efficient context for downstream PRD creation"
---

# Product Brief Distillate: musicbyllm

## Product Identity

- **Name:** musicbyllm (working name, keep for now)
- **Type:** Open source platform — iOS mobile app + Bluetooth hardware bridge + community protocol library
- **License:** MIT (intentional — signals no lock-in to contributors, acquirers, and integrators; not AGPL or GPL)
- **Repo:** Public GitHub, not yet published; publishing is a Phase 1 action item
- **Current state:** Working Svelte SPA + Go backend proof-of-concept validates the core loop (prompt → LLM → SysEx → Katana Bass 110). Not the v1 product — the MVP that proves the concept.
- **v1 target:** iOS app + Bluetooth + Raspberry Pi Zero 2W tone co-processor + Boss Katana Bass 110 fully supported

---

## The Core Problem (Three Layers)

1. **Proprietary software is broken:** Boss Tone Studio has documented installation failures, version mismatches, desktop-only, no mobile. Line6 has a history of software abandonment. Musicians have already built open source workarounds (katana-midi-bridge, FX FloorBoard) out of frustration.
2. **Preset bank scarcity (4–20 slots):** Artificial business decision, not technical limit. Creates "tone curation anxiety" — musicians stop experimenting because new ideas require deleting existing ones.
3. **No closed-loop natural language interface:** Sophisticated users already ask ChatGPT for signal chains and copy by hand into proprietary software. This behavior is documented (YouTube, Reddit). Nobody has automated it end-to-end with hardware-safe output.

---

## Architecture (v1 Target)

- **iOS app (React Native):** All UX, LLM orchestration, preset management, setlist manager. React Native from day one for Android parity without separate codebase.
- **LLM integration:** BYOK (Bring Your Own Key) — user provides their own OpenAI / Anthropic / Gemini API key. No hosted backend for LLM in v1. Privacy message: "your data never touches our servers."
- **Device-bounded prompt construction:** Each supported device contributes its full parameter specification (effect types, valid ranges, bank structure) as LLM context. This is the mechanism that prevents hallucinated out-of-range values.
- **Validation layer (critical):** All LLM output is validated against device schema before any SysEx is transmitted. Parameter ranges clamped, unsupported effect types rejected, confirmation step before first-time sends. Eduardo has seen hallucination firsthand — GarageBand suggested non-existent settings; Katana attempted out-of-bounds values. RAG techniques are a candidate approach for v2.
- **Bluetooth:** iOS app → Bluetooth → Raspberry Pi Zero 2W (the "tone co-processor")
- **Raspberry Pi Zero 2W:** Runs device-agnostic MIDI daemon (Python). Receives validated configuration from app, translates to MIDI SysEx, sends over USB to modeler. Specs: 512MB RAM, quad-core Cortex-A53 @ 1GHz, Bluetooth 5.0, Wi-Fi. Full Linux (Raspberry Pi OS Lite). NOT MicroPython.
- **Preset storage:** Pi-side filesystem (not cloud). Hundreds of presets stored locally, pushed to modeler on demand. Solves bank scarcity without cloud dependency.
- **Current tech stack (prototype):** Python (pedal daemon), Go (HTTP backend), Svelte SPA (frontend), pytest (tests), systemd (daemon)

---

## Primary Buyer Persona

- **The Multi-Gear Hobbyist**
- Owns 2–4 mid-tier modelers ($200–$400 each): Boss Katana, Line6 Pod Express, Positive Grid Spark, Fender Mustang, Zoom
- Already spending $20–$150 on aftermarket accessories (AirStep footswitch is the canonical example)
- Uses AI tools in other parts of life — not afraid of LLMs
- Frustrated by proprietary software silos and the bank slot decision overhead
- Does NOT need to understand signal chains — wants to describe what they want and hear it
- NOT a professional (pros use high-end gear with better native software)
- NOT a pure beginner (they won't add a Raspberry Pi to their rig)
- Eduardo himself is the archetypal buyer: two Katanas, AirStep that doesn't support the bass Katana, four bank slots, frustration with Boss Tone Studio

---

## Secondary and Aspirational Users

- **Cover band musician:** Plays live regularly, needs 20–40 tones per setlist, can't carry a laptop. Setlist manager + footswitch-advance is the primary value. A cover band = 3–5 units instead of one.
- **Gear content creators (YouTube/TikTok):** NOT a monetization target — a distribution channel. Seeding 10–20 reviewers before launch is the highest-leverage launch activity. They reach the primary buyer at scale with credibility.
- **Studio session musicians:** Clear ROI (10 seconds vs. 20 minutes per tone setup). A professional tier is a v2+ idea.
- **Live sound engineers:** Could remotely adjust tone from front-of-house. V2+ idea.

---

## v1 Feature Set (Must Have)

1. Natural language tone generation (core — everything else depends on this working reliably)
2. Device-bounded prompt construction per supported device
3. Configuration validation before SysEx transmission (no hardware corruption)
4. Visual signal chain display — pedal icons in sequence with settings shown
5. Educational tone cards — genre, artist references, why each element was chosen
6. Expanded preset storage (Pi filesystem, hundreds of banks)
7. Setlist manager — pre-load tones per song, footswitch-advance during gig
8. Boss Katana Bass 110 as first fully supported device
9. iOS app with React Native foundation (Android architecture from day one, shipping post-iOS)
10. Public GitHub repo with contributor guidelines and protocol library structure

---

## v2 Features (Validated Demand, Not v1)

- Android app (architecture laid in v1, shipping after iOS proves out)
- Second supported device (first community contribution milestone — don't build it, let someone contribute it)
- Setlist as shareable social object (export/import, community sharing)
- Netflix-style curated tone discovery tab
- Venue-aware tone adjustment ("describe the room" prompting formalized as a named feature)
- Bandleader mode: one app pushes tones to all band members' devices simultaneously (cover bands, 3-5 units per sale)
- RAG-based device knowledge retrieval (replaces static parameter spec injection)

---

## v3+ / Deferred Ideas (Do Not Reintroduce Without Signal)

- **DAW plugin (VST/AU):** Interesting but doubles the platform scope. Needs demand signal first.
- **Community cloud / preset sharing infrastructure:** Requires hosting cost. Explicitly out of scope until revenue supports it.
- **Session musician tone pack marketplace (70/30 split):** Good long-term idea. Needs community first.
- **Music retailer demo station (B2B kiosk):** Different sales motion entirely. Not a side project play.
- **Sound engineer remote control:** Reframes the buyer — separate product positioning decision.
- **Gear reviewer benchmark suite:** Distribution tactic, not a product feature. Use organically.

---

## Business Model

- **Software:** MIT open source, free forever
- **Hardware (Phase 2+):** Assembled tone co-processor unit + DIY kit. Target retail ~$99–149 (mirrors AirStep price point). BOM estimate: $30–60 (Pi Zero 2W + MIDI interface + enclosure + components).
- **Donations:** GitHub Sponsors / Open Collective from day one
- **Kickstarter:** Phase 2 trigger — after prototype validation and community formation. Design the hardware SKU and BOM now so the campaign can be opened quickly when ready.
- **Unit economics note:** Minimum viable production run of 50–100 units needed for acceptable margins. Capital requirement before revenue.
- **NOT pursuing:** VC funding, hosted SaaS subscription, closed commercial product (at this time — see Open Questions)

---

## Open Source Strategy

- **Protocol library = the moat:** Community reverse-engineers SysEx specs for each device. Cannot be replicated by a single closed competitor. Grows faster with community than alone.
- **Firmware update risk → community fire drill:** When Boss breaks SysEx in a firmware update, it's a GitHub issue resolved in days by someone who owns the device. Not a business crisis.
- **Fork risk:** Real — a contributor could fork and become the canonical version. Mitigation: be the most present, most trusted maintainer. Hard 10hrs/week time limit for Eduardo is a design constraint, not a compromise.
- **"Protocol Pioneer" contributor program:** Attribution in app and repo for each new device added. Social incentive for embedded audio developers to contribute reverse-engineering work.
- **MIT license note for acquisition:** Under MIT, code is free to anyone. What gets acquired is the community, brand, and protocol library — not the code itself. The acquisition scenario is speculative and not a primary strategy. Eduardo plans a separate session to decide OSS vs. private/acquisition before publishing the repo.

---

## Competitive Landscape

| Product | Approach | Gap |
|---|---|---|
| Positive Grid SparkAI | AI tone gen via natural language, Spark hardware only, Feb 2025 | Locked to Spark; no other devices; closed ecosystem |
| XSonic AirStep | Universal Bluetooth MIDI footswitch controller | No AI, no tone generation — pure controller; doesn't support all devices (not Katana Bass) |
| katana-midi-bridge (OSS) | Community SysEx tool for Boss Katana | No AI, no mobile, command-line only, dormant maintenance |
| Boss Tone Studio | Official Katana preset editor | Widely hated: installation failures, desktop-only, no AI |
| Line6 HX Edit / Helix | High-end modeler companion app | $1,200–1,700 price point; not the target market |
| Neural DSP Quad Cortex | High-end modeler with cloud ecosystem | Same — pro segment, not hobbyist |

**Key insight:** SparkAI validates the market accepts AI tone generation. Its existence is not a threat — it leaves 90%+ of modeler owners unserved. musicbyllm's positioning: "SparkAI for every device you already own."

---

## Market Context

- Guitar multi-effects processor market: $482.7M (2024) → $829.5M (2033) at 6.1% CAGR
- Broader amps & effects: ~$2.5B (2025)
- 2025: first year amp modelers outsold traditional amplifiers on Reverb — hobbyist audience has fully converted to digital
- Boss Katana series: 1M+ units sold globally (estimated); most active modeler community on Reddit
- AirStep retail: $99–149 — proves aftermarket hardware spend in this segment
- Amateur musicians: majority of unit volume; fastest-growing sub-segment

---

## Key Risks (Acknowledged)

| Risk | Severity | Mitigation |
|---|---|---|
| Manufacturer firmware update breaks SysEx | High | Community fire drill model; open source fixes faster |
| Live performance reliability (venue Wi-Fi unreliable) | High | Bluetooth-first architecture avoids Wi-Fi dependency for tone push; investigate direct BT pairing without router |
| LLM hallucinated SysEx corrupts presets | High | Device-bounded prompt construction + validation layer (v1 requirement, not optional) |
| Spouse veto / time overrun | High | Hard 10hrs/week limit is a product design constraint; software-first eliminates hardware fulfillment burden |
| Fork betrayal | Medium | Sustained community presence; be the most trusted name |
| Legal / DMCA from manufacturer | Medium | SysEx interoperability under DMCA § 1201 is defensible but costly to litigate; community-contributed protocols may provide legal separation |
| BOM trap at low volume | Medium | Deferred to Phase 2; Kickstarter pre-funds the production run |
| iOS App Store rejection | Medium | Investigate MIDI hardware accessory category precedents; iRig and AudioBus have navigated this |
| Market window closes (manufacturer adds AI natively) | Medium | 18–36 month window estimated; move in 2026 |
| BYOK perceived as a developer barrier | Low-Medium | Onboarding flow must make API key setup trivial; consider pre-configured key tiers if BYOK proves to be adoption blocker |

---

## Open Questions (Unresolved)

1. **OSS vs. private/acquisition strategy:** Eduardo has not decided whether to publish the repo as MIT open source or keep it private and pursue acquisition as the primary exit. A dedicated session is planned before code is published.
2. **Legal status of SysEx reverse engineering:** DMCA § 1201 interoperability exception is the likely defense, but no known precedent specifically covers MIDI SysEx for consumer audio hardware. Legal counsel recommended before publishing protocol specs commercially.
3. **Who is the second contributor?** The community bootstrap depends on finding embedded audio developers who own unsupported devices and care enough to reverse-engineer them. The Protocol Pioneer program is the plan — but it hasn't been validated.
4. **Live performance reliability architecture:** Bluetooth for tone push avoids venue Wi-Fi problems, but Bluetooth range and latency during performance needs testing. Direct Pi-to-phone pairing vs. router-mediated needs a decision.
5. **Preset memory UX:** "Hundreds of presets" stored on the Pi still requires the musician to select which one gets pushed to the device's active slot. The UX for managing a large local library needs design — this is not solved by storage alone.
6. **Validation layer implementation:** Device-bounded prompts are the approach, but the implementation (static spec injection vs. RAG) is an open engineering decision with significant complexity tradeoffs.
7. **Minimum time commitment:** Eduardo's stated constraint is ~10hrs/week. At what community size or revenue level does this become unsustainable? What's the "hand off to maintainers" trigger?

---

## Go-To-Market Sequence

1. **Now:** Validate iOS + Bluetooth + Pi architecture end-to-end with Katana Bass 110
2. **Pre-launch:** Search Reddit (r/BossKatana, r/bassguitar, r/guitar) for people manually doing LLM tone generation — those are the first 10 users
3. **Launch:** Publish GitHub repo with clear README, contributor guidelines, and the Protocol Pioneer program description
4. **First demo:** "I described Jaco Pastorius in one sentence and this happened" — short video, post to modeler subreddits and TalkBass
5. **Creator seeding:** Direct outreach to 10–20 gear reviewers with early access, no ask — let them cover it naturally
6. **Phase 2 trigger:** 500 stars + first external contribution → begin Kickstarter planning for tone co-processor hardware

---

## Eduardo's Personal Constraints (Context for PRD Scoping)

- Side project: ~10hrs/week hard limit
- Goal: modest revenue stream (family trips, not VC scale)
- Intrinsic motivation: misses working with embedded systems; this is also a creative outlet
- Averse to: hosted infrastructure costs, hardware fulfillment burden before validation, open-ended time commitments
- Prefers: software-first launch, community-driven growth, hardware as a later-stage add-on
