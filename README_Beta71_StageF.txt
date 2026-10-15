B-BOY BETA 7.1 — STAGE F: OFFLINE STORAGE + VERSION EVIDENCE
================================================================

No firmware builds, no USB communication, no device flash read/write/erase.
Stage E proved the journal recovery design only in a simulator. Four 4-KiB
sectors at physical 0x93000..0x97000 are outside the archived flash.bin
and ahead of manufacturer VM. Their CONTENTS and OWNERSHIP are unknown.

This source-only patch verifies the exact FM-1_999 Stage D candidate and source,
re-parses the known firmware JLFS map, and checks whether the optional original
stock V15 copy matches the pinned manufacturer image. It generates a deliberately
blocked decision report. It also lists a few flash-operation SOURCE line numbers,
which cannot establish whether a physical sector is safe to erase/program.

The user MAY set FM1_UPDATER_PATH to a readable updater binary before running,
if one is conveniently available, to report only filename/size/SHA256; it is
NOT NECESSARY for this step. No M-UPGRADE binary or proprietary data is copied.
Whether M-UPGRADE ACCEPTS any post-999 firmware identifier remains UNPROVEN.

FOUR MAC COMMANDS (ZIP downloaded to Downloads):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta71_StageF_Ownership_Version_Evidence_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta71_stageF.py' -v
bash ./scripts/run-beta71-project-stageF-macos.sh

UPLOAD ONLY:
hardware/ac791n/build/Beta71_StageF_Ownership_And_Version_Evidence.txt

WHAT THIS WILL NOT PROVE:
- Ownership or erase/program safety of 0x93000..0x97000 (not read here).
- Update retention of actual programmed data.
- Permission to use vendor VM allocation.
- Post-999 installer acceptance, even if a local updater binary is hashed.
- That a Stage D 8192-byte RAM snapshot fits the Stage E 7936-byte record.

Additional evidence will be required before any controlled physical write.
Do not flash or erase. Keep hardware-tested FM-1_999 firmware available.

Source patch only: safe to commit. Generated reports/firmware/samples do not
belong in the repository.
