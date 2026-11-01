B-BOY BETA 7.1 — PROJECT SAVE & RECALL / STAGE A
================================================

Purpose:
  Establish a bounded, versioned binary project-save envelope with independent
  integrity checking, exact ROM-sample-bank binding, and redundant-record
  selection for a FUTURE persistent save subsystem. Validate everything on the
  Mac before touching device storage or modifying running sequencer code.

WHAT THIS DELIVERS
  * C99 project format implementation (LE binary header, 6 typed state sections).
  * CRC32 over complete record (validates partial writes and corrupted bytes).
  * SHA-256 ROM-bank identifier binding; rejects project/bank mismatch.
  * Monotonic generation + two-record fallback decision (NO on-chip writes).
  * 4096-byte MAX record, up to 24 sections, 56-byte header.
  * Hardware source inventory: identifies state variable anchors and OTA gate.
  * Host C compiler test of roundtrip, corruption, torn record, wrong bank,
    duplicate sections, bounds, fallback and generation wrap.

THIS DOES NOT YET DO
  * No on-device Save/Load button action; no project RAM hook yet.
  * No persistence across power-off; no flash allocation or write/erase.
  * Does NOT change FM-1_996, Companion v0.13, sample banks or boot/recovery.
  * Does NOT emit any FWSC, even a candidate.
  * Does NOT claim all hardware state is captured yet. Exact serializer and
    restore adapters require inspection of current generated hardware source.

REASON FOR THIS GATE
  GitHub hardware build scripts currently target the older Beta699 FM-1_994
  source, while current hardware has progressed via post-link Companion custom
  bank installs to FM-1_996 and beyond. Rebuilding directly from that source
  could overwrite current A/B/C samples. Firmware package mismatch must be
  resolved before a save feature is put on real hardware.

THE USUAL FOUR MAC COMMANDS
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta71_Project_Save_StageA_Source_Patch.zip
  python3 -m unittest discover -s tests -p 'test_beta71_*.py' -v
  bash ./scripts/run-beta71-project-stageA-macos.sh

After running, push source changes yourself as usual. The script writes
hardware/ac791n/build/Beta71_State_Inventory.txt for review. Build directory
is normally gitignored; do NOT commit generated assets, reports, flash data or
any private sample/audio files.

NEXT HARDWARE-GATED STAGE
  1. Reconcile exact generated linked source with installed firmw + sample hash.
  2. Inventory actual sequencer/pad/patch/mixer/chop persistent data.
  3. Add in-memory Save/Recall adapter + UI; STOP if schema/size drift.
  4. Produce candidate FWSC + preflight, independently audit BEFORE flashing.
  5. Only after separately proving ownership, backup and power-loss recovery
     may a LATER revision make persistent writes to device storage.

KEEP the proven FM-1_996 (or later installed) recovery image unchanged.
