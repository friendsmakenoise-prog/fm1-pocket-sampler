# Beta 5.2 — Desktop sequencer feature audit

Sources reviewed: `core/include/fm1/DrumSequencer.h`,
`core/src/DrumSequencer.cpp`, `desktop/src/main.cpp` (GitHub main),
`hardware/ac791n/tools/beta44/{core,controls,render,init,leds}.inc`,
`hardware/ac791n/tools/build_beta51.py` (proven Beta 5.1 overlay).

| Behaviour | Desktop | 5.1 hardware | 5.2 target |
|---|---|---|---|
| Independent drum lanes | 16 | 8-bit multi-pad shared step masks | 8 independent lanes |
| One instrument at a time shown | Yes | Combined DR mask | Selected pad lane only |
| Press drum key to select lane | Yes | Selected pad, but combined mask | Select, audition, record/edit lane |
| Max events per pad | 128 | Up to 64 shared steps | 128 individual tick events |
| Shared bars | 1–4 | 1–64 shared grid steps | 1–4 bars |
| Independent grid/swing per drum | Yes | No | Yes |
| Live FREE/CURR/QNTZ recording | Yes | Shared timing | Independent tick data |
| Mute individual sequenced pad | Yes | Shared DR track mute | Per-pad mute via OCT+ |
| Apply Q to selected pad | Yes | Combined mask | Selected lane only |
| Per-event velocity | Yes | One velocity per step; drums ignore gain | Each drum hit owns velocity in mixer |
| Half/double & undo | Yes | Shared DR step mask | Across eight lane objects |
| Separate click and count-in | Yes | Existing | Retained |
| FM poly, chords, arp-print | Yes | Existing | Retained |
| User sample banks | Desktop projects | Not persistent | Deferred after drum work |

IMPORTANT: Desktop exposes 16 pads; the current physical hardware demo kit has
8 actual embedded sounds. Beta 5.2 does NOT pretend additional sounds exist.

The firmware build and actual hardware tests are still required. Source patch
and host-level simulation do not establish a successful hardware firmware.
