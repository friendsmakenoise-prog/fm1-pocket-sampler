Stage BH Fix 1 — generated input filename mismatch

Correction only: the Stage BH source composer now writes its generated
BBX2/HAL C source to the exact basename used by the existing Stage BF
linker: hardware/ac791n/build/stagebh_bridge/FM1_805_ONECOPY_LINK_ONLY.c

The previous script generated FM1_805_BBX2_HAL_LINK_ONLY.c and then called
the older linker, which required FM1_805_ONECOPY_LINK_ONLY.c. Consequently
clang received a nonexistent source path.

Changes: scripts/stagebh_link.py ONLY. The Stage BF linker, Stage BG
protocol, Stage AZ receipt, FM-1_804 SAVE/LOAD and Companion are untouched.
No firmware, .fwsc, or hardware writes are produced by this fix.

Run on Mac after extracting over the previous Stage BH sources:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageBH_Link_Filename_FIX1.zip
bash scripts/run-stagebh-macos.sh
cat hardware/ac791n/build/stagebh_bridge/StageBH_Link_Report.json

The source composition and generated-file hash can be checked here.
The native JieLi link itself must run using your installed Mac toolchain.
Keep FM-1_804 installed; Stage BH remains LINK ONLY / DO NOT FLASH.
