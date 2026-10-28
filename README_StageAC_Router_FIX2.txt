FM-1 B-BOY — STAGE AC / FM-1_791 — ROUTER AND PINNED-SOURCE FIX 2
==================================================================

Fixes TWO reported stops AFTER the previous 20-byte headroom correction:

1) tests/stageAC/test_source_gates.py used the current generated
   build/beta43_src/bboy_beta43.c as a presumed FM-1_790 input. A previous
   Stage AC build can leave that file ALREADY patched, causing false
   "USB service anchors missing or ambiguous" errors. This test now
   reconstructs FM-1_790 from the pinned compressed FM-1_785 fixture through
   the reversible Stage V and Stage W controls, checks its exact reviewed
   SHA-256, then verifies Stage AC can apply and reverse exactly.

2) The inherited Beta 7.2.1 linker rejects "source write gate changed" if
   its EXACT project/OTA fallback dispatch statement is missing. Stage AC's
   first receiver inserted a new condition within that statement. This fix
   keeps the legacy dispatch statement BYTE FOR BYTE and wraps it in a small
   outer condition: only a consumed BBX1 packet bypasses legacy processing.
   The firmware OTA-only physical write gate is NOT changed.

This fix does NOT change the BBX1 packet parser, project NOR journal, existing
samples, FM presets, physical flash rights, or protected 16-KiB app reserve.
The headroom seen in your previous link (16,396 / 16,384 required) is only
12 bytes: JieLi MUST measure a fresh full link. If the new wrapper changes
code size enough to miss the reserve, the build correctly STOPS.

Mac — 4 commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAC_FM791_Router_Gate_FIX2.zip
bash scripts/run-stageAC-bbx1-macos.sh
bash scripts/build-beta903-fm791-macos.sh

If PASS, upload:
hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip

DO NOT FLASH FM-1_791. Review linked firmware and ELF first.
Current physical FM-1_790 remains the proven project SAVE/LOAD baseline.
