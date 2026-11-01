FM-1 B-BOY EDITION -- BETA 7.1 STAGE D / FULLER MUSICAL-STATE RAM SNAPSHOT
============================================================================
SOURCE PATCH ONLY, REVIEW CANDIDATE ONLY: DO NOT FLASH BEFORE INDEPENDENT AUDIT.

Hardware recovery baseline:
  Hardware-tested FM-1_998 Stage C:
  SHA256 04b94a20461eddfa1bf60afccd3b63e50385d0a4fa15599d1f82c24ed865dba6
  Audio bank SHA256 d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4
  The Mac's Stage C file should still be at:
  hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc

New review candidate identity: FM-1_999 (LAST supported 3-digit firmware identity).
This patch does NOT enable writing user projects to persistent flash. RAM is lost
when the power is switched off. The device's official VM/OTA layout and
manufacturer-owned storage are untouched. No automatic flashing or installation.

ADDED STABLE STATE (NOT LIVE PLAYBACK CURSORS):
  - five sequencer lanes, velocity/free/raw timing, six-note FM gates,
    explicit sequenced MIDI/octave data, track length/grid/swing/mute;
  - bass notes/free/raw/gate, pattern length, level, basic performance;
  - A/B/C master trim, manual chops, per-chop tuning/gain, track gains, mutes;
  - sixteen drum pads with independently timed/velocity hits, up to 512 total
    events across all pads, grid/swing/mutes/velocity/pad levels;
  - selected FM factory patch's operator edit overrides, ten bass patch
    overrides, FM/bass ADSR macro, selected performance controls;
  - five channel mixer volumes and mutes, two shared volume LFO parameters;
  - global BPM and currently installed exact sample-bank SHA256 fingerprint.

INTENTIONALLY NOT INCLUDED IN THIS RAM-ONLY STAGE:
  - inactive edits to all the other 127 FM factory patches, comprehensive FX
    settings, printed arp history, every possible drum event past the bounded
    512-hit capacity, or a future portable cross-firmware project format;
  - active audio-note envelopes, live transport counters, undo histories;
  - power-cycle persistence, factory VM / sample writes, automatic restore.
An oversized snapshot displays 'SNAPSHOT FULL' and leaves the prior RAM snapshot.
The selected patch / sampler structures use their in-firmware native memory
layout and are NOT a stable on-disk project format yet.

HARDWARE GESTURE (after audit clears flashing):
  HOME + tap REC: save RAM project while transport/record/preview stopped.
  HOME + hold REC around 900ms: load the RAM project.
  Home screen: RAM SAVED / RAM LOADED / SNAPSHOT FULL / STOP PLAY FIRST.

INSTALL PATCH -- FOUR COMMANDS on Mac:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta71_StageD_Musical_RAM_Save_Source_Patch.zip
  python3 -m unittest discover -s tests -p 'test_beta71_stageD.py' -v
  bash ./scripts/build-beta71-project-stageD-macos.sh

The build intentionally recompiles the exact original Beta699 source plus
Stage C insertion + Stage D replacement, rather than treating a Companion ROM
flash as C source. It authenticates the original generated C SHA, the Stage C
transformation SHA, the installed FM-1_998 firmware SHA, the three audio slot
hashes and protected boot/recovery structures.

Because Stage C moved the live samples by +2040 bytes, the FROM-998 offsets
are explicitly pinned separately from the compiled Beta699 source offsets;
correctness is verified with the SHA256 of the COMPLETE 230400-byte bank.
This difference was caught and verified before Stage D packaging.

Upload ONLY the newly generated:
  hardware/ac791n/build/Beta71_StageD_Review_Bundle.zip
Do not flash the FWSC until the independent binary audit passes.
You may push the source/test ZIP changes to GitHub manually as usual. Do NOT
push generated firmware, personal samples or review bundles to the repo.

Release gates exercised offline:
- 21 Stage C+D tests passed (2 environmental skips).
- Independent freestanding host C save/change/restore test passed.
- Oversized drum project is rejected without overwriting prior snapshot.
- Missing Stage D linked marker is rejected.
- Synthetic Stage D marker FWSC repackaging into FM-1_999 independently read
  back exact ROM A/B/C data; this DOES NOT replace the real Mac compile/audit.
- No new flash writes, erases, allocations or project persistence.

FM-1_999 is the last of the current fixed 8-character version identities;
future upgrades will need a separately audited installer identity strategy.
