B-BOY BETA 5.5 FIX2 — FM-1_959
================================

Fixes the inherited source validator STOP:
  STOP: Beta 4.3.2 mono-handoff source gate failed:
        ['BB_MONO_XFADE_SAMPLES - i']

ROOT CAUSE
The 5.5 four-voice renderer retained the 64-sample mono handoff fade,
but used the spelling `BB_MONO_XFADE_SAMPLES-i` with no spaces. The
original 3.4.1 / 4.3.2 inherited build gates check for the exact source
text `BB_MONO_XFADE_SAMPLES - i`. They rejected the new renderer even
though its operation was mathematically identical.

FIX2
- Restores the exact historical 64-sample handoff expression IN the live
  four-voice FM render routine. No DSP arithmetic or sound changes.
- Adds a fail-closed generated-source check for the full live FM function,
  including both the original fade expression and pending-note commit.
- Adds a focused regression test that reproduces the missing legacy
  source-gate marker, and extends the full 5.4 fixture test.

FIX1 remains included: the synth-page legend patch correctly targets the
Beta 5.4 128-preset UI instead of the old Beta 4.7 two-voice caption.

UNCHANGED
- Four-voice experiment, voice priority, release/retrigger code
- DSP saturation/headroom, full 128 original preset bank
- 16 BB-01 drum samples and 16 sequencer lanes, A/B/C, mixer, LCD and LEDs
- Product identity FM-1_959

INSTALL (over a project checkout with all earlier Beta 5.4 FIX1 sources):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta55_Source_Patch_FIX2.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta55_*.py' -v
  bash ./scripts/build-hardware-beta55-macos.sh

The source patch includes NO preapproved firmware binary.
Do NOT flash Beta 5.5 before the produced FWSC, build report and preflight
are independently reviewed. Keep working Beta 5.4 available for rollback.
