B-BOY STAGE Y — FINAL EXPERIMENTAL PERSISTENCE READINESS
=====================================================
This package does NOT contain a new firmware. FM-1_790 already implements
flash persistence. Use the EXACT previously audited build that you compiled.
The scripts only check LOCAL files. No USB/MIDI or flash operations.

Four macOS Terminal lines:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageY_FM790_Final_Save_Trial_Readiness.zip
 python3 scripts/stageY-fm790-readiness.py --self-test
 python3 scripts/stageY-fm790-readiness.py --check

Review docs/StageY_FM790_Physical_Save_Load_Test_Plan.txt before any hardware trial.
If the readiness script reports HOLD, do not run the experiment.
The script's PASS is an artifact check, NOT proof of exclusive vendor VM ownership
nor approval for a standard consumer firmware install.

NO FLASH. NO DEVICE ACCESS. No automatic installation/recovery.
