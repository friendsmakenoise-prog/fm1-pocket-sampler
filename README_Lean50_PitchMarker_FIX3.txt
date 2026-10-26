FM-1 B-BOY FM-1_785 — Lean50 PITCH TEST linked marker FIX3
===========================================================

Problem:
  The FM-1_785 Lean50 source compiled, but the inherited Beta 3.5/3.6
  linked-binary checks stopped when the original 155-byte DX7 diagnostic
  voice containing 'PITCH TEST' disappeared. The Lean50 edit had severed
  the existing fallback from bb54_voice_data() to the legacy diagnostic bank,
  so the linker legitimately discarded the unreferenced payload.

Change:
  Restore the original, bounded legacy diagnostic/engineering voice fallback
  for IDs >=128. Keep the separate 50-entry compact factory bank for IDs
  0..127, with ID->compact slot lookup and the missing-ID guard. The normal
  encoder still visits only the 50 curated factory IDs. Existing current
  BBP1 missing-ID rejection remains in the FX snapshot source.

The old inherited marker requirements are NOT removed, mocked or bypassed.
The tiny legacy voice arrays stay live while we get the smaller factory bank
built. This makes savings modestly smaller than a wholesale diagnostic removal,
but is a clean way to keep the pinned historical audio gates intact.

TESTS: 7/7 offline source tests PASS, 0 skipped, using pinned original
Beta896 SafeBridge review ZIP instead of already-transformed generated .c.

Contents:
 hardware/ac791n/tools/beta897_lean50_controls.py
 tests/test_beta897_lean50.py

Mac Terminal (after copying ZIP into Downloads):
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_FM785_Lean50_PITCH_TEST_FIX3.zip
 python3 -m unittest discover -s tests -p 'test_beta897_lean50.py' -v
 bash ./scripts/build-beta897-lean50-macos.sh

Requires the prior pinned Beta896 SafeBridge ZIP at:
 hardware/ac791n/build/Beta896_FM785_SafeBridge_Review_Bundle.zip
This is the already-generated successful FM-1_785 SAFE BRIDGE baseline.

Expected final review bundle (only if full JieLi compile + inherited gates pass):
 hardware/ac791n/build/Beta897_FM785_Lean50_Review_Bundle.zip

FM-1_785 remains the candidate ID (NOT yet installed).
This is an offline build-only patch. No MIDI, firmware upload, or NOR flash
write/erase. Physical power-cycle persistence remains disabled.
DO NOT FLASH pending linked binary, RAM and recovery review.
