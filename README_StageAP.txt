STAGE AP — Targeted Integration Test, NOT A NEW FIRMWARE
=====================================================
Use alongside the Stage AM, Stage AO, and corrected Stage AO FIX2 files already installed.
Includes an exact SHA256-pinned corrected FM-1_794 review-only FWSC as an offline fixture.
Also accepts a matching file in Downloads or stageao_link. NEVER flash the fixture.
The current Mac repository must contain prior Stage AD, AM and AO source files.

Four Mac commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAP_BBX1_Integration_Test_SOURCE.zip
bash scripts/run-stageap-macos.sh
cat hardware/ac791n/build/stageap_host/StageAP_Integration_Report.txt

Runs existing Stage AD Companion BBX1 packet generator against actual Stage AM
C storage engine compiled to a HOST SHARED LIBRARY backed by RAM-only NOR mock.
Checks CRC, packet order, nonce, lock, authorization, power interruption,
expected 19-sector image bytes and stage AO FIX2 sample bank hashes.

Crucial: playback eligibility invalidation is a HOST SIMULATION here, not
actual production firmware. No AC791N device access or NOR writing is possible.
The bundled FWSC is not a recommendation to install it.
Do not flash FM-1_794. This test does not claim the updater/bootloader accepts
the new JLFS configuration or that the physical USB writer is connected.
