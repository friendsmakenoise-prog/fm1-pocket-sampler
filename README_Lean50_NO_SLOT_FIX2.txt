FM-1_785 / Beta897 LEAN50 — MISSING BB54_NO_SLOT FIX2

Cause: the selector calls BB54_NO_SLOT earlier in the C file, but the value
was originally defined only beside the later compact bank table.

Change: declare BB54_NO_SLOT (255u) beside the existing early forward
prototype. Remove its later duplicate definition. Everything else is untouched,
including the 50 selected original IDs, sample bank, RAM project protocol,
flash/write protection and unique version FM-1_785.

After unzipping into the existing repository, rerun the SAME build launcher.
If another STOP occurs, paste the exact output. Do NOT flash this candidate.

Four Mac Terminal commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_FM785_Lean50_NO_SLOT_FIX2.zip
bash ./scripts/build-beta897-lean50-macos.sh
ls -lh hardware/ac791n/build/Beta897_FM785_Lean50_Review_Bundle.zip
