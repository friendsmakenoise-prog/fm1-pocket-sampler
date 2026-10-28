B-BOY FM-1 — STAGE W / FM-1_790 FLASH LOAD CORRECTION
=======================================================
Unzip this ZIP at the root of your existing fm1-pocket-sampler repository
AFTER the successful Stage V / FM-1_789 source has been installed and built.
No scripts communicate with the FM-1 or flash hardware.

Fixes:
 - HOME hold SAVE always recalls from persistent journal, even when RAM
   already holds a Companion upload or another snapshot.
 - No fallback to RAM if flash is missing, corrupt or unrecognised; the UI
   shows LOAD FAILED. The live playing music is not changed on failed recall.
 - A failed explicit flash recall may invalidate the temporary RAM snapshot;
   save a Companion backup before experimental hardware trials.
 - Preserve HOME tap SAVE, two-copy compact journal, FM bank, A/B/C samples,
   original OTA-only gate and strict stage V safety checks.
 - New build packs the actual JieLi linked ELF and BIN, plus the RAM symbol
   table, for an independent audit of XIP-off NOR routines.
 - Source-verified Companion v0.14.33 installer creates a SEPARATE application
   at ~/Applications/B-Boy Companion FM790.app; it does not touch v0.14.32.

Four Mac commands:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageW_FM790_FlashLoad_Amend_SOURCE.zip
 bash ./scripts/run-stageW-fm790-macos.sh
 bash ./scripts/build-beta902-fm790-macos.sh

Build upload:
 hardware/ac791n/build/Beta902_FM790_Flash_Load_Review_Bundle.zip

Optional Companion install (only if needed and only after source check):
 python3 scripts/install-companion-fm790.py --check
 python3 scripts/install-companion-fm790.py --install

SAFETY: FM-1_790 IS AN EXPERIMENTAL WRITE-CAPABLE REVIEW BUILD. DO NOT FLASH.
The project sectors 0xA0000..0xA3FFF remain vendor-managed VM space;
blank-bytes and host tests are NOT proof of exclusive ownership or
firmware-update preservation. The final ELF and memory budget must be audited.
