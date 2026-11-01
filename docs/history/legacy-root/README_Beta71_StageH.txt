FM-1 B-BOY BETA 7.1 STAGE H — OFFLINE STORAGE / UPDATE SAFETY AUDIT
====================================================================

WHAT IT DOES
- Verifies exact FM-1_750 Stage G FWSC and generated source SHA-256 hashes.
- Verifies the exact 16,384-byte readback and its JSON manifest in:
  ~/Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin[.json]
- Verifies FWSC header/table CRCs and the official OTA payload SHA-256.
- If the pinned original stock V15 FWSC exists at
  hardware/ac791n/reference/FM-1.fwsc, compares the OTA payload byte-for-byte.
- Confirms the OTA-only write gate in the source has NOT changed.
- Runs an offline 4 KiB sector / 256 B page / NOR 1->0-only / commit-last
  two-slot journal simulation, including power failures at operation boundaries.
- Reports why real writes are still blocked and what concrete evidence is missing.

WHAT IT DOES NOT DO
- Does not build, modify, sign, or flash firmware.
- Does not connect to USB or MIDI, or access the FM-1.
- Does not erase/program any physical flash (or any existing file).
- Does not prove updater retention of programmed save data.
- Does not grant ownership over 0x93000–0x97000 or any stock VM area.

FOUR COMMANDS
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta71_StageH_Storage_Ownership_Update_Audit.zip
  python3 -m unittest discover -s tests -p 'test_beta71_stageH.py' -v
  bash ./scripts/run-beta71-stageH-macos.sh

OUTPUT
  hardware/ac791n/build/Beta71_StageH_Storage_Ownership_Update_Audit.txt
Please upload this text report here; feel free to commit scripts/tests to GitHub.
Do not commit the raw physical backup or personal sample banks.

FURTHER TECHNICAL FINDINGS
- Physical 0x93000–0x97000 was read as 0xFF on the installed FM-1_750.
- Official supplied OTA payload remains byte-for-byte identical to the
  pinned V15 loader, but its proprietary erase/defrag behaviour is not proven.
- The SLOOP/Felucca third-party loader inspects 4 KiB sector-end -256 pages
  in this range when searching for update records; this is third-party code,
  NOT evidence of stock updater behaviour:
  https://github.com/isod89/sloop-fm1/blob/main/firmware/loader/ldr_core.c
- Proposed Stage E journal metadata lies at 0x94F00 and 0x96F00, which match
  two of those third-party scan pages. Thus the placement needs more scrutiny.
- Stage D RAM record permits 8192 bytes; Stage E per-slot payload 7936 bytes.
  Host simulation of NOR operations cannot close this size mismatch.
- Genuine power-cycle saving needs verified storage ownership and recovery,
  driver execution analysis, and exact bounded record-size integration.
