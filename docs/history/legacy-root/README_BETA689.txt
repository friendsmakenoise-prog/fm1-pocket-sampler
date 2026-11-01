FM-1 B-Boy Beta 6.8.9 / expected FM-1_986
BASS TEN PATCHES + BASS NOTE ATTACK SOFTENING -- SOURCE PATCH ONLY
================================================================

INSTALL BASE
------------
Use the user's already-working Beta 6.8.8 / FM-1_985 checkout on Mac.
This is a new additive patch; no reinstallation of previous ZIPs required.

  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta689_Ten_Bass_Sounds_Attack_Smoothing_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
  bash ./scripts/build-hardware-beta689-macos.sh

UPLOAD FOR INDEPENDENT BINARY AUDIT BEFORE FLASH:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta689.fwsc
  hardware/ac791n/build/Beta689_Build_Report.txt
  hardware/ac791n/build/Beta689_Preflight.txt

NEW
---
Presets #1-6 remain unchanged: ROUND / BOOM BAP / RUBBER / REESE /
ACID BITE / DX SLAP.
Four added Bass presets selected using PRESETS on the MAIN BASS page:
  #7 PUNCH 808 -- root with brighter short harmonic attack
  #8 WOOD BASS -- woody upper partials over long root
  #9 FM GROWL -- strong operator-modulated midrange plus clean root
  #10 GARAGE REED -- nasal FM edge and light third harmonic

Every preset retains the existing Bass 6-op voice and C2-D4 keyboard mapping.
Preset choices are provisional sound-design candidates: no measured hardware
frequency response, subjective audition or automatic loudness match is claimed.

New Bass-only mono retrigger smoothing: 128 audio samples (~2.90ms @ 44.1kHz).
Uses a short crossfade between the previous Bass output sample and new voice
output rather than initializing every note with a hard output discontinuity.
No extra synthesized voices, allocation, interrupt changes or new CPU division.

RETAINED
--------
- FM Synth six voices, factory sounds, verified improved 6.8.8 FM gain curve
- Independent dual LFOs with FM/Bass volume sends
- Bass 256-event printed ARP lane, mono held-note gate recording, sequencer
- Sampler A/B/C, drums, mixer/mutes, global transport and click/count-in
- JieLi pinned V15 stock bootloader, boot config and recovery banks
- Physical FM-1_980 and newer backup images are never modified by patch ZIP

SAFETY
------
Offline 121/121 Python regression tests including host-side C compile/run.
32-bit clang -Os freestanding Bass edge function compiles without unresolved
64-bit arithmetic runtime symbols. This is NOT a full JieLi target build.
Your Mac must compile it, provide outputs for independent image audit, and
only then the controlled FM-1 flash can be approved. Never flash a ZIP.

HARDWARE SMOKE TEST AFTER AUDIT
------------------------------
- Browse all ten names from BASS main, check both ends of PRESETS rotation
- Trigger existing ROUND / REESE / DX SLAP: compare tone and attacks
- Trigger PUNCH 808 / WOOD BASS / FM GROWL / GARAGE REED
- Test quickly retriggered notes, long sustained notes and note release
- Run Bass ARP print + playback through fast sequence; check transients
- Run multiple FM voices + Bass + drums + samples to check CPU/audio glitches
- Check global LFO volume routes and the FM mixer gain remain correct

LIKELY NEXT
-----------
Following user audition, refine presets/levels, then add shared LFO pitch +
FM index/timbre routes with UI (real filter cutoff still pending a filter DSP).
