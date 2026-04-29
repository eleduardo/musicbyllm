---
title: "Product Brief: musicbyllm"
status: "complete"
created: "2026-04-09"
updated: "2026-04-11"
inputs:
  - "_bmad-output/brainstorming/brainstorming-session-2026-04-08-1200.md"
  - "CLAUDE.md"
  - "README.md"
  - "web research: competitive landscape, market sizing, user sentiment"
---

# Product Brief: musicbyllm

## Executive Summary

Here is the exact situation: two Boss Katanas, one for bass and one for guitar, an XSonic AirStep footswitch purchased specifically to manage presets — and the AirStep doesn't support the bass Katana. To get a new tone on the bass, you unplug the AirStep, carry the Katana to a computer, open Boss Tone Studio (which may or may not connect), experiment for an hour, store the result, and then decide whether it's worthy of one of four available bank slots. If the answer is no, the evening was wasted. If the answer is yes, something else gets deleted.

This is not a niche frustration. It is the default experience for every passionate hobbyist who owns a mid-tier amp modeler. And it is entirely solvable.

musicbyllm is an open source platform that closes this loop. An iOS app takes a natural language prompt — "Jaco Pastorius, Weather Report era, warm and round, small bar gig tonight" — and within seconds, a fully configured tone is loaded onto the modeler. No software to install. No bank slot to sacrifice. No transcribing AI output by hand. The platform uses device-specific parameter bounds and RAG techniques to ensure every generated configuration is valid for the target hardware — not a hallucinated approximation, but a real, playable tone.

The timing is right. 2025 was the first year amp modelers outsold traditional amplifiers. The guitar multi-effects market is growing at 6% annually toward $829M by 2033. Positive Grid's SparkAI proved in February 2025 that musicians will accept AI-driven tone generation — but locked it inside their proprietary ecosystem. Every musician who owns a Boss, Line6, Fender, or any other mid-tier modeler is unserved. musicbyllm serves them all.

## Current State

A working proof-of-concept exists: a Svelte SPA connected to a Go backend that accepts natural language prompts, calls an LLM, and generates signal chain configurations for the Boss Katana Bass 110 via MIDI SysEx. This prototype validates the core loop — prompt in, tone out — and is the foundation for v1 development. The product brief describes the v1 target, not the current prototype.

## The Problem

Mid-tier amp modelers — the Boss Katana, Line6 Pod Express, Positive Grid Spark, Fender Mustang — have transformed what amateur musicians can afford. For $200–400, a bassist or guitarist can access hundreds of professional-quality tones. But getting those tones in practice is painful in three distinct ways:

**Proprietary software is broken.** Boss Tone Studio is widely reported as unreliable — installation failures, version mismatches, desktop-only, no mobile support. Line6's software ecosystem has a documented history of abandonment. Musicians have built their own open source alternatives (katana-midi-bridge, FX FloorBoard) out of sheer frustration with the official tools.

**Preset banks are artificially scarce.** Entry-level modelers ship with 4–20 preset slots. Every new tone means deciding which existing tone to delete. This creates "tone curation anxiety" — musicians stop experimenting because the cost of a new idea is losing something they already have.

**There is no natural language layer.** Sophisticated users already ask ChatGPT for signal chains and copy the results by hand into proprietary software. This workaround is real, documented in YouTube tutorials and Reddit threads, and entirely too much friction to be practical for anyone but the most technically motivated. Nobody has automated this loop end-to-end with reliable hardware-accurate output.

The musician who feels this most acutely is the passionate hobbyist who owns two or three modelers, already spends money on aftermarket accessories like the AirStep, and knows enough to be frustrated by how much stands between an idea and a sound.

## The Solution

musicbyllm is a platform of three components working together:

