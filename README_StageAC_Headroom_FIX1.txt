FM-1_791 STAGE AC — 16 KiB reserve / headroom FIX1

The Mac build stopped at 16,364 bytes of free app tail, 20 bytes
under the 16,384-byte protected reserve. This is NOT a compile failure.

Fix: shorten the intentionally linked receipt-only diagnostic marker
from 42 to 9 bytes (33 bytes fewer). Nothing else in the
receiver, source injection or firmware build pipeline changes.
The marker is still searched for in the linked app by the
existing Stage AC build gate. NO memory limits are relaxed.

This saves up to 33 bytes of ROM string data (alignment/linker can
change the exact net gain). The JieLi builder remains authoritative.

Mac Terminal (four lines):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAC_FM791_Headroom_FIX1.zip
bash scripts/run-stageAC-bbx1-macos.sh
bash scripts/build-beta903-fm791-macos.sh

If the linker still stops, send the exact output, rather than
reducing the 16KiB reserve. DO NOT FLASH until independent bundle audit.
