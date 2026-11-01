B-BOY STAGE AH — FM-1_793 NESTED SOURCE HOOK FIX 1
===================================================
The Stage AH tests passed, but the Mac build failed while Stage AF
self-validated FM-1_792: reverse_792() had been monkeypatched to require a
Stage AH router before the Stage AH patch had yet been applied.

FIX
- Stage AF patch_791() runs its original exact reverse_792() gate first.
- The derived Stage AH router is added ONLY after that gate completes.
- Complete FM793 reverse: AH -> unchanged AF -> unchanged FM791 gate.
- Original linked-voice safety check runs on the independently reversed
  and pinned FM792 source, with the compiled app left unchanged.
- All hook/validator objects restored in a finally block.
- Adds an offline nested-hook regression test using exact FM791/FM792
  review bundle source and compiled FM792 app, without any hardware I/O.

CHANGED FILES ONLY
  hardware/ac791n/tools/build_beta905_stageah.py
  hardware/ac791n/tools/beta905_stageah_controls.py
  scripts/run-stageAH-audio-router-macos.sh
  tests/stageAH/test_nested_build_hooks.py

NO CHANGES to audio arrays, bytes, FM presets, USB, persistent project code,
flash permissions, OEM VM geometry or protected 16 KiB reserve.

MAC COMMANDS
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAH_FM793_NestedBuild_FIX1.zip
  bash scripts/run-stageAH-audio-router-macos.sh
  bash scripts/build-beta905-fm793-macos.sh

Output when linked:
  hardware/ac791n/build/Beta905_FM793_Audio_Route_Review_Bundle.zip

DO NOT FLASH FM-1_793. Continue using hardware-confirmed FM-1_791.
