B-BOY / FM-1 STAGE AG — SINGLE-COPY SAMPLE ARCHITECTURE + PHRASE VAULT
=====================================================================
HOST / READ ONLY. FM-1_791 remains installed; FM-1_792 is a reviewed dev baseline.

IMPORTANT: No real sound hot-swap or new audio flash permissions are enabled.
This is the safe precursor to a single-copy, replace-on-upload storage layout.

THE FAMILIAR FOUR MAC COMMANDS:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAG_PhraseVault_Layout_SOURCE.zip
bash scripts/run-stageAG-audio-vault-macos.sh
python3 scripts/stageAG-audio-vault.py audit --bundle hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip --report hardware/ac791n/build/StageAG_Audio_Layout_Report.txt

The unit is not connected or written. The report is created only if absent.
Stage AG tests require the exact Beta903 FM-1_791 Review Bundle in hardware/ac791n/build/,
which was generated in the previous Stage AC process. If absent, copy your
previously uploaded review bundle into that build folder. The FM792 bundle is
optional and is independently checked when present.

TO CREATE AN AUDIO-ONLY LOCAL BACKUP FROM THE AUDITED FM791 FWSC:
python3 scripts/stageAG-audio-vault.py backup --bundle hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip --out ~/Documents/BBOY_Original_ABC_Audio.bbcrate

TO ATTACH YOUR OWN EXISTING COMPANION PROJECT EXPORT (NOT A LIVE READBACK):
python3 scripts/stageAG-audio-vault.py backup --bundle hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip --project "/path/to/Companion/project-export" --out ~/Documents/BBOY_Audio_And_Project.bbcrate

VERIFY ARCHIVE:
python3 scripts/stageAG-audio-vault.py verify --vault ~/Documents/BBOY_Original_ABC_Audio.bbcrate

RESTORE AUDIO LOCALLY (NEVER SENDS TO FM-1):
python3 scripts/stageAG-audio-vault.py restore-local --vault ~/Documents/BBOY_Original_ABC_Audio.bbcrate --directory ~/Documents/BBOY_Restored_ABC

Supported source firmware images have exact pinned SHA256 values. No loose files,
stock firmware or different bank may be substituted. Audio is extracted from the
FINAL FWSC, not the pre-rebank ELF/BIN. The resulting archive is not yet
importable directly into the current Companion app. "Project attached" means
user-supplied external file; its correspondence to current device state is NOT
independently verified. Even a mixed audio+project vault is not labelled a
complete verified live-project backup.

The original audio cannot simply be NOR-erased in its current location: each
sample shares 4KiB sectors with adjacent audio/code, and JLFS CRCs cover the
app area. See docs/StageAG_Architecture_And_Results.md.

No firmware update in this ZIP. Do NOT use it as a reason to flash FM-1_792.
