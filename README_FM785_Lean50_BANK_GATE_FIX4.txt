FM-1 B-BOY FM-1_785 — LEAN50 PINNED-BANK VALIDATION FIX4
=======================================================
Cause of current STOP:
- Original 128 factory voices now deliberately compile as 50 original rows.
- The inherited Beta691 check rejects the new image because it expects the
  original contiguous 16,384-byte bank. This is a validation-contract mismatch,
  NOT evidence that the selected voices have changed.
- Previous tests depended on Beta896_FM785_SafeBridge_Review_Bundle.zip; the
  inherited builder deletes/replaces that intermediate bundle. That dependency
  caused four unrelated test FAIL messages on the user's Mac.

FIX4 behavior:
- Keep the 50 selected original numeric IDs and all changes of FIX3.
- After native JieLi link, authenticate the complete original 128-row factory
  bank against the exact pinned SHA256, derive the 50x128B subset, verify the
  subset SHA256, then require exactly one identical 6,400-byte bank in the
  linked app and NO full 16,384-byte bank. Failure stops the build.
- Temporarily assign only the verified compact bank to the historical Beta691
  exact-byte link check. Restore both that value and the original app builder
  in finally, even if the build fails.
- No modification to protected bootloader, OTA gates, NOR erase/program,
  audio buffers, BBP1 file format, save/recall protocol, sample-bank inputs or
  static app/RAM guard thresholds.
- Ship two zlib-compressed SHA-pinned Beta896 source fixtures for all tests;
  no intermediate build ZIP is required. Tests never connect to hardware.
- FM-1_785 remains a REVIEW ONLY identifier. DO NOT FLASH from this patch.

Four Mac Terminal commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_FM785_Lean50_BankGate_FIX4.zip
python3 -m unittest discover -s tests -p 'test_beta897_lean50.py' -v
bash ./scripts/build-beta897-lean50-macos.sh

Expected: 9 offline tests, no skips; then the complete Mac JieLi build.
If successful, upload ONLY:
hardware/ac791n/build/Beta897_FM785_Lean50_Review_Bundle.zip
If it stops, paste the exact STOP line and resource measurements.
