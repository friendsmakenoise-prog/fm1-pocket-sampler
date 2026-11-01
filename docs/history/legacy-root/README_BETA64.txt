B-BOY EDITION 6.4 — EXPERIMENTAL SEVENTH MONOPHONIC FM BASS
===========================================================
Target: FM-1_971 / source overlay on hardware-tested Beta 6.3.1 FM-1_970.
The 6 existing FM voices remain separate from a NEW seventh 6-op MSFA voice.
Beta6.4 is an EXPERIMENTAL Mac source build only; no hardware testing yet.

CONTENTS OF SOURCE PATCH
  hardware/ac791n/tools/build_beta64.py
  scripts/build-hardware-beta64-macos.sh
  tests/test_beta64_bass.py
  tests/test_beta64_ui_compile.py
  README_BETA64.txt

INSTALL (working local GitHub checkout with Beta6.3.1 already present):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta64_Mono_Bass_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta64*.py' -v
  bash ./scripts/build-hardware-beta64-macos.sh

AFTER BUILD (BEFORE FLASH): upload these three files to ChatGPT:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta64.fwsc
  hardware/ac791n/build/Beta64_Build_Report.txt
  hardware/ac791n/build/Beta64_Preflight.txt
Do NOT flash before independent report/binary audit. Keep known-good
Beta6.3.1 FM-1_970 and official stock V15 recovery available.

CONTROLS
  HOME: 5 destinations: SAMPLER / SYNTH / BASS / DRUM / MIXER.
        Turn SELECT then press SELECT to enter; HOME returns.
  BASS: physical 27-key bed plays mono C1–D3 (MIDI 24–50).
        PRESETS = one of 6 original bass timbres:
           808 SUB / BOOM BAP / RUBBER / REESE / ACID BITE / DX SLAP
        ALGORITHM = ARP OFF / UP / DOWN (no CHORD expansion).
        K1 bass voice level 0–100 (initial 75).
        K2 gate 10–100%, K3 ARP rate 1/32, 1/16, 1/8.
        SEQ = open separate bass sequence screen.
  BASS SEQ: 64 x 1/16 steps, initial 16.
        K1 length (1–64 steps), K2 step cursor, K3 BPM, K4 gate.
        With transport STOPPED, a note key sets the selected step.
        With transport PLAYING, REC arms quantised live note entry.
        SELECT clears selected step (with one-step undo snapshot).
        GLO clears bass pattern; FX restores last snapshot.
        OCT+ toggles bass sequence playback on/off.
        SEQ returns to live bass screen. PLAY is global transport.
  MIXER: original K1–K4/SELECT control A/B/C/FM/DR; ALGORITHM = BASS.
        First six white-key mute toggles now include BASS on white key 6.

DESIGN/RISK NOTES
- No BASS voices are borrowed from existing FM allocator; bass is an
  independent MSFA voice/buffer. FMUS stress-testing with 6 FM+1 bass+16 DR
  is MANDATORY before any CPU capability claims.
- ARP works with transport and without it when on BASS instrument page.
- Dedicated bass pattern is separate from inherited FIVE legacy track arrays
  to avoid corrupting their fixed-size event/undo/mixer tables.
- Existing drum pad K4 per-pad volume, drum clear/resize, FM chords and
  sample banks are unchanged. LED shimmer unresolved and intentionally parked.
- No glide, filter, saving or editable FM operator patch definitions yet.
- Six patches are bounded 6-operator variants generated from original DX7
  init patch; timbres require real device audition and subsequent refinement.
- New bass sequence and levels reset on power-off. CPU headroom is not proven.
- Target is not expected to be crash-proof or production-ready. If flashing
  is later approved after independent audit, first test low levels and stop
  if audible glitches, freezes, warm enclosure or recovery symptoms occur.
