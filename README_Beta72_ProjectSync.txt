B-BOY EDITION — BETA 7.2 PROJECT SYNC (REVIEW SOURCE, 15 OCT 2026)
======================================================================

GOAL
- Extend proven Stage D RAM project snapshot and Stage G SysEx communication.
- Enable USB project download/upload using checksum/bank validation and a
  desktop .bboyproj container. No modification to device flash storage.
- Add Companion v0.14 Projects / Sync UI (distributed as a separate Mac ZIP).

CURRENT UNIT: hardware-tested FM-1_750 / Stage G.
PROPOSED BUILD: FM-1_751 — review only; do not flash before independent audit.
REFERENCE RECOVERY: hardware-tested FM-1_999 and FM-1_750.

SOURCE INSTALL (run inside ~/Documents/GitHub/fm1-pocket-sampler):
  unzip -o ~/Downloads/FM1_BBoy_Beta72_ProjectSync_Source_Patch.zip
  python3 -m unittest discover -s tests -p 'test_beta72_projectsync.py' -v
  bash ./scripts/build-beta72-project-sync-macos.sh

UPLOAD to ChatGPT when complete:
  hardware/ac791n/build/Beta72_ProjectSync_Review_Bundle.zip
  (No hardware update before independent binary audit.)

MAC COMPANION v0.14 (SEPARATE ZIP)
- Download FM1_BBoy_Companion_v140_ProjectSync_Mac.zip and extract it.
- Installer remains Finder-clickable with automatic backup of older app.
- The new Project Sync tab refuses any USB project transfer unless FM-1_751
  is installed and confirms its firmware identity. No firmware upload actions.
- No need to install v0.14 before Beta 7.2 firmware has been audited.

HOW SAVING WILL WORK AFTER FIRMWARE APPROVAL
1. Stop playback & recording; release all FM-1 keys.
2. HOME -> tap REC to create Stage D RAM snapshot.
3. Companion -> Projects / Sync -> select 'Felucca' IN and OUT.
4. Save FM-1 song to Mac -> .bboyproj archive (no overwrites).
5. If the prepared A/B/C sample bank matches song's exact SHA256, Companion
   embeds that bank in the project. If not, it saves the song and warns.
6. To reload: open .bboyproj, explicitly confirm loss of unsaved hardware RAM,
   send to FM-1. Full CRC32, bank SHA and 7-section semantic validation occur
   on hardware before the live musical state is recalled.
7. No onboard power-cycle saving yet; no desktop WAV/stems render yet.

PROTOCOL AND GUARDS
- Proprietary SysEx manufacturer ID 0x7D, project namespace 42 42 01.
- Commands 10 INFO, 11 READ, 12 BEGIN, 13 WRITE, 14 COMMIT, 15 ABORT;
  responses command+40; nonces + location-index + 7-bit checksum.
- Blocks 32 bytes, transported as high/low nibbles; retries idempotent.
- No flash read/write/erase in project service; Stage G gap read remains.
- Stage D BBP1 parser already permits 8192 bytes. Project Sync bounds
  transferred records to 7616 bytes (Stage I journal slot cap).
- Stage I calculates 7473 byte MAX Stage D song; 143 bytes spare.
- Device only serves/receives while the musical state is idle.
- BEGIN intentionally invalidates previous RAM snapshot. Failed uploads
  keep invalid snapshot; original running song is unchanged until COMMIT.
  An interrupted upload cannot masquerade as a valid project.
- All eight offline tests pass locally: native C device handler + actual BBP1
  codec, max Stage D record, Mac protocol framing and project archive.

IMPORTANT SAFETY GATES
- A successful Mac compilation is NOT hardware approval.
- Independent comparison to audited FM-1_750 firmware and stock V15 files,
  actual linker RAM headroom, real OTA version and bank preservation REQUIRED.
- Existing Stage G read-only flash investigation stays unchanged.
- Physical gap 0x93000..0x97000 remains NOT AUTHORISED FOR DEVICE WRITES.

TECHNICAL DIFFERENCE VS BASELINE
- Adds bb72_project_sync.c include + read-only/volatile SysEx dispatcher.
- Preserves existing strict parent source/hash and protected code checks via
  exact reverse-shadow of only three new Stage 7.2 anchors.
- Identity FM-1_751 differs from installed FM-1_750.
- Does not modify the proprietary OTA loader or install tool.
