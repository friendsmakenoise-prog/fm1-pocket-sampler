FM-1 B-BOY BETA 5.3  /  BB-01 16-HIT KIT + FIVE-CHANNEL MIXER
===========================================================
Candidate FWSC identity: FM-1_956 (8 chars, uploader-compatible).
SOURCE PATCH FIX1: corrected eight original drum-size static assertions and
C mixer gain declaration order. See CHANGELOG_BETA53_FIX1.txt.
Last hardware-confirmed baseline: Beta 5.2.1 / FM-1_955.

IMPORTANT: This ZIP CONTAINS SOURCE, NOT COMPILED FIRMWARE. Run the
cross-compiler on your Mac, upload all three build outputs for independent
review, and DO NOT FLASH before that review.

INSTALL IN EXISTING MAC REPOSITORY
----------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta53_Source_Patch_FIX1.zip -d .

# Unit/source tests (no firmware upload; must pass):
python3 -m unittest discover -s tests -p 'test_beta53_*.py' -v
python3 -m unittest discover -s tests -p 'test_beta521_*.py' -v
python3 -m unittest discover -s tests -p 'test_beta52_*.py' -v

# Reuse the existing pinned toolchain, Docker and stock V15 reference:
bash ./scripts/build-hardware-beta53-macos.sh

THE THREE FILES TO SEND FOR THE USUAL CHECK
-------------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta53.fwsc
hardware/ac791n/build/Beta53_Build_Report.txt
hardware/ac791n/build/Beta53_Preflight.txt

WHAT HAS CHANGED
----------------
* Sixteen exact desktop prototype WAV source files, converted on the local
  Mac checkout. Git blob SHA1 for every file is checked BEFORE encoding.
  No replacement or substitute samples are silently used.
* Carefully mixed 12/16/24-kHz mono, 8-bit G.711 u-law per-voice sample data.
  Anti-aliasing during downsample and source-rate-correct playback steps.
* Sixteen separate drum sequencer lanes in the same Beta 5.2.1 UI.
  The proven first eight physical-key positions remain intact. Keys 9-16
  add Kick Sub, Snare Thick, Lo-fi Hat, Bongo, Crash, Ride, Triangle, Thumbs.
* A/B/C/FM/DR actual audio gains in mixer. K1 A; K2 B; K3 C; K4 FM;
  SELECT DR. Start 100/100/100/65/100 percent. Physical master unchanged.
* Mixer white keys 1-5 (physical note positions 0,2,4,6,7) mute sources.
  LEDs indicate mixer mutes and selected unmuted drum pad, plus actual
  sequencer, REC, click, count-in, FM performance states.
* DRUM page now shows original sixteen-pad kit positions and selection.
* Screen DMA / prepared frame path remains the tested 5.2.1 implementation;
  no speculative low-level LCD changes after the occasional brief freeze.

REVIEWED LIMITATIONS
--------------------
* Audio patches, patterns and mixer levels still do NOT persist across power off.
* User drum sample upload will require protected nonvolatile flash partition,
  USB transfer and desktop editor support: explicitly future Beta work.
* 5.3 includes 16 drum *lanes* and voices. Desktop hi-hat choke-group
  behaviour is not yet part of this minimal-risk hardware extension.
* Drum sample sonic quality, 16-sound load, UI, mixer click behaviour and
  device stability need real hardware testing AFTER safe candidate review.
* Private/user-approved prototype sample source; commercial redistribution
  rights are a separate question.
* The new source build has NOT been cross-compiled in this environment. It
  has fail-closed source, payload, linked-size, RAM and boot-layout gates.

SAFETY
------
* Inherited Beta 5.2.1 -> 5.1 source validation is run first.
* A/B/C loop bytes and all eight factory FM voice bytes checked in output.
* All sixteen converted drum payloads must appear exactly once in app.
* 16 KiB MINIMUM unused app space (builder aborts if violated).
* RAM / flash-text budgets enforced; stock V15 repacker and preflight reused.
* Original protected boot, OTA, filesystem metadata and data partitions
  are preserved by the inherited byte-constrained repacker.
* KEEP THE PREVIOUS FM-1_955 FWSC FOR RECOVERY.
