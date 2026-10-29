B-BOY EDITION — STAGE AO FIX1 (2026-10-29)
========================================
ISSUE: Stage AO linker succeeds but stops at "unexpected identity count".
ROOT CAUSE: The original JieLi compiled source embeds two FM-1_994 product
captions. The Beta905 packager promotes them to FM-1_793 only AFTER linking.
Stage AO incorrectly searched for FM-1_793 in the linked binary.

FIX: Restore the original historical identity process:
  Compile two FM-1_994 captions -> package two FM-1_794 captions.
No DSP, sample data, stage AM transaction C, USB service, memory map or
physical flash access is changed by this correction.

The patch checks the SHA-256 of all three original Stage AO scripts BEFORE
writing anything. If local scripts differ, it stops instead of guessing.
It backs up the original scripts under
 hardware/ac791n/build/stageao_link/fix1_originals/
The unchanged Stage AO runner reruns JieLi linking, offline packaging and
host-only integrity/corruption controls.

FOUR MAC COMMANDS:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAO_FIX1_Identity_SOURCE.zip
python3 scripts/apply-stageao-fix1.py --repo .
bash scripts/run-stageao-macos.sh

EXPECTED: Stage AO link success, Stage AO packaged firmware REVIEW ONLY,
selftest PASS. Do not install generated FM-1_794 firmware. The linker,
flash layout, XIP playback, bootloader behavior, and write/activate path
have NOT been physically verified. Device NOR swapping remains LOCKED.

If it stops, send StageAO_Link_Report.txt, StageAO_Package_Report.json
(if present), and the Terminal error. Do not flash.
