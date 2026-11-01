B-BOY EDITION — STAGE AQ / FM-1_795
BBX1 receiver connected to the Stage AM audio storage adapter (REVIEW ONLY)
29 October 2026

Purpose
- Use the existing Stage AD/AC BBX1 transfer and ACK layout.
- Replace Stage AN's no-op probe with a real Stage AM receiver call in the
  firmware USB service, retaining the Stage AO boot-time Sample A CRC gate.
- Add strict-address 0x80000..0x92FFF NOR sector and page routines and the
  32-byte AC791N SFC encryption transform needed for physical programming.
- Preserve the Stage AN disabled manufacturer-VM journal.
- Rebuild the real AC791N app and repackage as FM-1_795 with the original
  validated A/B/C sounds and protected JLFS/UFW files.

IMPORTANT — NOT YET A LIVE SWAP
- This firmware's NOR write authorisation is permanently FALSE.
- The protocol receiver therefore rejects BEGIN and sends a LOCKED status;
  it cannot erase or program flash.
- Sample A boot XIP readback, physical updater preservation and compiled
  RAM-text flash routines need independent hardware/SDK validation.
- Device cannot yet prove that Companion has backed up the original audio or
  that the current project is blank, so that policy is also FALSE.
- A firmware image being successfully linked/packaged does not approve it for
  installation. DO NOT FLASH any generated FM-1_795 image.
- This design sacrifices the old VM journal write path: standalone device
  project persistence remains disabled until separately resolved.

FOUR MAC COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAQ_BBX1_FirmwareBridge_SOURCE.zip
bash scripts/run-stageaq-macos.sh
cat hardware/ac791n/build/stageaq_link/StageAQ_Link_Report.json hardware/ac791n/build/stageaq_link/StageAQ_Package_Report.json

Prerequisites (already from Stage AM/AO/AP):
- Stage AO FIX1 is applied, and Stage AO LINK SUCCESS exists.
- Stage AM source in hardware/ac791n/project.
- JieLi compiler and local stock/reference firmware from earlier development.
- Beta905_FM793_Audio_Route_Review_Bundle.zip in Downloads.

Expected output:
  hardware/ac791n/build/stageaq_link/FM1_BBoy_StageAQ_FM-1_795_REVIEW_ONLY.fwsc
  StageAQ_Link_Report.json
  StageAQ_Package_Report.json

Next functional gate: replace the false blank/backup permissions with explicit
on-device project state + Companion backup acknowledgment; independently verify
sample-slot boot/readback and updater preservation. Only after a separate
hardware safety approval should an authorised write-capable firmware be built.
