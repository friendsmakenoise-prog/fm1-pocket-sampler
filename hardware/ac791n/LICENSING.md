# Hardware target licensing note

The B-Boy desktop/core project and the AC791N hardware target are kept as an
explicit source boundary.

Hardware Beta 0 / 0.1 obtains low-level FM-1 HAL, LCD, USB, NOR-flash and OTA
code at build time from the GPL-3.0-only SLOOP project (`isod89/sloop-fm1`),
pinned to commit `d691ba7b2d922f1a1f41a3622cffe29ce41c5506`.

The Beta 0.1 source in `hardware/ac791n/beta01/` is therefore marked
GPL-3.0-only and the resulting linked hardware firmware must be distributed
under compatible GPL terms. The dependency is intentionally not copied into
this repository; setup retrieves the exact upstream source used for a build.

The official M-VAVE `FM-1.fwsc` is user-supplied only as a local
build/reference input. It is ignored by git and is not redistributed in project
ZIPs.

## Hardware Beta 3 msfa core

Hardware Beta 3 adds `hardware/ac791n/beta3/bboy_msfa_core.c`, a compact C
translation/adaptation of the low-level Google msfa/Dexed DX7 synthesis path.
That source retains Apache-2.0 provenance; see `beta3/MSFA_PROVENANCE.md` and the
existing `third_party/msfa/COPYING`. The final device image also links the
GPL-3.0-only SLOOP hardware/recovery layer, so the combined Beta 3 firmware is
distributed under GPL-3.0-compatible terms.
