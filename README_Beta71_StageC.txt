B-BOY BETA 7.1 — STAGE C REVISION 3 (RAM SAVE) — COMPILER / REBANK GUARD FIX
==============================================================================

WHAT CHANGED AFTER REVISION 2 FAILED ON YOUR MAC
------------------------------------------------
1. Test test_pinned_source_patch now allows exactly two approved input states:
   pristine Stage B source SHA256 e5291b3d1cc3de9abfb3d28de026b5e2dba058c24cd7f8c98b76e0afaca2fc8b
   and the prior generated Stage C source SHA256 c521add97c0ea219e6476332f3084c35615e93c63275759ea46d85834cb99721.
   ALL other source hashes are rejected. Tests don't alter the source.
2. The source linker relocates ROM sample assets after adding RAM SAVE code.
   The old fixed offsets (A 0x45007, B 0x57C07, C 0x6A807) are valid for
   older Beta699 / Companion FM-1_997, but not assumed valid for new code.
   The revised builder now seeks 64-byte UNIQUE sample data signatures and
   validates each ENTIRE 76,800-byte original ROM asset against SHA256s
   extracted from pinned, hardware-tested Beta699 firmware. A/B/C must be
   contiguous, in order, within 64 KiB of approved offsets, and their joint
   checksum must match. If any check fails, the builder STOPS — no rebank.
3. The FM-1_997 custom bank is copied ONLY into those verified locations,
   preserving linked audio addresses. The independently pinned FM-1_997
   firmware checksum and exact sample-bank digest are still required.
4. Byte-for-byte candidate readback confirms that restoring the old original
   samples and original identity yields the EXACT compiled app again: any
   change outside audio+identity blocks is rejected.
5. No stale candidate / reports / review ZIP survive a failed new build.
6. On a successful Mac build, a single review ZIP is generated to support
   independent audit without collecting multiple loose files.
7. The freestanding C compile repair from revision 2 is retained.

ALL HARDWARE SAFETY LIMITATIONS FROM PREVIOUS REVISION STILL APPLY
------------------------------------------------------------------
- Firmware candidate version FM-1_998. Hardware-confirmed recovery FM-1_997.
- No extra flash writes or erases. No persistent storage permissions.
- HOME short REC captures RAM sequencer snapshot; HOME hold REC 900 ms restores.
- Transport/audio/record must be idle. Power cycle discards RAM snapshot.
- Snapshot covers basic 5x64 sequencer events, per-lane lengths/grid/swing/
  mutes, bass note row and BPM only — NOT full desktop project state.
- Original official V15 stock input, vendor boot/recovery and VM must survive.
- This update has NOT been compiled using the user's JieLi toolchain and has
  NOT been flashed to the physical FM-1. DO NOT FLASH review candidate before
  uploading it for an independent binary audit and explicit review.

PRE-FLIGHT OFFLINE CHECKS ON DEVELOPMENT HOST
---------------------------------------------
- 11 Stage C Python/C tests passed or skipped only due to missing Mac inputs.
- Genuine Beta699 original ROM A/B/C full hashes verified.
- Synthetic 4096-byte relocation through actual FWSC packer passed all
  CRC/JLFS/identity/sample-readback checks.
- Real Mac hardware build still required. The compiler may reveal another
  layout change; verification will STOP rather than guessing.

USUAL FOUR MAC COMMANDS
-----------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta71_StageC_RAM_Save_Compiler_Fix_v3.zip
python3 -m unittest discover -s tests -p 'test_beta71_stageC.py' -v
bash ./scripts/build-beta71-project-stageC-macos.sh

AFTER BUILD
-----------
Upload ONLY the report/review artifact generated under:
 hardware/ac791n/build/Beta71_RAM_Review_Bundle.zip

This ZIP will contain the FM-1_998 review candidate, compiled intermediate
Beta699 image, source file and build reports. Please upload here rather than
committing the review ZIP, generated firmware or your samples to GitHub.
You can manually push the patch SOURCE / tests / scripts to your repo as usual.

If the build still says STOP, send the exact error text. DO NOT FLASH.
