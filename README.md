# B-Boy Edition for the M-VAVE FM-1

**A pocket hip-hop sampler and groovebox project — sample chops, 16 drum voices, FM synthesis, Bass, sequencing and characterful filters.**

B-Boy Edition is an independent, actively developed firmware **and Companion** project for the M-VAVE FM-1 (JieLi AC791N). It goes well beyond the early desktop-simulator concept still described on some community directories.

> **Project status (19 December 2026): active development / hardware-tested prototype.** There is currently **no general-public firmware download or approved one-click installer**. Review-only binaries and emulator archives are **not** safe flash installers. Please do not flash experimental artifacts from branches or CI.

## What B-Boy can do

- **Sample-based music:** three A/B/C sample tracks, chops and slice playback controls, one-shots, loops and forward/reverse playback.
- **Drums:** 16 drum voices/pads with sequencing, sample replacement, velocity and retrigger handling.
- **FM synth + Bass:** six-voice FM synthesis with DX7-style patch-bank workflows and a separate Bass part.
- **Effects and performance:** mixer, multiple distinct filter characters, FX routing and sequencer controls.
- **B-Boy Companion:** browser-based *local* project/sound-management application for sample preparation, DX7 patch and bank management, project backup/restore and editing workflows. Not yet an independently hosted public site.

These features have differing levels of hardware and end-to-end acceptance. The current project still experiences audio crackling under some heavy workloads; functional feature coverage is **not** a claim of production reliability or compatibility with every hardware revision.

## Get the latest — choose the right track

| Looking for… | Where to go | Status |
|---|---|---|
| **What works on real hardware?** | [Public status and download guidance](docs/COMMUNITY_STATUS.md) | Owner-tested; not yet community release |
| **Latest engineering changes** | [Active CPU timing/ACK development (B310)](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/tree/feature/b310-ack-visibility-deadline-review) · [all branches](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/branches) | Experimental; review-only |
| **CPU symbiosis results** | [B309 independent evidence](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/blob/feature/b309-join-timing-emulator/docs/B309_OWNER_EVIDENCE_INDEPENDENT_REVIEW.md) | 18/18 emulator functional cases; **not** physical timing proof |
| **Companion and creative roadmap** | [Companion roadmap on engineering branch](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/blob/feature/b310-ack-visibility-deadline-review/docs/BBOY_WEB_ROADMAP.md) | Development source and local workflows |
| **Public downloads** | [GitHub Releases](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/releases) | **No official public release published yet** |

### Current hardware and optimisation checkpoint

- **FM857** is the most recently reported installed and hardware-tested B-Boy firmware. It is a *development baseline*, not a publicly approved firmware release; heavy drum+FM workloads can still crackle.
- **B306–B309** investigated safe CPU0/CPU1 work sharing: CPU1 renders 16 drums while CPU0 handles FM/Bass. Source, native and dual-core emulator checks support the two-voice-overlap candidate; they do **not** demonstrate physical deadline safety or eliminate audible crackling.
- **B310** is investigating CPU1 ACK publication relative to CPU0 joins and existing watchdog deadlines. It is a **review-only** test, not firmware to install.
- Original recovery, device identity, project backups, sample banks and protected flash layout remain important acceptance conditions for every future public release.

See the [maintained public status note](docs/COMMUNITY_STATUS.md) for clearer stage definitions and how to follow progress.

## For testers and other firmware sites

This project is **not** just desktop simulator v0.8.0 or an unflashed concept. It is a working hardware prototype with an actively developed local Companion and a rigorous review/rollback pipeline. It is **not yet a general public installable release**.

Please link to **this repository** and [COMMUNITY_STATUS.md](docs/COMMUNITY_STATUS.md) instead of mirroring early archive downloads or using old version summaries. We will publish explicit release notes, compatibility requirements, SHA-256 hashes, backups and rollback instructions when a public build is approved.

**Licensing:** A complete root-level licence has not yet been declared; third-party components have their own terms. Licence and redistribution permission need review **before** announcing general-purpose binary redistribution or public Companion hosting.

**Community/project contact:** [GitHub Issues](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/issues).

---

*Independent community project; not an official M-VAVE firmware release.*
