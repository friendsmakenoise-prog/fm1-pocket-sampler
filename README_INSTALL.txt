B-BOY HARDWARE BETA 4.7.1 — RETRIGGER + UPLOADER ID FIX2
======================================================

Apply this source overlay to your existing fm1-pocket-sampler repository AFTER
installing the working Beta 4.7 source patch. This FIX2 package overwrites only the original Beta 4.7.1 overlay
source/build script and contains NO precompiled firmware. The firmware
package ID is now FM-1_948 (eight bytes); the underlying 4.7.1 application
remains FM-1_9471 and is unchanged. Beta 4.7 (FM-1_947) remains
your confirmed two-voice rollback. The full firmware build still requires the
pinned JieLi/SLOOP toolchain and frozen official V15 package.

HOW TO INSTALL (macOS)
----------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta471_Source_Patch_FIX2.zip -d .
python3 -m unittest discover -s tests -p 'test_beta471_*.py' -v
bash ./scripts/build-hardware-beta471-macos.sh

If your stock V15 reference is not stored in hardware/ac791n/reference/FM-1.fwsc
(standard path), pass its actual path explicitly to the build shell script.

AFTER BUILD: THE NEW FIRMWARE REPLACES THE OLD 9-CHAR BUILD UNDER THE SAME FILENAME.
DO NOT FLASH YET. Upload these three files for review:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta471.fwsc
  hardware/ac791n/build/Beta471_Build_Report.txt
  hardware/ac791n/build/Beta471_Preflight.txt

FIRST LISTENING CHECK AFTER PACKAGE REVIEW
------------------------------------------
* SYNTH > PIANO 1: rapidly tap one note ten times. No missing notes expected.
* SYN LEAD 1, SYN PAD 1, BASS 1 and SYN BASS 1: repeat same test.
* Hold one note, play and release a second, immediately play a third.
  First held note must keep sustaining; third must sound after second release.
* Hold two notes, press a third; third is still deliberately ignored.
* Release a new note before a 64-sample block completes: must NOT sound later.
* Cycle presets after released tails, check for missing/delayed notes.
* Start transport and check A/B/C, click, DR and FM SEQ timing unchanged.
* Listen closely for an audible pop on repeated-note transitions.

POLYPHONY LIMITS
----------------
Live SYNTH keyboard: maximum 2 simultaneous held FM notes while transport
stopped. The FM sequencer is still MONOPHONIC. Patch algorithms and envelopes
have NOT changed; this is purely voice allocation and click-safe recycling.
