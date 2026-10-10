B-BOY BETA 5.5 FIX1 — FM-1_959
================================

Corrects the Beta 5.5 source-builder STOP:
  STOP: Beta53 synth keybed capacity caption: expected one anchor, found 0

Root cause: The old "2-VOICE KEYBED TEST" screen text no longer exists
in the Beta 5.4 FIX1 generated source. Beta 5.4 shows:
  "PRESETS = 128 FACTORY PATCHES"

FIX1 updates ONLY the synth-screen legend in bb430_render_synth() to:
  "128 PRESETS - 4 VOICE FM"

The patch still fails closed if the known Beta 5.4 source anchor is
missing/duplicated. It also updates its expected generated-source marker
and replaces the synthetic old-caption test fixture with a realistic Beta
5.4 UI fixture. New regression coverage asserts the anchor is scoped to
the correct C function.

Unchanged from Beta 5.5:
- 4 FM voice allocator and note-priority rules
- FM DSP saturation and headroom protections
- 128 original preset bank, uppercase-on-LCD normalization
- 16 BB-01 drums / 16 sequencer lanes, A/B/C, mixer and LCD scheduler
- Identity FM-1_959

INSTALL (requires previous working Beta 5.4 FIX1 source in your checkout):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta55_Source_Patch_FIX1.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta55_*.py' -v
  bash ./scripts/build-hardware-beta55-macos.sh

Please upload the resulting Beta55 .fwsc and both reports for independent
review BEFORE flashing hardware. This is a source patch, NOT an approved
firmware image. Keep Beta 5.4 for recovery/rollback.
