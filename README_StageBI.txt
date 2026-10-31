STAGE BI — FM-1_805 TEMPORARY SAMPLE PROVISIONER — AUDIT FIRST
=============================================================
Why: Stage BH linked but did not ship firmware. We need one physical test of
BBX2/NOR before switching factory audio to one-copy XIP playback.

What this DOES:
* Cross links ORIGINAL known-booting FM793 source with exact FM804 SAVE journal.
* Preserves original embedded and playable A/B/C samples only in the TEMPORARY
  provisioning firmware. This is NOT the final storage design.
* Adds BBX2 0x03 upload/readback to virgin 19-sector A/B/C NOR slots.
* Limits write/erase to 0xA0000..0xD8FFF. Project SAVE lives separately
  at 0x97000..0x9AFFF and is untouched. Old BBX1 0x02 stays receipt-only.
* Requires physical HOME + SELECT held during BEGIN on HOME, all transport
  stopped, and an EXACT on-device empty NOR slot. No overwrite of existing
  samples and no recovery erase of interrupted provisioned slots yet.
* Commits metadata after flash CRC and exposes readback. Factory playback
  remains unchanged after provisioning; this stage does not audition new sound.

No flash writes occur during Mac build, Companion install or --dry-run.
Build is a review-only image and MUST be independently audited before flashing.

Build on the user's Mac in repo after unzipping this ZIP:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBI_FM805_Provisioner_SOURCE.zip
  bash scripts/run-stagebi-macos.sh
  cat hardware/ac791n/build/stagebi_provisioner/StageBI_Link_Report.json

UPLOAD FOR INDEPENDENT BINARY AUDIT, before flashing:
  hardware/ac791n/build/stagebi_provisioner/StageBI_Link_Report.json
  hardware/ac791n/build/stagebi_provisioner/StageBI_Package_Report.json
  hardware/ac791n/build/stagebi_provisioner/FM1_BBoy_StageBI_FM-1_805_PROVISION_REVIEW_ONLY.fwsc

Audited device trial: keep FM804 recovery, use established M-UPGRADE process.
First confirm 805 boots, plays A/B/C factory sounds and onboard SAVE/LOAD.
If any check fails, restore known-good FM804 before testing uploads.

Install separate Companion 0.14.42 AFTER 805 is approved:
  python3 scripts/install-companion-fm805-v1442.py --check
  python3 scripts/install-companion-fm805-v1442.py --install
Do not use old receipt-only button as a NOR writer. Stage BI CLI only.

First NOR test: use generated factory library A.ulaw (or 76,800-byte 14.4kHz
mu-law sample prepared on Mac). Do an offline dry-run without MIDI first:
  python3 scripts/stagebi_provision_test.py --slot A \
    --audio "$HOME/Documents/FM1 B-Boy/Sound Library/Factory ABC StageBF/A.ulaw" --dry-run
After firmware audit, boot and compatibility verification, real test:
  python3 scripts/stagebi_provision_test.py --slot A \
    --audio "$HOME/Documents/FM1 B-Boy/Sound Library/Factory ABC StageBF/A.ulaw" \
    --midi-in 'Felucca' --midi-out 'Felucca' --confirm 'PROVISION A' \
    --readback-file "$HOME/Documents/FM1 B-Boy/Backups/StageBI_A_Readback.ulaw"
Your exact MIDI IN/OUT names may differ from Felucca; use those shown in
Companion Projects / Sync. The CLI prompts for HOME + SELECT on BEGIN.
Do not retry after partial upload. Post-upload readback compares all bytes.
No audible switching in this temporary firmware. Stage BJ will prove sample
retention over firmware replacement and then switch playback to NOR XIP.

CONTRACT: We do NOT retain original duplicates in the final one-copy firmware.
Existing musical code is preserved during the temporary provisioning trial.
M-UPGRADE retention of user sample sectors is unproven; do not interpret
successful readback on 805 as proof that the audio survives a later flash.
