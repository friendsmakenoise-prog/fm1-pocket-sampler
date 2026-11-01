FM-1 B-BOY — STAGE AU / FM-1_798 — SINGLE-ACTIVE-COPY ABC
========================================================
DEVELOPMENT SOURCE / REVIEW-ONLY FIRMWARE. DO NOT FLASH.

This is the first concrete one-copy firmware layout implementation, not a
hardware-approved hot-swap release.

CHANGED IN THIS BUILD
- Remove BOTH embedded Sample B/C 76,800-byte u-law arrays from the linked app.
  Sample A was already removed in Stage AN; no permanent ROM backup remains.
- Route A/B/C sample playback via address-aware XIP to three independent
  sector-aligned slots, with CRC validation and silence if invalid.
- Preserve ALL authenticated original FM-1_793 A/B/C audio in the packaged
  one-copy sectors. There is one active version of each sound on the unit.
- Host-tested generic ABC transaction C code supports replacing one slot,
  pre-erase playback invalidation, staged 32-byte DATA packets, complete
  readback CRC and final-last commit magic. This code is NOT linked to the
  on-device write path yet; it is separately testable source for the next step.
- Companion tool composes a complete one-copy 57-sector bank from staged
  vault audio. This never accesses USB, MIDI or flash.
- Existing Stage AT BBX1 0x16/0x17 status is retained and B/C bits are now
  based on full boot CRC, not assumed ROM presence. A-only writer permanently
  locked: STAGEAU_WRITE_GATE = 0; project VM writer remains disabled.

PHYSICAL FLASH SECTORS — CANDIDATE, NOT AUTHORIZED ON THE ACTUAL DEVICE
  B   0x5A000 .. 0x6CFFF   19 sectors   audio 0x5A400 .. 0x6CFFF
  C   0x6D000 .. 0x7FFFF   19 sectors   audio 0x6D400 .. 0x7FFFF
  A   0x80000 .. 0x92FFF   19 sectors   audio 0x80400 .. 0x92FFF
  pool total 57 sectors = 233,472 bytes, audio 230,400 bytes
  one slot 1024-byte header + 76,800-byte G.711 u-law / 14,400Hz audio
  AFTER 0x93000: manufacturer VM. Never touch.

MUST NOT FLASH
FM-1_795 failed to boot on real hardware, and this build inherits the same
unproven shortened app_area/JLFS/config relocation model. Offline CRCs do
not prove boot compatibility. FM-1_793 remains the confirmed working unit.
Companion backup from a local staging vault is NOT proof that on-device audio
or project data was backed up. A real readback and authority model is needed.
The new C ABC transaction engine is HOST TESTED ONLY. There is no live BBX1
B/C flash dispatcher, no on-device NOR write authorisation, and no recovery
approval. Write permission must never be inferred from this package.

NEXT ENABLING STEPS (not another audit-only phase)
- Fix FM795+ physical boot-layout incompatibility and establish a recoverable
  firmware/install method including updater partition preservation.
- Wire the 3-slot C transaction into the established BBX1 receiver and add
  authentic device backup/blank-project checks and explicit user consent.
- Validate NOR program/erase/XIP readback, power-fail recovery and audio
  behavior on hardware after per-image user approval.
- Extend the same one-copy policy to drum hits (no backup prompt), FM banks,
  bass presets; longer flexible pool allocation can follow later.

MAC WORKFLOW
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAU_FM798_OneCopyABC_SOURCE.zip
  bash scripts/run-stageau-macos.sh
  cat hardware/ac791n/build/stageau_link/StageAU_Link_Report.json hardware/ac791n/build/stageau_link/StageAU_Package_Report.json

The script compiles/tests the host code and then invokes your local JieLi
cross-compiler. The linker will refuse to create firmware if B/C source
arrays survive or if the application/cfg consumes its 16KiB reserve.

User-approved UX target: phrase swaps only on a blank project initially;
Back Up & Replace / Replace Anyway / Cancel. Backups include actual source
samples, chops/sequences/settings. Drum-pad swaps need no backup prompt and
preserve pad MIDI notes and existing trigger sequences. Current Companion
vault functions remain offline until device permissions are separately proven.