**The iOS app** is the primary interface. A musician describes what they want in plain language — artist, mood, genre, venue. The app sends that prompt, enriched with the target device's full parameter specification and constraint bounds, to the musician's own LLM (OpenAI, Anthropic, Gemini — any provider, user's own API key). The response is validated against the device schema before anything is sent to hardware: parameter ranges are clamped, unsupported effect types are rejected, and the musician sees a visual pedalboard diagram showing exactly what was generated and why each element was chosen. What loads onto the modeler is always a valid configuration.

**The tone co-processor** — a small Raspberry Pi-based device that lives in the signal chain — receives the validated configuration via Bluetooth and translates it into the MIDI SysEx messages the modeler understands. The musician's phone is the brain; the co-processor is the silent translator. No laptop. No cables to a computer. No proprietary software running in the background.

**The open source protocol library** is the community-maintained database of device-specific parameter specifications and SysEx implementations. It is what makes the platform device-agnostic, what makes LLM output reliable and hardware-safe, and what gives musicbyllm a competitive moat no closed product can replicate.

Additional capabilities that define the experience: the co-processor stores hundreds of presets on its own filesystem, breaking the artificial scarcity of factory banks. A setlist manager lets musicians pre-load a complete gig's worth of tones and advance through them with a single footswitch tap — no screen, no menu navigation, no thinking required on stage.

## What Makes This Different

**SparkAI for every device you already own.** Positive Grid proved musicians will accept AI tone generation. But SparkAI works only on Spark hardware. musicbyllm works on any MIDI-capable modeler. The 90%+ of hobbyists who own a Boss, Line6, Fender, or Zoom are not served by SparkAI — they are the audience for musicbyllm.

**Hardware-safe generation.** LLMs hallucinate. They suggest effects that don't exist on the target device, parameters outside valid ranges, or configurations that appear correct but corrupt preset slots. musicbyllm solves this at the prompt layer: every device in the protocol library contributes its complete parameter specification as LLM context, and every generated configuration is validated against device bounds before being transmitted. This is the engineering investment that makes natural language tone generation trustworthy rather than interesting-but-risky.

**The community is the moat.** The open source protocol library grows faster than any single company can build. When a manufacturer pushes a firmware update that breaks their SysEx spec, in a closed product that's an engineering crisis. In musicbyllm, it's a GitHub issue resolved in days by a community member who owns the device and cares. Fragmented proprietary protocols are the product's apparent weakness and its actual competitive advantage.

**No lock-in, ever.** MIT license. BYOK (bring your own LLM API key). No cloud dependency. No subscription. Musicians swap to a better model the moment one is released — the platform improves automatically as frontier models advance. This is a compounding advantage over any closed system, and a trust signal that resonates with the technically sophisticated early adopters who seed open source communities.

**Describe the room.** No competitor models acoustic context. musicbyllm prompts can include venue information — "small bar, live drums, no PA support" versus "outdoor festival, full PA, monitor mix" — and the LLM adjusts EQ, compression, and presence accordingly. A tone that works at home rehearsal is not the same tone that cuts through on stage. This is the capability that makes the platform genuinely useful for live musicians, not just hobbyists at home.

## Who This Serves

**Primary — The Multi-Gear Hobbyist:** Owns 2–4 mid-tier modelers, plays at home or occasionally live, already spends money on gear accessories, uses AI tools in other parts of their life. They want to sound like someone they admire in under a minute. The AirStep's market success at $99–149 proves this buyer exists and spends on aftermarket hardware. musicbyllm is what AirStep should have been.

**Secondary — The Cover Band Musician:** Plays live regularly, needs 20–40 distinct tones across a setlist, cannot carry a laptop to every gig. The setlist manager and footswitch-advance features directly solve this workflow. A cover band represents 3–5 units instead of one. These musicians are also the most vocal in modeler communities — early adoption here generates disproportionate word-of-mouth.

**Distribution Engine — Gear Content Creators:** YouTube and TikTok reviewers who cover mid-tier modelers reach exactly the primary user segment, at scale, with credibility. A creator who benchmarks the same ten canonical tones across five different modelers using musicbyllm produces more interesting content and a free, targeted product demo simultaneously. Early seeding with gear reviewers is the highest-leverage launch activity.

## Success Criteria

**Phase 1 (0–6 months — community formation):**
- 500 GitHub stars
- First external protocol contribution (a community member adds support for a second device)
- End-to-end validated demo: natural language prompt → device-validated configuration → Boss Katana Bass 110 configured correctly in under 10 seconds
- At least 3 gear reviewers or community members who have used it and posted publicly about the experience

**Phase 2 (6–18 months — platform growth):**
- 3+ supported devices in the protocol library
- 2,000+ GitHub stars and active contributor community
- First Kickstarter campaign for the assembled tone co-processor unit funded

**Business objective:** Modest recurring revenue from hardware kit and assembled unit sales sufficient to sustain continued development — covering the time investment and funding iteration without requiring external capital or a hosted backend.

## Scope

**v1 — In scope:**
- iOS app (React Native, architected for Android parity from day one)
- Natural language tone generation via BYOK LLM (OpenAI, Anthropic, Gemini)
- Device-bounded prompt construction: each supported device contributes its full parameter specification as LLM context
- Configuration validation layer: parameter range enforcement and schema checks before any SysEx is transmitted
- Visual signal chain display with educational tone cards (what each element does and why it was chosen)
- Tone co-processor: Raspberry Pi Zero 2W running a device-agnostic MIDI daemon configurable per supported modeler
- Boss Katana Bass 110 as the first fully supported device, with complete parameter specification in the protocol library
- Pi-side preset storage (hundreds of banks, managed as a local filesystem)
- Setlist manager with footswitch-advance during live performance
- MIT-licensed open source repository, publicly hosted on GitHub with contributor guidelines

**v1 — Explicitly out of scope:**
- Kit manufacturing, enclosures, or hardware fulfillment (follows prototype validation)
- Cloud-hosted services, community features, or preset sharing infrastructure
- Android app (architecture supports it from day one; shipping follows iOS validation)
- Second supported device (first community contribution milestone)
- Kickstarter campaign (follows working prototype and community formation)
- Hosted LLM backend (BYOK only in v1)

## Roadmap Thinking

In two years, musicbyllm is the canonical open source platform for AI-driven MIDI device configuration — the Home Assistant of amp modelers. The protocol library supports 20+ devices across 10+ manufacturers. A "Protocol Pioneer" contributor recognition program has seeded the community with embedded audio developers who each own different gear. A Kickstarter has funded a production hardware run of the tone co-processor. Revenue from assembled units and kits provides a sustainable side income.

The long-term bet is that natural language becomes the default interface for all music hardware configuration. musicbyllm gets there first by building in the open, by making the protocol library a public good that grows with every new contributor, and by delivering an experience — describe what you want, hear it in seconds — that no proprietary tool in the market offers today.
