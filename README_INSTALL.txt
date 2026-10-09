FM-1 B-BOY EDITION — HARDWARE BETA 5.2 FIX2 / INDEPENDENT DRUM LANES
===============================================================

PATCH INPUTS
------------
- A working checked-out fm1-pocket-sampler repository on your Mac.
- The previously installed successful Beta 5.1 FIX2 overlay.
- Original official FM-1 V15 reference in hardware/ac791n/reference/FM-1.fwsc.
- Existing pinned SLOOP dependency and Jieli toolchain / Docker used for Beta 5.1.
- The physical FM-1 must NOT be connected for the build / unit tests.

INSTALL + BUILD (four commands)
--------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta52_Source_Patch_FIX2.zip -d .
python3 -m unittest discover -s tests -p 'test_beta52_*.py' -v
bash ./scripts/build-hardware-beta52-macos.sh

OPTIONAL: repeat all existing Beta 5.1 source-data tests:
python3 -m unittest discover -s tests -p 'test_beta51_*.py' -v

If you keep your repo in another folder, cd into that location instead.

THREE OUTPUTS — SEND ALL THREE FOR INDEPENDENT AUDIT BEFORE FLASHING
-------------------------------------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta52.fwsc
hardware/ac791n/build/Beta52_Build_Report.txt
hardware/ac791n/build/Beta52_Preflight.txt

STRICTLY CANDIDATE FIRMWARE; DO NOT FLASH UNTIL AUDITED.

TARGET HARDWARE VERSION: FM-1_954 (8-character uploader-safe identity)
-----------------------------------------------------------------------
5.2 functional delta:
- Drum page keeps its performance/audio functions.
- Drum sequencer has 8 independent event lists (up to 128 timed hits/pad),
  with 96-PPQN tick resolution and a shared 1–4 bar pattern length.
- Press any of the original 8 left drum keys while on the DR SEQ page to
  select that pad's sequence, audition its sound, and (when recording or in
  stopped step-entry mode) write it to that individual lane.
- Single 64-cell window shows the selected lane only. K2 scrolls through
  editable steps; moving past 64 accesses page two for high-grid 4-bar loops.
- PRESETS: selected pad grid 1/8,1/16,1/32,1/8T,1/16T.
- ALGORITHM: selected pad swing 50–75% on non-triplet grids.
- K1: shared drum pattern length 1–4 bars (desktop style).
- K2: selected pad edit step; K3 BPM; K4 entry velocity.
- REC clears DR pattern at the start of the take, then auto-overdubs after
  the actual drum pattern length. OVR keeps pattern. WAIT puts the first hit
  at tick zero. FREE/CURR/QNTZ use the selected drum's grid/clock.
- FX quantises the currently selected drum ONLY.
- SEL short erases selected pad's edit-step hits; hold SEL undo snapshot.
- OCT+ toggles mute for the currently selected drum pad.
- HALF/DOUBLE modifies all eight drum patterns together.
- Per-hit velocity feeds the old Beta 5.1 drum mixer at the new hit's onset,
  retaining the previous hit level throughout its retrigger fade.

Preserved:
- Beta 5.1 exact encoded drum data (including all 8 .wav source hashes).
- A/B/C sampler audio, trim/chops, DX voices, FM poly/chord/arp/print.
- Click/count-in, global transport and other sequencer-track architecture.
- Protected factory boot, OTA, USR/config and factory image layout.

LIMITATIONS / TESTS NEEDED
--------------------------
- Build-time host tests exercise event storage, simultaneous hits, mutes,
  timing, quantising, half/double, undo and second-page display calculation.
- ONLY the Mac's actual pi32v2 toolchain can confirm final C integration,
  flash/RAM sizes and linker layout. Do not claim this stage passed locally.
- Real-device mixer CPU stress, keys, audio duck/fades and UI responsiveness
  must be tested after separate firmware structural audit.
- Power-off saving of newly created sequences/sample banks remains a later
  milestone; Beta 5.2 does NOT add persistence for user musical data.

KNOWN GOOD FALLBACK: FM1_BBoy_Hardware_Beta51.fwsc, identity FM-1_953.
The separate archive includes rollback and original official V15 reference.

FIX1 (2026-10-09): atomic balanced encoder source replacement fixes
"Beta 4.4 C function brace scan ran off end of source". No drum engine
or audio-bank changes. See CHANGELOG_BETA52_FIX1.txt.

FIX2 (2026-10-09): forward-declare bb52_init before bb430_init and remove
obsolete variable from old shared-mask dispatcher.  Added native compiler
regression and generated-source order guards.  See CHANGELOG_BETA52_FIX2.txt.
