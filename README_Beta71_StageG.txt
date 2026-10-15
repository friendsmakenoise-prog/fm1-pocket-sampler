STAGE G BUILD VALIDATOR FIX 1 (2026-10-15)
=================================================
Fixed Beta699 inherited USB-dispatch validation rejecting the extra Stage G handler.
The actual generated code and compiled app retain bb71g_gap_service() in the dispatch.
The original Beta699 legacy validator is run UNMODIFIED on a verification-only
shadow of the source, after proving that the real source SHA256 matches the
exact original Stage G patch and that the shadow is the exact audited Stage D.
Unknown source changes STOP. No new write/erase permissions.
RUN THE SAME FOUR COMMANDS as before, using the Fix1 ZIP filename.
Firmware remains REVIEW ONLY until independent audit and version compatibility.

FM-1 B-BOY BETA 7.1 — STAGE G
READ-ONLY PHYSICAL FLASH GAP BACKUP + EXPERIMENTAL THREE-DIGIT IDENTITY
======================================================================

THIS PATCH IS REVIEW-ONLY. DO NOT FLASH ANY FIRMWARE IT GENERATES.
CURRENT HARDWARE-TESTED RECOVERY FIRMWARE REMAINS FM-1_999.

Purpose
-------
- Retain the exact hardware-tested Stage D RAM save and current A/B/C samples.
- Add a new, narrow read-only SysEx request (opcode 05) to back up the actual
  physical 0x93000..0x96FFF contents (16,384 bytes, 4 erase sectors).
- Return only 32 bytes per request (in MIDI 7-bit nibble format). 512 requests
  reconstruct a complete local backup in a future controlled hardware test.
- Require playback, recording, held notes and preview to be idle before each
  physical read. All out-of-range requests are rejected without flash access.
- Preserve the original OTA-only flash-write permission gate unchanged.
- Try a provisional *syntactically valid* FM-1_750 numeric firmware identity.
  Earlier static updater evidence showed an equality guard, NOT actual safe
  install or rollback acceptance of lower version numbers. FM-1_750 is NOT
  approved for installation on this evidence alone.

Four usual Mac commands
-----------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta71_StageG_ReadOnly_Gap_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta71_stageG.py' -v
bash ./scripts/build-beta71-project-stageG-macos.sh

Expected result
---------------
hardware/ac791n/build/Beta71_StageG_Review_Bundle.zip

UPLOAD THAT SINGLE REVIEW ZIP HERE. DO NOT INSTALL GENERATED FIRMWARE.
It contains compiled intermediate, read-only candidate, both preflight/build
reports and generated source for an independent binary audit.

Safety details
--------------
- Exact input FM-1_998 and FM-1_999 FWSC checksums required (both were used
  and verified in previous Stage C/D hardware checks).
- Exact manufacturer stock firmware checksum checked by existing Beta699
  inherited JieLi build chain.
- The source diff consists only of a read-only handler, a unique USB service
  hook and a forward declaration. Existing OTAs fall through unchanged.
- Candidate target FM-1_750 is NOT evidence of upgrade success or safety.
- No data-storage authorisation. Finding FF bytes would NOT grant ownership.
- No flash write/erase in Stage G module; no journal/save writes are enabled.
- Physical backup alone cannot show whether M-UPGRADE erases that area or
  whether manufacturer data/VM updates require it. Those remain safety gates.
- No physical USB connection is required during the four-command build.

After independent binary audit AND additional installer/device-side review
-------------------------------------------------------------------------
The included beta71_stage_g_host_read.py can list USB-MIDI ports and gather
an exact local 16 KiB backup ONLY after an authorised firmware test. It does
not write/erase firmware or memory. Its CLI intentionally requires an
explicit --execute-readonly and manual installed version confirmation.
Do not run that backup against the still-installed FM-1_999: it does not
implement Stage G opcode 05. Do not rename/install a candidate to bypass
normal version validation.

No changes to Companion, user-prepared samples, firmware or the attached FM-1
are made by this source patch or its tests/build commands.
