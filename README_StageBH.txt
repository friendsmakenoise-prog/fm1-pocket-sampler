STAGE BH — FM-1 ONE-COPY ABC NOR HAL + BBX2 USB SERVICE / LINK ONLY
2026-10-31

Real progress:
- New bounded AC791N NOR reader, RAM-only erase/page program primitives,
  BBX2 (0x03) USB service dispatch wired into the proposed FM-1_805 source.
- Existing FM-1_804 project SAVE/LOAD and Stage AZ receipt-only BBX1
  (0x02) code are not replaced.
- The physically destructive side is hard-locked twice:
  STAGEBH_ENABLE_PHYSICAL_WRITES must be 0 and the bf_store write_enabled
  is permanently 0. The callbacks also refuse erase/program requests.
- There is NO user-facing upload control or flashable firmware in this ZIP.

Why no installable firmware now:
  FM-1_804 audio plays from the embedded factory A/B/C arrays. The proposed
  one-copy app removes those arrays and reads user sample NOR at A0000..D8FFF.
  Before replacing FM-1_804, we must provision these slots and prove that
  the firmware-update process does not erase them. Flashing the proposed
  application before provisioning would remove sample playback.

Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBH_HAL_USB_Bridge_LINK_ONLY_SOURCE.zip
  bash scripts/run-stagebh-macos.sh
  cat hardware/ac791n/build/stagebh_bridge/StageBH_Link_Report.json

Requires Stage BE, BF and BG sources previously installed in this repository.
Mac compiler should produce StageBH_Link_Report.json; upload that report.
DO NOT FLASH. Do not rename a Stage BH ELF or APP.bin to .fwsc.

Scope:
  All original samples belong in the Companion Mac library after migration.
  The proposed runtime has no factory sample fallback and one physical sound
  per slot. The legacy 0.14.41 Companion is not changed by this package.

Next engineering checkpoint: build an explicit FM-1_805 provisioner using
FM-1_804's boot geometry and factory playback TEMPORARILY; add a unique physical
confirmation UX and readback verification, then migrate to single-copy app.
