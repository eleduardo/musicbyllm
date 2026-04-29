---
stepsCompleted:
  - step-01-init
  - step-02-discovery
  - step-02b-vision
  - step-02c-executive-summary
  - step-03-success
  - step-04-journeys
  - step-05-domain (skipped)
  - step-06-innovation
  - step-07-project-type
  - step-08-scoping
  - step-09-functional
  - step-10-nonfunctional
  - step-11-polish
  - step-12-complete
status: complete
completedDate: 2026-04-28
inputDocuments:
  - _bmad-output/product-brief-musicbyllm.md
  - _bmad-output/product-brief-musicbyllm-distillate.md
briefCount: 2
researchCount: 0
brainstormingCount: 0
projectDocsCount: 0
workflowType: 'prd'
classification:
  projectType: mobile_app
  secondaryTypes:
    - iot_embedded
    - developer_tool
  domain: general
  complexity: medium-high
  projectContext: greenfield
---

# Product Requirements Document - musicbyllm

**Author:** Eduardo Solis
**Date:** 2026-04-11

## Executive Summary

musicbyllm is an open source platform that eliminates the configuration friction between a musician's intent and their amp modeler's output. The primary interface is an iOS app (React Native, Android-ready from day one): a musician describes a desired tone in natural language — artist, genre, mood, venue — and a validated configuration is loaded onto their modeler in under 10 seconds, without a laptop, without proprietary software, without sacrificing a bank slot. The tone co-processor — a Raspberry Pi Zero 2W that lives in the signal chain — receives the validated configuration via Bluetooth and translates it to MIDI SysEx. Preset storage on the Pi filesystem breaks the artificial 4–20 slot limit of factory banks. A setlist manager with footswitch-advance handles live performance without screen interaction.

