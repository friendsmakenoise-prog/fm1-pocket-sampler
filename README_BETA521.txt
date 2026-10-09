FM-1 B-BOY EDITION — HARDWARE BETA 5.2.1 / DRUM SEQUENCER UI FIXES
=================================================================

NEW TARGET: FM-1_955 (8-character uploader-safe identity)
BASED ON: user's hardware-working Beta 5.2 / FM-1_954.
NOTE: this is a source-only candidate. Never flash before .fwsc+report+preflight audit.

NEW BEHAVIOUR
-------------
DRUM -> SEQ, stopped with REC OFF:
  First drum-key press SELECTS its lane and AUDITIONS the sound; it will NOT
  create or replace a sequencer hit. Press the SAME key a SECOND time to add
  a hit at that drum's current K2 edit step. Switching to another drum resets
  the selection latch. Re-entering Drum SEQ starts with a selection-only tap.

REC / OVR / WAIT:
  First played key immediately records as before; NO double-tap required
  during recording. Live playback without recording also just selects/auditions.

LCD FIXES:
  - Correct row-four dirty mask: it crosses BOTH 24px strips 5 and 6.
  - For DR SEQ, completed prepared strips are displayed even when newer
    dirty marks arrive. Dirty remains set, so newer imagery then follows.
    Page entry and lane changes discard obsolete prepared frames.
  - Eliminate repeated 64 * up to 128 event scans in EACH LCD strip:
    per-page occupancy is precomputed once for up to 64 cells.
  - Four-bar 1/32 patterns track playhead through both 64-cell pages.
  - Display feedback changes from KEY SELECT to KEY ADD HIT after first tap.

UNCHANGED
---------
  - All eight compressed drum audio bytes and their decoding/voice handling
  - A/B/C sampler sound banks, FM voice tables, FM sequencing, original FX
  - Sequencer recording and drum-lane event engine itself
  - Stock V15 bootloader, flash map, configuration, OTA and reserved regions
  - No project/sample persistent saving (separate future feature)

REQUIREMENTS
------------
1. Existing ~/Documents/GitHub/fm1-pocket-sampler checkout with Beta 5.2
   FIX2 overlay already installed (as used for working FM-1_954).
2. Existing Beta 5.1 FIX2 source, all original input WAVs, and official stock
   V15 reference at hardware/ac791n/reference/FM-1.fwsc.
3. Same pinned SLOOP dependency, JieLi toolchain and Docker Desktop as before.

INSTALL + BUILD
---------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta521_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta521_*.py' -v
bash ./scripts/build-hardware-beta521-macos.sh

Optional: rerun earlier Beta52 and Beta51 tests too:
python3 -m unittest discover -s tests -p 'test_beta52_*.py' -v
python3 -m unittest discover -s tests -p 'test_beta51_*.py' -v

SEND ALL THREE FOR AUDIT — DO NOT FLASH WITHOUT REVIEW
-------------------------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta521.fwsc
hardware/ac791n/build/Beta521_Build_Report.txt
hardware/ac791n/build/Beta521_Preflight.txt

TEST STATUS
-----------
7 new host tests: passed (C11 compilation plus source-level regressions).
8 inherited Beta52 host tests: passed.
Target pi32v2 cross-compilation and live LCD behaviour: must be verified on Mac
and then on actual FM-1 hardware. Do not treat host tests as a hardware pass.

ROLLBACK
--------
Hardware-proven Beta52 (FM-1_954) is included in the Development Archive,
with Beta51 (FM-1_953) as prior fallback and V15 stock for reference only.
