B-BOY STAGE AH / FM-1_793 — REFERENCE ARGUMENT FORWARDING FIX 2
================================================================

PREVIOUS FAILURE:
The Stage AH source tests passed, then the Python firmware builder stopped:
  error: --stock, --reference998, --reference999 are required

CAUSE:
The Stage AH shell launcher invoked build_beta905_stageah.py with no flags.
These flags are consumed by the inherited Stage AF/AC/V/legacy Python chain,
even though the Stage AH wrapper does not parse them itself.

CHANGES:
- scripts/build-beta905-fm793-macos.sh: pass the EXACT same three pinned
  reference defaults and optional environment overrides as working Stage AF.
- Keep separate prerequisite checks for existing FM792 firmware and bundle.
- Fail closed before running builder when any reference is missing.
- scripts/run-stageAH-audio-router-macos.sh: also run launcher regression.
- tests/stageAH/test_launcher_reference_args.py: offline argument-forwarding,
  missing-reference, space-containing path and FM792 prerequisite tests.

NO CHANGES to generated firmware, C source, patch hooks, voice equivalence,
flash permissions, project journal, USB or audio router. No device I/O.

ON MAC:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAH_FM793_ReferenceArgs_FIX2.zip
  bash scripts/run-stageAH-audio-router-macos.sh
  bash scripts/build-beta905-fm793-macos.sh

Upload on successful JieLi link:
  hardware/ac791n/build/Beta905_FM793_Audio_Route_Review_Bundle.zip

DO NOT FLASH FM-1_793. Keep FM-1_791 as tested hardware baseline.
