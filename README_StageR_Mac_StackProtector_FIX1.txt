FM-1 B-Boy Stage R — Mac freestanding compile FIX1
===================================================
Issue: on macOS, Apple Clang may insert implicit stack-canary references
(___stack_chk_guard, ___stack_chk_fail) even with -ffreestanding/-fno-builtin.
The original symbol gate correctly STOPped; the following report then STOPped
because the native filetool had not been built.

Fix: apply -fno-stack-protector to the standalone freestanding object test.
The undefined-symbol check remains strict. Missing/failing `nm` now also STOPs.
The codec, project format, test data, firmware, flash and device are unchanged.

Validated with Linux native clang, ASan/UBSan regression tests, and cross-
compilation to arm64-apple-macos11 and x86_64-apple-macos10.13 Mach-O objects:
zero undefined symbols on each targeted build.

Four Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageR_BBP2_Mac_StackProtector_FIX1.zip
  bash scripts/run-stageR-bbp2-macos.sh
  python3 scripts/report-stageR-bbp2.py

Run report with --project /path/to/beat.bboyproj for a real project measurement.
No firmware flash/update. Preserve your installed FM-1_785.
