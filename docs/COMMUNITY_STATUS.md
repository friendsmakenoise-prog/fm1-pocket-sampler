# B-Boy Edition — public status, access and release policy

**Last checked:** 19 December 2026  
**Project:** [friendsmakenoise-prog/fm1-pocket-sampler](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler)  
**Platform:** M-VAVE FM-1 / JieLi AC791N  
**Status:** Hardware-tested development prototype, not a general-public firmware release.

## For people arriving from community directories

Some listings still describe B-Boy as desktop simulator v0.8.0, *upcoming*, or *not flashable until recovery is proven*. That describes an early period in development; it is not an accurate summary of the work completed by December 2026.

Since then, the project has been run on a physical FM-1 with an owner-tested sample/synth/drum/Companion workflow, multiple native firmware iterations, project backup and restore, sample swapping and filter modes. The currently reported installed firmware is **FM857**. **This is not a declaration that FM857 is safe for arbitrary third-party flashing.** Under demanding FM/sampler/drum workloads crackling remains, and the current CPU symbiosis optimisation has not yet passed physical deadline testing.

### What is confirmed and what isn't?

| Area | Current public statement |
|---|---|
| Real hardware | Project runs on its owner's FM-1; FM857 is last reported installed baseline. |
| Sound/creative engine | Three sampler tracks, 16 drums, six FM voices, Bass, sequencing and filter/FX features exist; acceptance varies by feature and firmware. |
| Companion | Local browser/desktop-assisted project, sample, bank, synth patch and backup workflows. No publicly hosted Companion installer or demo is promised. |
| CPU parallelism | CPU1 drum work and CPU0 FM/Bass scheduling exercised in native and emulator reviews, with B309 reporting 18/18 functional emulator cases and matched state hashes. |
| Remaining engineering risk | Worst-case audio crackling, watchdog/fallback behaviour and full hardware compatibility. |
| Current development | [B310 ACK/deadline investigation](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/tree/feature/b310-ack-visibility-deadline-review). |
| Public downloads | **No official public release**. [Releases](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/releases) will be the future authoritative source. |
| Reuse rights | No root-level licence declared; do not assume redistributed binaries, samples or third-party libraries may be freely repackaged. |

## Where to find the latest source

This repository deliberately separates its historic `main` integration snapshot from experiment branches. For the current CPU work, see:

- [B310 source and tests](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/tree/feature/b310-ack-visibility-deadline-review)
- [B309 verified emulator evidence review](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/blob/feature/b309-join-timing-emulator/docs/B309_OWNER_EVIDENCE_INDEPENDENT_REVIEW.md)
- [All development branches](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/branches)
- [Development history](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/commits)

An interested developer can **inspect**, not install, the B310 snapshot:

```bash
git clone https://github.com/friendsmakenoise-prog/fm1-pocket-sampler.git
cd fm1-pocket-sampler
git fetch origin
git switch --track origin/feature/b310-ack-visibility-deadline-review
```

The repository includes review-only, firmware-related test materials. **Do not flash .fwsc, .bin or emulator artifacts just because they exist in a branch or build archive.** They require separate exact-image hardware approval.

## Planned public release ladder

1. **Public project page** — concise README, screenshots/video, status and branch links. No flashing.
2. **Read-only Companion/demo preview** — if licensing and architecture permit, make a safe browser-based tour with no hardware writes and a prominent prototype label. An existing local server (for example, `localhost:8765`) is **not** a public website.
3. **Companion beta** — a versioned release that documents supported operating systems, device firmware identities, backups, read/write capabilities, compatibility and rollback; test before publishing.
4. **Firmware beta** — only after target hardware benchmarks, recovery checks, compatible flash-chip variants, release-manifest SHA-256 hashes, reliable audio and matched Companion tests.
5. **One-click public installer / directory listing** — only after the firmware beta gate, with prominently displayed recovery and hardware-compatibility instructions.

Never describe a passed native link or emulator test as a physical deadline PASS.

## Suggested listing text for curators

**Name:** B-Boy Edition (FM-1 Pocket Sampler)  
**Author:** friendsmakenoise-prog  
**Category:** Sampler / hip-hop groovebox / FM synth firmware + Companion  
**Short description:** Active M-VAVE FM-1 hardware-prototype firmware featuring three sample tracks, 16 drum voices, six-voice FM synth plus Bass, chopping and sequencing, FX/filter characters and a local browser Companion. Hardware tested; dual-core optimisation is in progress.  
**Release status:** Development prototype; **no public flash installer released yet**.  
**Current public reference:** https://github.com/friendsmakenoise-prog/fm1-pocket-sampler  
**Status reference:** https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/blob/main/docs/COMMUNITY_STATUS.md  
**Source:** Public GitHub; no complete declared root licence.

## What we need before public hosting and downloads

- Clarify copyright ownership and licence obligations for all dependencies, bundled samples and assets.
- Audit what is already checked into public history, including firmware images, owner backups, embedded third-party data and host-machine paths. Deleting a file from a new commit does **not** remove old public history.
- Collect permissioned photographs of the current hardware UI, Companion screenshots and a short audio demo showing actual working features.
- Publish one authoritative changelog and version manifest, not many indistinguishable ZIPs with names like REVIEW_ONLY.
- Validate FM-1 flash-chip variants and preflight/rollback behaviour before any public firmware download.
- Keep outdated-directory corrections linked to this canonical status page; contact maintainers or send documentation PRs where supported.

**Not affiliated with or endorsed by M-VAVE.**
