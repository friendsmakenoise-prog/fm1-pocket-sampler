FM-1 B-BOY — STAGE AJ / OCT 2026
INDEPENDENT FWSC-DECODE & FLASH LAYOUT AUDIT (HOST-ONLY, READ-ONLY)

Purpose
- Authenticate the actual FM-1_793 FWSC file rather than trusting build claims.
- Independently decode UFW package + SFC-encrypted JLFS app on your Mac.
- Confirm actual A/B/C samples carried in the final firmware, including SHA-256.
- Value-check compiled vs. packaged differences outside the carried sample bank.
- Show that the embedded samples straddle 4 KiB erase-sector neighbours.
- Show manufacturer VM descriptor and reject the experimental project journal address.

Requires: Python 3 standard library; original Beta905 FM793 review ZIP in ~/Downloads.
Contains NO new firmware images and NO new device communication, erase or write tools.
Does not run supplied ZIP scripts. No raw samples or decryption keys are exported.

Four Mac Terminal commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAJ_FWSC_Independent_Decode_SOURCE.zip
python3 scripts/stageaj_fwsc_readonly_audit.py --bundle ~/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip --out hardware/ac791n/build/StageAJ_FWSC_Independent_Report.txt
cat hardware/ac791n/build/StageAJ_FWSC_Independent_Report.txt

Expected on this exact pinned ZIP:
  PASS — packaged image and original A/B/C bank authenticated
  NO FLASH APPROVAL — original journal still targets OEM VM; no owned audio partition

If you get STOP, do not flash. Share the report.

This offline analysis is an image-format audit, not physical flash-readback.
The historical embedded caption 'POLY 6 NOTES' is zeroed by the packager;
its on-device user-interface effect remains untested.
