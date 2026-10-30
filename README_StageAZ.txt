STAGE AZ / FM-1_803 — BOOT-COMPATIBLE GEOMETRY HARDWARE CANDIDATE
====================================================================

TARGET: FIRST CONTROLLED, REAL, PLAYABLE FM-1 HARDWARE UPDATE SINCE FM-1_793.
This is no longer the intentionally silent FM-1_802 boot-isolation image.

Specific hardware-visible functionality:
  * Keep the original FM-1_793 startup, recovery, UI, synth, drums,
    sequencer, FX and A/B/C phrase playback.
  * Expand established real USB-MIDI BBX1 receipt/CRC rehearsal from
    Sample A only to all three slots (A=0, B=1, C=2).
  * Refuse mid-session slot changes; reject bad CRC/invalid MIDI packets.
  * ACTIVATE always reports LOCKED; NO persistent new audio yet.
  * Compile-disable the old B-Boy project NOR write path at 0xA0000,
    manufacturer VM-owned flash. The existing manufacturer's OTA/M-UPGRADE
    remains intact. Existing on-device SAVE to that region now FAILS;
    back up projects in Companion.
  * Do NOT use the experimental B/C/A repartition or shortened JLFS!

CRITICAL AUDIO CARRY: FM-1_793's actual played A/B/C streams are
post-link replacements, NOT the generated C literal arrays. The packager
restores these exact 3 x 76,800-byte bank bytes and verifies their pinned
SHA-256 before it can write the new FWSC. A simple relink would change sounds.

SELF-CONTAINED REFERENCE MATERIALS:
  hardware/ac791n/reference/FM793_verified_image.fwsc
  hardware/ac791n/reference/FM793_verified_source.c
  hardware/ac791n/reference/FM793_original_linked_app.bin
All three have pinned checksums in test/build source.

MAC REQUIREMENTS: Existing FM-1 repository with the real JieLi toolchain,
Sloop deps and generated hardware/ac791n/build/beta43_src/bboy_msfa_core.c.

FOUR TERMINAL COMMANDS (paste commands only, NOT Terminal output):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAZ_FM803_SafeGeometry_USBABC_SOURCE.zip
bash scripts/run-stageaz-macos.sh
cat hardware/ac791n/build/stageaz_link/StageAZ_Link_Report.json hardware/ac791n/build/stageaz_link/StageAZ_Package_Report.json hardware/ac791n/build/stageaz_link/StageAZ_Hardware_Preflight.json

Expected candidate file:
  hardware/ac791n/build/stageaz_link/FM1_BBoy_StageAZ_FM-1_803_HARDWARE_CANDIDATE_AUDIT_FIRST.fwsc

UPLOAD THIS CANDIDATE + THREE JSON REPORTS FOR INDEPENDENT PRE-FLASH AUDIT.
DO NOT FLASH THIS FILE UNLESS VERIFIED. The scripts do not interact with
hardware and a link PASS is not by itself proof of boot safety.

The *only* historical baseline the candidate repacks is working FM-1_793:
  SHA256 df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380
It retains app_area_head length 582235, app file length 581564, cfg at
0x920DC, and manufacturer VM descriptor 0x93000 + 0x56000.

NO ONE-COPY PHYSICAL HOT-SWAP IN THIS CANDIDATE. The three original
onboard phrases remain linked in application memory. The one-copy audio
pool from stages 798-802 was deliberately not reused for this safe-geometry
hardware trial because that layout had failed to boot before.
