FM-1 B-BOY — BETA 7.0.0 / READ-ONLY RETENTION & RECOVERY DESIGN GATE
====================================================================

NO firmware update required. Keep Beta 6.9.9 / FM-1_994 installed.
This archive contains Python-only OFFLINE checks, one shell launcher for
an inherited/previously hardware-tested read-only USB scanner, and tests.
It installs ZERO new firmware handlers, flash-write permissions or erase routines.

PURPOSE
=======
1) Verify pinned firmware SHA-256 hashes and that the existing 960-page
   read-only scanner source is exactly the previously tested implementation.
2) After an OPTIONAL manual full power cycle, repeat the 240 KiB/960 page
   physical read survey using existing read-only USB command 0x03.
3) Compare previous pre-upgrade (Beta698) and post-upgrade (Beta699) read-only
   surveys. Confirm whether this device still reports FF throughout the
   candidate 0xA0000..0xDC000 area after the firmware change.
4) Demonstrate in *host RAM only* how alternating metadata records, SHA-256,
   sector-aligned allocation and simulated power-loss recovery could work.

INSTALL / RUN (FOUR COMMANDS)
==============================
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta700_ReadOnly_Retention_And_Recovery.zip -d .
python3 -m unittest discover -s tests -p 'test_beta700*.py' -v
bash ./scripts/run-beta700-retention-macos.sh

BEFORE LAST COMMAND
===================
* Fully power off the FM-1, then power on; confirm it is running FM-1_994.
  This manual cold start is NOT machine-attested by the test.
* Connect reliable USB, stop transport and audio, release every key.
* Close Companion so MIDI ports are free.
* The script runs offline preflight FIRST. A mismatch stops without USB access.
* Its scan asks for explicit YES and sends up to 960 commands already used in
  the successful Beta698 read-only survey (256 flash bytes requested per command).
* Ctrl-C can stop it; no writes/erases are requested. It saves partial scan.
* The original Beta698 scanner embeds historical FM-1_993 in the scan title;
  this does NOT claim your physical firmware reverted. The Beta699 controls
  and pinned package establish the current tested firmware context.

UPLOAD THREE REPORTS (under hardware/ac791n/build)
===================================================
Beta700_After_Upgrade_960_Pages.txt
Beta700_Storage_Safety_Assessment.txt
Beta700_Preflight.txt

STATUS AND LIMITS
=================
Existing stock V15 JLFS reserves 0x97000..0xED000 for VM. Physical FF, even
across all pages and after firmware update, is NOT evidence the owner relinquished
this range. AC791N/JieLi system update and VM recovery may use it.

Simulation of two 4KiB catalog sectors is NOT a deployed firmware ABI.
4KiB erase-sector allocation is intentionally stricter than Companion v0.10's
256B page-aligned illustrative pool. Example: A=10s, B=2s, C=4s needs
36+8+15 = 59 sectors, exceeding the 58-sector payload budget by 1 sector.
The final writer could choose a more efficient layout after proving safety.

Write/erase permissions remain OTA-only 0xE0000..0xE5000 and 0 persistent
writable sample bytes are authorised. No sample upload or physical write
should be attempted using this report.

Public documentation for related JieLi hardware illustrates the VM/update risk,
but it is NOT proof of the specific original FM-1 loader's complete behaviour:
- https://doc.zh-jieli.com/SDKWiki/master/Jieli-Tech/gitee-repos-Other/4-ac791n-ota-loader/4-1-uboot-apps-framework.html
- https://doc.zh-jieli.com/SDKWiki/master/Jieli-Tech/fw-AC63_BT_SDK/7-system-runtime/7.4-storage-config.html
- https://doc.zh-jieli.com/AC63/zh-cn/release_v2.3.0/module_demo/ota/ota_introduce.html