Target user: the multi-gear hobbyist who owns 2–4 mid-tier modelers ($200–400 each), already spends on aftermarket accessories, uses AI tools in daily life, and is frustrated by proprietary software silos and bank slot decision overhead. Not a professional (pros have better native software). Not a pure beginner (they won't add a Raspberry Pi to their rig). Eduardo himself is the archetypal buyer.

The core problem is not software quality — it is that musicians are spending their limited practice time configuring hardware instead of playing. musicbyllm closes this loop: describe what you want, hear it in seconds.

### What Makes This Special

**Speed and frictionlessness.** The differentiation moment is "dude, look at this" — not a technical demo, a live reaction to watching a tone appear on an amp in seconds from a plain-language description. No cables to a computer. No Boss Tone Studio installation. No bank slot to sacrifice.

**Hardware-safe generation.** LLMs hallucinate. musicbyllm solves this at the prompt layer: every supported device contributes its full parameter specification as LLM context, and every generated configuration is validated against device bounds before any SysEx is transmitted. The output is always a valid, playable tone — never a corrupted preset.

**The community is the moat.** The open source protocol library — device-specific SysEx specs, parameter bounds, and bank structures — is community-maintained and grows faster than any single company can build. Every new device added by a contributor is a permanent expansion of the platform's reach that no closed competitor can replicate.

**Why now.** Advanced public LLMs, cheap unified APIs, and agentic orchestration modes have made this technically straightforward to build in 2026 in a way that wasn't true 18 months ago. The window is open, SparkAI has validated consumer acceptance of AI tone generation on one device, and 90%+ of modeler owners are unserved.

**One-sentence pitch:** "I can set up any modeler for any song I want, just using this pedal — and I can even store the sets in a bank."

## Project Classification

- **Project Type:** Mobile app (primary) + IoT/embedded (Raspberry Pi tone co-processor) + developer tool (open source protocol library)
- **Domain:** Consumer electronics / music technology — no regulated industry requirements; open legal questions around SysEx reverse engineering (DMCA § 1201)
- **Complexity:** Medium-high — hardware integration, Bluetooth, MIDI SysEx reliability, LLM validation layer, open source community bootstrap
- **Project Context:** Greenfield — a working proof-of-concept (Go backend + Svelte SPA) validates the core loop; v1 is a new build targeting iOS + Bluetooth + Pi co-processor + protocol library

## Success Criteria

### User Success

- **30-day retention:** A musician who installs musicbyllm and uses it at least once is still using it 30 days later. This is the primary signal that the product delivers lasting value, not just novelty.
- **First-try tone accuracy:** 80% of generated tones are accepted by the user on the first attempt without manual adjustment or regeneration. This defines "hardware-safe and useful" — not perfection, but reliable enough to trust.
- **Core loop completion:** A musician can go from describing a tone in plain language to hearing it on their Katana Bass 110 in under 10 seconds, on a device that has never been connected to a computer for configuration.

### Business Success

| Horizon | Metric | Target |
|---|---|---|
| Phase 1 (0–6 months) | GitHub stars | 500 |
| Phase 1 (0–6 months) | External PRs from contributors | First PR merged |
| Phase 1 (0–6 months) | Public posts by gear reviewers or community | 3+ |
| Phase 2 (6–18 months) | GitHub stars | 2,000+ |
| Phase 2 (6–18 months) | Devices in protocol library | 3+ |
| Phase 2 (6–18 months) | Kickstarter for tone co-processor | Funded |

**Side project sustainability signal:** Stars and PRs from contributors who aren't Eduardo. When external developers are finding the repo, opening PRs, and adding device support, the project has crossed from personal tool to community platform — and is worth continued investment.

### Technical Success

- Bluetooth → Pi → MIDI SysEx path completes tone load in under 10 seconds end-to-end
- Configuration validation layer produces zero hardware-corrupted presets across all generated tones
- Device-bounded prompt construction + schema validation catches and rejects out-of-range parameters before any SysEx is transmitted
- System operates reliably without venue Wi-Fi dependency (Bluetooth-first architecture)

## Product Scope & Phased Development

### MVP Strategy & Philosophy

**MVP Approach: Problem-Solving MVP with a Single Working Path.** musicbyllm is not pursuing a broad "many devices, many platforms, many features" launch. The MVP delivers one fully working end-to-end path — iOS app + Bluetooth + Pi co-processor + Boss Katana Bass 110 + setlist manager — and ships that *complete* before broadening. The product makes one promise (describe a tone in plain language, hear it on your amp in seconds) and the MVP must deliver that promise reliably, with hardware-safe generation, on real gear, at a real gig.

**Why this approach:**

- The differentiation is the experience, not the feature breadth. A working "dude, look at this" moment on one device beats a half-working demo on three.
- The community moat depends on contributors *trusting* the platform. A tightly scoped, polished MVP earns that trust faster than a sprawling beta.
- The validation question is "do hobbyists actually use this 30 days later," and that question only gets a meaningful answer if the MVP works reliably end-to-end.

### MVP — Minimum Viable Product (Phase 1)

The MVP delivers the core "describe it, hear it" loop end-to-end, on real hardware, without a laptop, plus live performance setlist management.

**Core User Journeys Supported:**

- Journey 1: The Multi-Gear Hobbyist — happy path tone generation
- Journey 2: The Multi-Gear Hobbyist — regeneration and recovery
- Journey 3: The Cover Band Musician — live performance with setlist
- Journey 4: First-Time Setup User — hardware onboarding (Katana Bass 110 only)
- Journey 5: The Protocol Pioneer — community contribution flow

**Must-Have Capabilities (MVP):**

| # | Capability | Why It Must Be in MVP |
|---|---|---|
| 1 | Natural language tone input + BYOK LLM integration (OpenAI, Anthropic, Gemini) | The product's core promise; without it, nothing else matters |
| 2 | Device-bounded prompt construction with Boss Katana Bass 110 parameter spec as LLM context | Required for the validation layer to function |
| 3 | Configuration validation layer (iOS-side and Pi-side) | Hardware-safe generation is the trust prerequisite — non-negotiable |
| 4 | Bluetooth iOS ↔ Raspberry Pi Zero 2W communication | The phone-as-brain architecture depends on this; Wi-Fi-free live performance requires it |
| 5 | Pi MIDI daemon: validated configuration → SysEx → USB to Katana Bass 110 | Without this the tone never reaches the amp |
| 6 | Pi-side preset storage with named presets, breaking the 4–20 slot factory limit | Solves the bank scarcity problem identified as one of the three core pain points |
| 7 | Setlist manager + footswitch-advance for live performance | Live performance value prop; prototype already exists in the Pi Python codebase |
| 8 | Boss Katana Bass 110 protocol library entry as the canonical reference implementation | Required for any other device contribution to make sense |
| 9 | Public GitHub repository with contributor guidelines | Community moat depends on this being in place at launch |
| 10 | iOS first-run setup and Bluetooth pairing flow | First-time setup journey collapses without this |

**Explicitly excluded from MVP:** Visual signal chain display and educational tone cards (v1.1); Android app (Phase 2); second device support (first community contribution milestone).

### Phase 2 — Growth (6–18 months)

- **Visual signal chain display** — pedal icons in sequence, settings shown
- **Educational tone cards** — explain what each element does and why it was chosen
- **Android app** — architecture is React Native from day one; ship after iOS validates
- **Second supported device** — first community contribution milestone (Protocol Pioneer)
- **Pi auto-update mechanism** — replace manual `git pull` workflow with automatic daemon and protocol library updates
- **Venue-aware tone prompting** — formalize "describe the room" as a named feature
- **Kickstarter for assembled tone co-processor unit** — Phase 2 trigger after community formation

### Phase 3 — Vision (18+ months)

- **20+ supported devices across 10+ manufacturers** in the protocol library
- **Bandleader mode** — one app pushes tones to all band members' devices simultaneously
- **Setlist as shareable social object** — export, import, community sharing
- **RAG-based device knowledge retrieval** — replaces static parameter spec injection
- **Netflix-style curated tone discovery tab**
- **Assembled hardware unit available for purchase** at retail

### Resource Requirements

- **Team size:** One developer (Eduardo)
- **Time budget:** ~10 hours per week, hard limit. This is a side project, not a full-time effort.
- **Implication:** Every MVP feature must justify itself against the 10hr/week budget. Anything that can be deferred to a community contributor or a post-MVP release should be.
- **No hardware fulfillment in MVP.** Users supply their own Raspberry Pi Zero 2W and components per the README. Kit and assembled-unit production is a Phase 2 / Kickstarter activity, not an MVP burden.

### Risk Mitigation Strategy

**Technical Risks:**

- **Live performance reliability (Bluetooth, Pi, MIDI path)** → Bluetooth-first architecture removes Wi-Fi dependency. Pre-loaded tones on the Pi mean a Bluetooth drop during a gig does not interrupt playback. End-to-end latency target ≤10s p95 enforced in tests.
- **LLM hallucinated SysEx corrupts presets** → Validation layer required at v1, not optional. Two-validator design (iOS + Pi) ensures defense in depth. Corruption rate target: 0.
- **Manufacturer firmware update breaks SysEx** → Community fire drill model. Open source resolves faster than closed alternatives. Track time-from-firmware-release-to-fix-merged as a community health metric.
- **Cross-stack validation complexity** → Mitigated by treating the protocol library as the single source of truth for both validators; both sides consume the same schema.

**Market Risks:**

- **Manufacturer adds AI natively** → 18–36 month estimated window. MVP timeline targets 0–6 months for community formation; first-mover advantage and OSS positioning are the structural defense.
- **Community fails to form (no second contributor)** → Phase 1 success criteria explicitly track "first external PR." Pre-launch creator seeding (10–20 gear reviewers) is the highest-leverage launch activity to seed the contributor pool.
- **BYOK perceived as a developer barrier** → Onboarding flow must make API key setup trivial. If BYOK proves to be an adoption blocker after launch, evaluate pre-configured key tiers as a follow-up.

**Resource Risks:**

- **10hrs/week proves insufficient** → MVP scope is deliberately tight. Contingency: cut Android architecture preparation effort (still build React Native, but don't optimize for Android-specific code paths until iOS validates) and defer the visual signal chain display further.
- **Spouse veto / time overrun** → Hard 10hrs/week is a product design constraint. No hardware fulfillment in MVP eliminates the highest-effort path. Hosted infrastructure costs are zero (BYOK + no cloud backend).
- **Side project sustainability** → Track stars and external PRs as the "is this worth continuing" signal. If at 6 months neither has materialized, re-evaluate scope or pause rather than escalate hours.

## User Journeys

### Journey 1: The Multi-Gear Hobbyist — Core Experience (Happy Path)

**Meet Marco.** Marco is a bassist who owns a Boss Katana Bass 110 and a Fender Mustang GT. It's Thursday night, 9pm — his kids are in bed, he finally has an hour to play. He wants to try a Jaco Pastorius tone he heard on a Weather Report record earlier that week. He knows roughly what it should sound like: warm, round, slightly compressed, no distortion. But getting there in Boss Tone Studio means: find the USB cable, open the laptop, hope Tone Studio connects on the first try, spend 30 minutes experimenting, and sacrifice one of his four bank slots if the result is actually good. He's done this dance before. Most nights, he just plays through whatever preset is already loaded and never touches the tone.

Tonight is different. He opens the musicbyllm iOS app, types "Jaco Pastorius, Weather Report era, warm and round, small home studio" and taps generate. The app constructs the prompt with the Katana Bass 110's full parameter spec, sends it to his OpenAI key, validates the response against the device schema, and pushes the configuration to the Pi via Bluetooth. The Pi translates it to SysEx and programs the amp over USB. Twelve seconds after he typed the prompt, the amp is configured. He plays the first note.

That's the moment. He texts a friend a voice memo of what came out.

**Requirements revealed:** Natural language input, BYOK LLM integration, device-bounded prompt construction, real-time Bluetooth delivery, Pi MIDI daemon, sub-10-second end-to-end latency, no laptop required.

### Journey 2: The Multi-Gear Hobbyist — Edge Case (Regeneration and Recovery)

**Marco, two weeks later.** He's experimenting with a doom metal tone — heavy, fuzzy, slow attack. The first generation comes back technically valid but too bright. The description wasn't specific enough. He taps "Regenerate" and refines: "heavier fuzz, roll off highs, slow attack, like Sleep or Electric Wizard." The second generation nails it. He saves it to the Pi's local preset bank under "Doom - home" — not to the Katana's four factory slots, to the Pi's expanded storage. He now has 47 presets stored locally. He has never once had to decide which one to delete.

Later that session, his Bluetooth connection drops mid-generation. The app shows a clear error state — "Connection lost, tone not loaded" — rather than silently failing or corrupting the preset. He reconnects and retries. The amp is unchanged from the last successful load.

**Requirements revealed:** Regeneration flow with prompt refinement, Pi-side preset library (named saves, no slot limit), explicit error states on Bluetooth failure, safe failure mode (no partial writes to hardware), preset naming and organization.

### Journey 3: The Cover Band Musician — Live Performance

**Meet Dana.** Dana plays guitar in a covers band that does 3-hour pub gigs every other Saturday. She needs 34 distinct tones across the setlist — clean country, overdriven classic rock, chimey indie, scooped metal. Before musicbyllm, she carried a laptop to every rehearsal, spent an hour before each gig recalling which preset was in which slot, and had a handwritten cheat sheet taped to her pedalboard.

Two weeks before the gig, Dana uses the musicbyllm iOS app to generate and save all 34 tones to her Pi's local library — one per song, named after the song. She arranges them into a setlist in the app's setlist manager: ordered, labeled, ready. The night of the gig, the Pi is already in her signal chain. She doesn't touch her phone again. She taps the physical footswitch to advance through the setlist song by song. No screen. No menus. No thinking between songs.

The bassist in her band watches her do this and asks what the pedal is.

**Requirements revealed:** Setlist manager (create, name, order tones), footswitch-advance with no screen interaction during performance, Pi preset storage supporting 34+ named presets, setlist saved persistently on Pi, gig-reliable Bluetooth (tone pre-loaded, not dependent on live connection during performance), iOS setlist UI.

### Journey 4: First-Time Setup User — Hardware Onboarding

**Meet Priya.** Priya is a hobbyist guitarist who found musicbyllm through a YouTube gear review. She ordered a Raspberry Pi Zero 2W, a USB MIDI interface, and the other components listed in the GitHub README. They arrived yesterday. She has basic technical comfort — she's flashed an SD card before, she knows what SSH is — but she's never set up a Pi-based audio device.

She follows the README: flashes Raspberry Pi OS Lite, copies the musicbyllm config, runs the install script, connects the Pi to her Line6 Pod Express via USB. She opens the iOS app, pairs via Bluetooth, and the app detects the connected device. She selects "Line6 Pod Express" from the device list — but it's not there yet. Only the Boss Katana Bass 110 is supported. The app tells her clearly: this device isn't supported yet, here's how to request it or contribute the protocol spec yourself.

She generates her first tone on a friend's Katana Bass 110 to verify everything works. The setup took 40 minutes. She files a GitHub issue requesting Line6 Pod Express support.

**Requirements revealed:** Clear README and install script, iOS device pairing flow, device selection screen with honest "not yet supported" messaging, first-run guided setup, graceful unsupported device handling, link to GitHub issues from within the app.

### Journey 5: The Protocol Pioneer — Community Contributor

**Meet Hiroshi.** Hiroshi is an embedded audio developer who owns a Zoom B3n multi-effects pedal. He finds musicbyllm on GitHub while searching for MIDI SysEx resources, stars the repo, and reads the Protocol Pioneer contribution guide. His pedal isn't supported. He has the Zoom B3n service manual and has done SysEx reverse engineering before. He forks the repo, adds the Zoom B3n parameter specification to the protocol library following the defined schema, writes the validation bounds, and opens a PR.

Eduardo reviews the PR, asks two clarifying questions about bank structure edge cases, Hiroshi updates the spec, and the PR merges. The Zoom B3n is now a supported device for every musicbyllm user. Hiroshi's name appears in the repo's Protocol Pioneer contributors list. He posts about it on r/zoomguitar. Three people from that thread star the repo within 24 hours.

**Requirements revealed:** Protocol library schema (device spec format, parameter bounds structure), contributor guidelines and PR template, Protocol Pioneer attribution list, device spec validation (tests that verify a submitted spec is correctly formed), clear contribution docs, GitHub-first workflow.

### Journey Requirements Summary

| Capability | Revealed By |
|---|---|
| Natural language tone input | Journey 1 |
| BYOK LLM integration (OpenAI, Anthropic, Gemini) | Journey 1 |
| Device-bounded prompt construction | Journey 1, 2 |
| Configuration validation + schema enforcement | Journey 1, 2 |
| Bluetooth: iOS → Pi, sub-10s delivery | Journey 1, 2 |
| Pi MIDI daemon (SysEx over USB) | Journey 1, 2, 3 |
| Regeneration with prompt refinement | Journey 2 |
| Pi-side preset library (named, unlimited slots) | Journey 2, 3 |
| Safe failure mode on Bluetooth loss | Journey 2 |
| Setlist manager (create, order, name) | Journey 3 |
| Footswitch-advance, no screen required | Journey 3 |
| Gig-reliable pre-loaded tone delivery | Journey 3 |
| iOS first-run setup and device pairing | Journey 4 |
| Device selection with unsupported device messaging | Journey 4 |
| Protocol library schema and validation tests | Journey 5 |
| Contributor guidelines and PR template | Journey 5 |
| Protocol Pioneer attribution | Journey 5 |

## Innovation & Novel Patterns

### Detected Innovation Areas

**1. Natural language as a universal modeler configuration interface.** Positive Grid's SparkAI (Feb 2025) validated consumer acceptance of AI-driven tone generation — but only on Spark hardware. musicbyllm extends this paradigm to any MIDI-capable modeler. The 90%+ of hobbyists who own a Boss, Line6, Fender, or Zoom modeler are unserved by SparkAI; they are the audience for musicbyllm. This is not incremental — it is a structural change in how musicians interact with their hardware.

**2. Device-bounded prompt construction for hardware-safe LLM output.** LLMs hallucinate. They suggest effects that don't exist on the target device, parameters outside valid ranges, or configurations that appear correct but corrupt preset slots. musicbyllm solves this at the prompt layer: every supported device contributes its complete parameter specification — effect types, valid ranges, bank structure — as LLM context. Every generated configuration is then validated against the device schema before any SysEx is transmitted. This is the engineering investment that makes natural language tone generation trustworthy rather than interesting-but-risky. Most "AI for X" products skip this validation step and pay for it in user trust; musicbyllm treats it as v1 table stakes.

**3. Open source protocol library as a structural moat.** Closed competitors must reverse-engineer every device themselves and own the maintenance burden when manufacturers push firmware updates that break SysEx specs. musicbyllm's protocol library is community-maintained — every new device added by a contributor is a permanent expansion of platform reach that no closed product can match. Firmware breakage becomes a GitHub issue resolved in days, not an engineering crisis. The Protocol Pioneer attribution program creates social incentive for embedded audio developers to contribute reverse-engineering work.

**4. Phone-as-brain, Pi-as-translator architecture.** No competitor has shipped this specific pattern: iOS app handles all UX, LLM orchestration, and preset management; the Raspberry Pi Zero 2W tone co-processor is a silent translator that converts validated configuration into MIDI SysEx over USB. The result is a no-laptop, no-proprietary-software experience that integrates a normal modeler into the signal chain without modification.

### Market Context & Competitive Landscape

| Product | Approach | Where musicbyllm Differs |
|---|---|---|
| Positive Grid SparkAI | AI tone gen, Spark hardware only | Works on every supported MIDI device, not just one |
| XSonic AirStep | Universal Bluetooth MIDI footswitch controller | Adds AI tone generation; AirStep is pure controller, no generation |
| katana-midi-bridge (OSS) | Community SysEx tool for Boss Katana | Adds AI, mobile UX, validation layer; katana-midi-bridge is CLI-only and dormant |
| Boss Tone Studio | Official Katana preset editor | No AI, desktop-only, widely reported as broken — musicbyllm replaces it entirely |
| Neural DSP Quad Cortex / Line6 Helix | High-end modeler companion apps | $1,200–1,700 price tier; serves pros, not the $200–400 hobbyist segment |

**Key market insight:** SparkAI's existence is not a threat — it is validation. It proves the market accepts AI tone generation. Its closed-ecosystem positioning leaves the entire mid-tier modeler audience (Boss Katana, Line6 Pod Express, Fender Mustang, Zoom) unserved. The estimated market window before a major manufacturer ships AI natively is 18–36 months; the move-now opportunity is real.

### Validation Approach

- **Hardware-safe generation:** Validation layer enforced in all integration tests. Track first-try acceptance rate (target ≥80%) and corruption rate (target 0). Manual review of failure cases drives prompt and schema refinement.
- **Natural language interface:** Test with the primary persona (multi-gear hobbyist) and the secondary persona (cover band musician). Track 30-day retention as the leading indicator of actual usefulness vs. novelty.
- **Open source moat:** Track external contributor PRs and time-to-merge. The leading indicator that the moat is real is the first PR adding a non-Katana device — predicted in Phase 1 (0–6 months).
- **Phone-as-brain architecture:** End-to-end demo on Boss Katana Bass 110 with sub-10s latency, p95. Live performance reliability tested with the Bluetooth-first architecture (no venue Wi-Fi dependency).

## Project-Type Specific Requirements

musicbyllm spans three project types: a primary **mobile app** (iOS, Android-ready), an **IoT/embedded** tone co-processor (Raspberry Pi Zero 2W), and a **developer tool / protocol library** (community-maintained device specs). This section captures the technical and functional requirements for each.

### Mobile App (iOS Primary, Android-Ready)

**Platform Strategy**

- Cross-platform via **React Native**. Architecture supports Android from day one; iOS ships first, Android follows after iOS validation.
- Minimum iOS version: targets active hobbyist install base (TBD — final target set when iOS app implementation begins; should support iPhones in mainstream use among the multi-gear hobbyist persona).
- App Store distribution. Note: precedent for MIDI hardware accessory categorization exists (iRig, AudioBus) — use these as compliance references during submission.

**Device Permissions and Features**

- **Bluetooth Low Energy** — required for communication with the tone co-processor (Pi)
- **Network access** — required for LLM API calls (BYOK)
- **Local storage** — for caching the user's API keys (encrypted), recently generated prompts, and a thin local view of preset metadata (canonical preset library lives on the Pi)
- **No microphone, no camera, no location** — out of scope for MVP

**Offline Mode**

- The iOS app **functions offline for any task that does not require LLM generation**. Browsing the user's existing presets, advancing through a setlist, and pushing already-generated tones to the Pi all work without an internet connection — communication to the pedal is local Bluetooth.
- Online connectivity is only required for **new tone generation** (LLM API call) and **protocol library updates** (fetching new device specs). The app must clearly indicate when these online-only actions are unavailable.

**Push Notifications**

- **Not in scope for MVP.** Tone generation is a synchronous foreground action; setlist advance is a footswitch event; nothing requires asynchronous notification.

**Store Compliance**

- Apple App Store submission targeting the MIDI hardware accessory category. Investigate iRig / AudioBus submission precedents during the iOS implementation phase.
- BYOK (Bring Your Own Key) positioning is a compliance asset: no hosted user data, no PII collection, no advertising SDKs. Privacy nutrition label is minimal.
- MIT license disclosed in the app's about screen as part of the open source positioning.

### IoT / Embedded — Tone Co-Processor

**Hardware Specifications**

- **Target device:** Raspberry Pi Zero 2W
  - 512 MB RAM, quad-core Cortex-A53 @ 1 GHz
  - 802.11n Wi-Fi, Bluetooth 5.0
  - Native USB host — Boss Katana Bass 110 connects as a USB MIDI device
- **OS:** Raspberry Pi OS Lite, full CPython runtime (NOT MicroPython, NOT a microcontroller)
- **Reference signal chain placement:** Pi sits between the instrument cable / preceding pedals and the modeler, with USB to the modeler for MIDI SysEx transmission

**Connectivity Protocol**

- **Bluetooth-first architecture.** The Pi pairs directly with the iOS app over Bluetooth — no router, no venue Wi-Fi dependency. This is the live performance reliability requirement.
- **Wi-Fi is secondary.** Used for the Pi to fetch protocol library updates and (eventually) auto-updates of the daemon. Never on the live performance critical path.
- **USB MIDI** to the modeler. SysEx messages are constructed from the validated configuration and transmitted to the Katana Bass 110.

**Power Profile**

- Pi powered via the standard Pi Zero 2W power supply (5V micro-USB or USB-C depending on hardware revision). No battery requirements in MVP — assumed mains-powered as part of the user's pedalboard / home setup.
- Power efficiency is not a constraint at this stage; performance and reliability are.

**Security Model (MVP)**

- **Bluetooth pairing** between the iOS app and the Pi is the access control boundary. Standard pairing flow with the user's iPhone.
- **Schema validation on every received configuration** — the Pi independently validates inbound configurations against the device schema before generating SysEx. The app validates first, the Pi validates again. Defense in depth.
- **No authentication beyond Bluetooth pairing** in MVP. This is consumer audio gear in a home, not a sensitive system.
- **Future considerations (post-MVP):** authenticated pairing, encrypted preset storage on the Pi filesystem.

**Update Mechanism**

- **MVP: manual updates** via `git pull` and daemon restart. Documented in the README and contributor guide.
- **Post-MVP: automatic updates.** Auto-update of both the Python daemon and the protocol library is a planned feature; deferred to keep MVP scope tight.
- The Pi-side preset library is preserved across updates — preset format must be forward-compatible by design.

### Developer Tool — Open Source Protocol Library

**Language Strategy**

- **Pi daemon: Python.** Existing prototype is Python; native CPython on the Pi makes this a stable choice for the embedded runtime.
- **Protocol library: language-agnostic data** (JSON or YAML schemas). This is a deliberate choice so contributors who own a device but don't know Python can still add specs. The Python daemon consumes the data; contributors don't need to write Python to add a device.

**Installation Method**

- Pi-side install via README-documented script: flash Raspberry Pi OS Lite, clone repo, run install script, launch daemon under systemd.
- iOS app installed from App Store (post-launch).
- No package manager publication required for MVP — the Pi daemon is installed from the GitHub repo directly.

**API Surface (Protocol Library Schema)**

- **One folder per device.** Each device folder contains:
  - The device parameter specification (effect types, valid parameter ranges, bank structure)
  - SysEx encoding rules
  - Validation tests verifying the spec is well-formed
  - A reference example or fixture
- The schema format is defined in the protocol library's contribution guide and enforced by repository-level tests on every PR.
- Boss Katana Bass 110 is the **canonical reference implementation** — new device contributions should follow its structure.

**Documentation and Examples**

- **README** — quickstart for end users (install Pi daemon, pair iOS app, generate first tone)
- **CONTRIBUTING.md** — Protocol Pioneer guide: how to add a new device, schema format, testing requirements, PR template
- **Reference example:** Boss Katana Bass 110 spec is the canonical example for new contributors
- **Schema validation tests** are the automated gate — submitted device specs are tested against the schema in CI before review

**Migration Strategy**

- The protocol library schema is versioned. Breaking schema changes are explicit and require updating all device specs in the repo at the time of the change.
- Forward compatibility for preset storage on the Pi is required (presets generated under an older device spec must still load under a newer spec, or be marked clearly unsupported).

### Implementation Considerations

**Cross-Stack Validation**

- **Validation layer runs in two places:** in the iOS app immediately after LLM response, and on the Pi immediately before SysEx transmission. Both validators consume the same device spec from the protocol library. The two-validator design ensures the Pi never trusts an unvalidated payload from the network.

**Sections Skipped (Per Project Type CSV Configuration)**

- **Desktop features and CLI commands** — not relevant for the iOS-first product
- **Visual UI / browser support** — not applicable to the embedded daemon
- **Package manager publication** — not in MVP scope; daemon installs directly from the GitHub repository

## Functional Requirements

### Tone Generation

- **FR1:** Musician can describe a desired tone in natural language (artist, genre, mood, venue, instrument context).
- **FR2:** Musician can submit a tone description to generate a configuration using their chosen LLM provider.
- **FR3:** System constructs the LLM prompt with the target device's full parameter specification as context.
- **FR4:** System validates the LLM-generated configuration against the target device's schema before any transmission to hardware.
- **FR5:** System rejects configurations that contain unsupported effect types or parameters outside the device's valid ranges.
- **FR6:** Musician can regenerate a tone by refining their description, preserving the prior prompt as a starting point.
- **FR7:** Musician can view the configured signal chain (effects and parameters) for any tone before it is committed to hardware.

### Device Communication & Tone Delivery

- **FR8:** iOS app pairs with the tone co-processor over Bluetooth.
- **FR9:** iOS app transmits a validated configuration to the tone co-processor over Bluetooth.
- **FR10:** Tone co-processor independently re-validates every received configuration against the device schema before generating SysEx.
- **FR11:** Tone co-processor transmits the configuration as MIDI SysEx to the connected modeler over USB.
- **FR12:** System surfaces a clear, distinguishable error state when the Bluetooth connection drops or a transmission fails.
- **FR13:** System guarantees no partial or corrupted writes to the modeler's preset memory under any failure mode (atomic delivery or no delivery).

### Preset Management

- **FR14:** Musician can save a generated tone to the local preset library on the tone co-processor.
- **FR15:** Musician can name and rename saved presets.
- **FR16:** Musician can browse the saved preset library from the iOS app.
- **FR17:** Musician can push any saved preset to the connected modeler on demand.
- **FR18:** Local preset library supports an unlimited number of presets, constrained only by tone co-processor storage capacity.
- **FR19:** Musician can delete saved presets.

### Setlist & Live Performance

- **FR20:** Musician can create one or more named setlists.
- **FR21:** Musician can add saved presets to a setlist in a chosen order, with reordering and removal supported.
- **FR22:** Musician can name and rename setlists.
- **FR23:** Musician can activate a setlist for a performance, making it the current setlist on the tone co-processor.
- **FR24:** Musician can advance to the next preset in the active setlist via a physical footswitch.
- **FR25:** Setlist advance does not require any interaction with the iOS app screen during live performance.
- **FR26:** Setlist data is persisted on the tone co-processor so live operation does not depend on the iOS app being connected during performance.

### Setup & Onboarding

- **FR27:** First-time user can complete iOS-app-to-tone-co-processor pairing via a guided setup flow.
- **FR28:** iOS app detects which modeler is connected to the tone co-processor and surfaces it for selection.
- **FR29:** iOS app indicates clearly when a connected modeler is not yet supported by the protocol library.
- **FR30:** iOS app provides a path for the user to file a request or contribute support for an unsupported device.
- **FR31:** Tone co-processor installation is documented in a user-facing README sufficient for a first-time user with basic technical literacy.

### Configuration & API Key Management

- **FR32:** Musician can configure their own LLM API key (Bring Your Own Key) for at least OpenAI, Anthropic, and Gemini.
- **FR33:** Musician can change LLM provider or update their API key at any time.
- **FR34:** API keys are stored encrypted on the iOS device only and are never transmitted to any musicbyllm-controlled service.

### Protocol Library & Community Contribution

- **FR35:** Each supported device is represented in the protocol library as a single folder containing a parameter specification, SysEx encoding rules, validation tests, and a reference example.
- **FR36:** Contributor can submit a new supported device by adding a folder following the documented protocol library schema.
- **FR37:** Repository CI validates that any submitted device specification is well-formed before human review.
- **FR38:** Contributor receives attribution in a public Protocol Pioneer list for each device they successfully add.
- **FR39:** Documentation includes a contribution guide describing the schema, testing requirements, and pull-request process.

### Offline & Network Behavior

- **FR40:** iOS app functions offline for tasks that do not require LLM generation: browsing presets, managing setlists, pushing existing presets to the modeler, and advancing setlists during live performance.
- **FR41:** iOS app indicates clearly when an action requires network connectivity and that connectivity is currently unavailable.

## Non-Functional Requirements

### Performance

- **NFR-P1: End-to-end tone generation latency.** From submission of a natural language prompt in the iOS app to a tone audibly playable on the Boss Katana Bass 110, the median (p50) latency target is ≤ 8 seconds and the 95th percentile (p95) target is ≤ 10 seconds, measured under typical home Wi-Fi and Bluetooth conditions. Latency is dominated by the LLM API call; system-induced overhead (validation, Bluetooth transmit, SysEx generation, MIDI write) must be ≤ 2 seconds p95.
- **NFR-P2: Setlist advance latency.** Footswitch tap to amp configured with the next preset must complete in ≤ 1.5 seconds p95. This is a live performance requirement — slower advances are perceived as broken between songs.
- **NFR-P3: First-try tone acceptance rate.** Of generated tones across the Katana Bass 110 corpus, ≥ 80% are accepted by the user without regeneration, measured over a representative sample of prompts.
- **NFR-P4: iOS app cold start.** App opens to a usable state in ≤ 3 seconds on supported devices.

### Reliability

- **NFR-R1: Zero preset corruption.** The system produces zero hardware-corrupted presets across all generated configurations. Configuration validation must run twice — in the iOS app immediately after LLM response, and on the tone co-processor immediately before SysEx transmission. A failure at either gate aborts the write.
- **NFR-R2: Atomic delivery.** A configuration write to the modeler is either fully delivered (preset is valid and complete) or not delivered at all (modeler retains its prior state). Partial writes are not permitted under any failure mode.
- **NFR-R3: Live performance independence.** Once a setlist is loaded onto the tone co-processor, the system remains fully functional during a performance even if the iOS app is disconnected, the phone is powered off, or there is no network connectivity. Footswitch advance, preset playback, and MIDI delivery are not dependent on the iOS app being live during a gig.
- **NFR-R4: Bluetooth recovery.** On Bluetooth connection loss between the iOS app and the tone co-processor, the system surfaces a clear error state to the user and the modeler retains its last successful preset unchanged.
- **NFR-R5: Tone co-processor uptime.** The tone co-processor daemon is suitable for systemd-managed always-on operation and recovers automatically from transient errors.

### Security & Privacy

- **NFR-S1: API key protection.** User LLM API keys are stored encrypted on the iOS device using platform-provided secure storage (e.g., Keychain). Keys are never transmitted to any musicbyllm-controlled service.
- **NFR-S2: No hosted PII.** musicbyllm operates no hosted backend service that processes user data in v1. Generated tone prompts and configurations exist on the user's iOS device, in their LLM provider's logs (per provider's own policy), and on their tone co-processor — nowhere else.
- **NFR-S3: Bluetooth pairing as access boundary.** Standard Bluetooth pairing between the iOS app and the tone co-processor is the access control boundary in MVP. Unpaired devices cannot push configurations.
- **NFR-S4: Schema validation as defense.** Independent schema validation on the tone co-processor (in addition to iOS-side validation) prevents a compromised or buggy iOS app from causing hardware preset corruption.
- **NFR-S5: Privacy positioning.** "Your data never touches our servers" is a stated, defensible product promise. The architecture must continue to honor it as long as v1 remains in market.

### Integration

- **NFR-I1: LLM provider support.** The system supports at minimum OpenAI, Anthropic, and Gemini as user-selectable LLM providers. Adding a new compatible provider must not require changes to the protocol library or the tone co-processor — only iOS-app-side configuration.
- **NFR-I2: Modeler integration via MIDI SysEx over USB.** The tone co-processor connects to the modeler as a standard USB MIDI device. No custom hardware modifications to the modeler are required.
- **NFR-I3: Protocol library schema as integration contract.** The protocol library schema is the single source of truth for both the iOS validator and the tone co-processor validator. Changes to the schema are versioned and breaking changes require coordinated updates across both consumers.
- **NFR-I4: Manufacturer firmware change resilience.** When a manufacturer ships a firmware update that changes SysEx behavior, the protocol library (community-maintained) is the only place that needs to change to restore compatibility. iOS app and tone co-processor binaries do not require updates for protocol-level fixes.

### Compatibility

- **NFR-C1: Tone co-processor target platform.** Raspberry Pi Zero 2W running Raspberry Pi OS Lite with full CPython runtime. The system must operate within 512 MB RAM and on a quad-core Cortex-A53 at 1 GHz.
- **NFR-C2: iOS version target.** Final minimum iOS version determined when iOS implementation begins; should support iPhone models in active use among the multi-gear hobbyist persona at launch.
- **NFR-C3: Modeler compatibility (MVP).** Boss Katana Bass 110 is fully supported. Other devices are explicitly out of scope for the MVP and surface a clear "not yet supported" state in the iOS app.
- **NFR-C4: Android architecture readiness.** The React Native iOS implementation must not introduce iOS-only architectural patterns that prevent a subsequent Android build. Android is a Phase 2 ship target, not an MVP target.

### Accessibility

- **NFR-A1: Baseline iOS accessibility.** The iOS app meets Apple's baseline accessibility guidelines (VoiceOver labels on interactive elements, Dynamic Type support, sufficient color contrast).
- **NFR-A2: Hands-free live performance.** During live performance, the system is operable entirely via the physical footswitch — no screen interaction required. This is itself an accessibility-aligned design choice for low-vision users on stage.
