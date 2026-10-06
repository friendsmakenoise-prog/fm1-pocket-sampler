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
