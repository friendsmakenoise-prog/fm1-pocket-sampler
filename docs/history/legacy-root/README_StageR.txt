FM-1 B-Boy Stage R — Compact BBP2 project saving
================================================
Working lossless C codec, firmware-friendly direct-from-section encode path,
backwards-compatible BBP1 decode, synthetic/native stress tests and local
.bboyproj project size measurement tool. NO device or NOR writes.

FOUR TERMINAL LINES:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageR_BBP2_Compact_Saving_SOURCE.zip
bash ./scripts/run-stageR-bbp2-macos.sh
python3 ./scripts/report-stageR-bbp2.py

For an actual project, rerun the last command as:
python3 ./scripts/report-stageR-bbp2.py --project '/path/to/mybeat.bboyproj'

Host C codec is NOT linked to FM-1_785 / FM-1_786; no firmware to install.
No storage ownership or syscfg ID established by the submitted Stage Q report.
The report tool reads only song.bbp1; never writes back or extracts audio.
