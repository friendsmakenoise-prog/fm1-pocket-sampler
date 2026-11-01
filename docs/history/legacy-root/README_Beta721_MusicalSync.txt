B-BOY BETA 7.2.1 -- PROJECT SYNC MUSICAL STATE, SOURCE REVIEW ONLY

INSTALL: merge all files in this archive into ~/Documents/GitHub/fm1-pocket-sampler

1. cd ~/Documents/GitHub/fm1-pocket-sampler
2. unzip -o ~/Downloads/FM1_BBoy_Beta721_MusicalSync_Source_Patch.zip
3. python3 -m unittest discover -s tests -p 'test_beta721_musicalsync.py' -v
4. bash ./scripts/build-beta721-musical-sync-macos.sh

UPLOAD: hardware/ac791n/build/Beta721_MusicalSync_Review_Bundle.zip
DO NOT FLASH FM-1_752 until independent binary audit passes.

What changed:
- Pinned BBP1 v1's seven sections remain compatible with older .bboyproj.
- Optional eighth section saves synth PRINT events, their MIDI pitches, bass
  ARP PRINT events and user chord intervals, including ticks and gate lengths.
- Legacy 7-section restore explicitly clears live printed-ARP arrays.
- 7,616-byte RAM/USB cap; too-large song -> SNAPSHOT FULL, no truncation.
- Existing firmware 751 and USB transport remain the parents.
- Test bridge is included LATE, after all synth & bass arrays.
- Companion v0.14.1 available separately, supports both 751 and 752.
- This source bundle also includes the Mac C-test index() collision fix.

NOT IN SCOPE: physical flash writes, permanent onboard saving, offline WAV
rendering, new effects, sample ROM changes, or changing the working synth DSP.
