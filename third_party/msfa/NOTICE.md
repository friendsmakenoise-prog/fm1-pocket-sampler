# msfa lineage notice

The 32-configuration FM algorithm routing topology used by the v0.5 desktop
`FmSynth` preview core is adapted from Google's `music-synthesizer-for-android`
(msfa) project.

Original project: https://github.com/google/music-synthesizer-for-android
Original copyright notices identify Google Inc. (2012–2013).
License: Apache License 2.0 — see `COPYING` in this directory.

The FM-1 B-Boy Edition v0.5 implementation is substantially modified and does
not claim bit-exact behaviour with msfa, the Yamaha DX7, or the stock M-VAVE
FM-1 firmware. The topology is used to keep the integration architecture close
to the source lineage identified by public FM-1 reverse-engineering work.

## Hardware Beta 3

Hardware Beta 3 goes beyond the earlier desktop topology adaptation. The
`hardware/ac791n/beta3/bboy_msfa_core.c` source is a compact C
translation/adaptation of the low-level msfa/Dexed DX7 voice path, with explicit
Apache-2.0 provenance documented in `hardware/ac791n/beta3/MSFA_PROVENANCE.md`.
The combined hardware image remains subject to the GPL-3.0-only SLOOP linkage
noted in `hardware/ac791n/LICENSING.md`.
