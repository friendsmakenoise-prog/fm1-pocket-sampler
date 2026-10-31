STAGE BB — Companion 0.14.39: FM-1_803 Fresh RAM Project Backup
===============================================================

Purpose: physical FM-1_803 has proven A/B/C USB receipts and musical playback.
This update adds a REAL read-only USB project BACKUP path without a new firmware
flash, connecting the retained eight-section BBP1 snapshot protocol to a fully
self-contained Mac archive.

Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBB_Companion_v01439_ProjectBackup_SOURCE.zip
  bash scripts/run-stagebb-macos.sh
  python3 scripts/install-companion-fm803-v1439.py --install

Launch: ~/Applications/B-Boy Companion FM803 Project Backup.app
The 0.14.38 original application is NOT modified.

In THE CRATE > FM-1_803 / VERIFIED PROJECT + SOUND BACKUP:
  1. Stop playing, select matching MIDI IN+OUT in Projects / Sync.
  2. Click 1 ARM PROJECT BACKUP; it reads current RAM generation.
  3. On device HOME, release keys and tap SAVE once.
     FM-1_803 displays 'FLASH FAILED' because its manufacturer VM writer is
     intentionally LOCKED. The separate RAM snapshot may still be intact.
  4. Click 2 VERIFY & SAVE COMPLETE BACKUP TO MAC and confirm the prompt.
  5. Choose an unused .bboybackup filename. Companion downloads BBP1 over
     read-only USB (0x10 INFO, 0x11 READ), verifies generation is NEW, CRC,
     sections, FX, bank identity and 3 original sample hashes; writes ZIP
     and independently reads it back. A stale snapshot is REFUSED.

Backup contains: exact eight-section BBP1 musical project; original phrase
A/B/C binary audio (3x76,800B); exact FM-1_803 UFW firmware image containing
stock drums and factory synthesiser bank; manifest with hashes. The sound bank
SHA differs from the BBP1 legacy compatibility fingerprint by design.

DO NOT CONFUSE:
 - This does NOT make FM-1_803 internal NOR SAVE functional.
 - This does NOT write/replace/install a sample or a project on device.
 - This does NOT yet implement automatic archive restore; retain backups.
 - This DOES NOT authorise 'Back Up & Replace' hot swap on any current FW.
 - No flash layout change; do not install FM-1_794..802.

RUNNING FIRMWARE remains the known-good FM-1_803.
