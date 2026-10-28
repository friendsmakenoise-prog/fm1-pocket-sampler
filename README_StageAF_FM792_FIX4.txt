B-BOY STAGE AF / FM-1_792 — INHERITED CHECKER RESTORATION FIX4
=============================================================

Your previous JieLi link recovered 1,232 bytes and reached the final Stage AF
review gate. It then STOPped with 'original Beta691 validator not restored'.

Root cause:
  The validator patched by Stage AF is a specific module object reached via
  the nested builder chain. A later `from build_beta691 import check_linked`
  can resolve a different module instance; comparing those unrelated function
  objects causes a false failure even after the actual patched module was
  correctly restored in `finally`.

Change:
  Check legacy_checker.check_linked is original_voice_check, where
  legacy_checker is the original nested-chain module reference. Reuse that
  very module to retrieve the source-of-truth original voice bytes.
  Keep the restoration in finally. All original linked audio, sample, boot,
  USB, journal and 16 KiB reserve checks are retained.

Additional tests:
  Add a minimal regression that explicitly models different module objects,
  confirms the nested checker is restored, and rejects a true non-restoration.
  The usual Stage AF voice equivalence and historical-shadow tests still run.

Mac:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAF_FM792_InheritedValidator_FIX4.zip
  bash scripts/run-stageAF-voice-dedup-macos.sh
  bash scripts/build-beta904-fm792-macos.sh

Expected if link passes:
  hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip

DO NOT FLASH. This change repairs a build-time assertion only. FM-1_791 is
still the installed, hardware-verified baseline. The build on your Mac must
pass before any claim of fully successful FM-1_792 review firmware.
