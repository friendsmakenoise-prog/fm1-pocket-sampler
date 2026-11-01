B-BOY STAGE AB — SAMPLE A SHADOW JOURNAL / COMPANION TRANSFER LAB
=================================================================
Crate Companion v0.14.36, FM-1_790 remains the INSTALLED hardware baseline.

WHAT THIS AMENDMENT ACTUALLY ADDS
- A real two-copy, 76,800-byte per-copy NOR SAMPLE A shadow-journal algorithm
  in portable C; activation header is programmed LAST, after CRC32 readback.
- Host test of 66 interrupted writes, corruption, out-of-order chunks,
  bounds and preserving the current valid sample.
- A versioned 2,400-packet BBX1 Sample A transfer rehearsal using the current
  exact G.711 u-law format; proves packet decode + complete reconstruction.
- New Crate panel: "HOT-SWAP LAB / SAMPLE A" with REHEARSE A (NO USB SEND).
- Read-only pinned-backup sector audit for the candidate shadow region.
- Separate Companion app installation; original apps and firmware untouched.
- Corrected low-contrast labels on SAMPLE A/B/C navigation controls.

THE IMPORTANT LIMITS
- NO new on-device firmware, USB asset receiver or flash sampler pointer yet.
- NO audio can yet be sent to FM-1_790; live samples stay ROM-based.
- No new physical flash writes are permitted: the source explicitly fails to
  compile outside a defined offline HOST TEST build.
- Proposed 0xA4000..0xC9FFF candidate flash is inside OEM VM; even a blank
  historical backup does not prove ownership/update retention.
- The verified 16KiB protected application reserve leaves only ~1.1KiB
  surplus in FM-1_790. A real firmware-side upload/playback system needs a
  resource re-budget and a properly reviewed flash allocation.
- The A-only double-buffer layout is a prototype; the final 3-sample shared
  pool cannot simply duplicate 6 full-size slots inside 352KiB VM.

FOUR MAC COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAB_SampleA_Shadow_CrateLab_v01436.zip
bash scripts/run-stageAB-sampleA-tests-macos.sh
python3 scripts/install-companion-crate-lab-v1436.py --install

The test command expects the same 2 pinned Stage M backup copies previously
verified by Stage Y in ~/Documents/FM1 B-Boy/Full Flash Backup/.
It writes a safe TEXT-ONLY report to:
hardware/ac791n/build/StageAB_SampleA_Proposed_Window_ReadOnly_Audit.txt
If backups have moved, invoke audit-stageAB-sampleA-window.py with --read1,
--read2 separately; DO NOT bypass pinned backups or ownership checks.

THE APP
~/Applications/B-Boy Companion Crate Lab FM790.app
Open Projects/Sync to select the physical FM-1 USB ports; read-only Device
Link stays as it was. In Sample A editor, choose/prepare your audio and use
THE CRATE > HOT-SWAP LAB > REHEARSE SAMPLE A. The app validates the prepared
A.ulaw + A.json files and simulates all 2,400 packets off-device.
A display of OFFLINE PASS is NOT "transferred": it means the staging path and
future BBX1 wire bytes have passed a local receiver rehearsal.

NEXT PHYSICAL MILESTONE
Budget space, get an evidence-backed, owned sample-storage allocation,
implement the BBX1 device receiver and flash-backed sample playback with ROM
fallback, then independently audit a WRITE-CAPABLE experimental firmware.
One sample A flash/verify/power-cycle trial comes only after those checks.

No firmware install, no USB asset packets, no raw NOR writes in Stage AB.
