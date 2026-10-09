FM-1 B-Boy Edition — Hardware Beta 4.9 — Source Patch FIX3
=========================================================

This ZIP overlays the existing Mac repo (which must include Beta 4.8 FIX5).
It corrects the post-link identity-count guard. No chord/ARP/synth source changes.

SAME FOUR TERMINAL COMMANDS:

cd ~/Documents/GitHub/fm1-pocket-sampler

unzip -o ~/Downloads/FM1_BBoy_Beta49_Source_Patch_FIX3.zip -d .

python3 -m unittest discover -s tests -p 'test_beta49_*.py' -v

bash ./scripts/build-hardware-beta49-macos.sh

AFTER BUILD, UPLOAD ALL THREE FILES FOR INDEPENDENT REVIEW:

hardware/ac791n/build/FM1_BBoy_Hardware_Beta49.fwsc
hardware/ac791n/build/Beta49_Build_Report.txt
hardware/ac791n/build/Beta49_Preflight.txt

Uploader package identity: FM-1_950 (exactly 8 chars).
Distinct linked-app version text sites include the same 950 identity twice;
this was true of FM-1_949 in hardware-proven Beta 4.8.

Do not flash until binary, build report and stock preflight are verified.
Keep hardware-proven Beta 4.8 as rollback.
