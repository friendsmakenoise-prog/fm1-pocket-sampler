B-BOY COMPANION v0.14.31 — FM-1_784 STAGE M — FIX 2
===================================================
This is a COMPLETE stand-alone native Mac Companion installer derived from the
user-supplied v0.14.30 FM-1_783 Preview installer ZIP. It is NOT a modification
of the existing installed B-Boy Companion.app.

Reason for previous STOP:
The previous patcher assumed that an installed B-Boy Companion.app contained
FM783 Python files directly under Contents/Resources. The user-provided v0.14.30
Preview instead carries them under an installer bundle's CompanionRuntime,
then copies them to a differently-named application. The original installed
B-Boy Companion.app may be from an earlier version. Fix 2 never requires it.

SCOPE
- FM-1_784 is explicitly accepted alongside FM-1_783 for full 78-byte mixer FX.
- Legacy FW IDs 751..778 retained. 779..782 and >=785 remain unsupported.
- BBP1 records (up to 7,616B), CRC, bank fingerprints, SysEx opcodes 0x10..0x15,
  audio engine/EVO4, bank compiler 773->774 constraints all preserved.
- No onboard flash write or erase, no ROM reads or firmware flashing.
- Native host is compiled & signed on the Mac using existing Apple clang toolchain.

From ~/Documents/GitHub/fm1-pocket-sampler:
  unzip -o ~/Downloads/FM1_BBoy_Companion_v1431_FM784_StageM_FIX2.zip
  python3 ./FM1_BBoy_Companion_v1431_FM784_StageM_FIX2/Install\ B-Boy\ Companion\ FM784\ Stage\ M.app/Contents/Resources/CompanionRuntime/test_bboy_fm784_stageM.py
  zsh ./FM1_BBoy_Companion_v1431_FM784_StageM_FIX2/Install\ B-Boy\ Companion\ FM784\ Stage\ M.app/Contents/MacOS/InstallBBoyCompanion

The installer creates, signs and opens ~/Applications/B-Boy Companion FM784 Stage M.app.
Existing B-Boy Companion.app and B-Boy Companion FM783 Preview.app untouched.
If that named destination already exists, installer stops rather than overwriting.

HARDWARE CHECKS
1. Verify FM-1_784 boots, all A/B/C banks play normally, and MIDI USB identity works.
2. Start new Companion; Refresh USB ports. Open .bboyproj on Mac (offline first).
3. For hardware RAM snapshot: stop transport/record, release keys, HOME > tap SAVE.
4. Save FM-1 song to Mac with a unique new filename; confirm 78-byte FX snapshot.
5. Only on disposable RAM song and an exact matching sample bank, test Send Project;
   this intentionally REPLACES current live RAM snapshot, NOT flash.
6. This does NOT provide permanent onboard saving or full flash backup.

Never use the legacy sample compiler to update FM-1_784. It remains pinned to 773->774.
Do not attempt NOR flash write/erase until verified backup and ownership proof.
