FM-1 B-BOY EDITION — BETA 6.9.8 (FM-1_993)
READ-ONLY VM PAGE SURVEY — CANDIDATE, DO NOT FLASH UNTIL AUDITED
============================================================

PURPOSE
--------
Hardware Beta697 / FM-1_992 physically returned three 32-byte all-FF
fingerprints from 0xA0000, 0xB4000, and 0xC8000. These 96 bytes cannot
establish whether the three proposed 80 KiB storage candidates are erased.

This candidate adds a separate MIDI SysEx 0x03 command to inspect every
256-byte page across precisely 0xA0000..0xDBFFF (240 KiB, 960 pages).
The region is *third-party SLOOP's proposed sample layout* and remains inside
the stock declared VM reservation. It has NOT been proven unowned, free,
writable, erasable or safe for persistent samples.

Firmware safeguards:
 * At most 256 bytes per request using inherited ota_fread + IRQ guard.
 * Requires prior boot-time JEDEC identity, no key held, sequencer stopped,
   no preview, and existing B-Boy audio-idle check.
 * Request selects one of three fixed slots and page 0..319, no raw address.
 * Response returns FF/zero counts and FNV32 only, never raw flash bytes.
 * Existing GET_CAPS, Beta697 three-site fingerprint, OTA/identity fallback,
   A/B/C samples, sound, recovery and original OTA-only flash write fence
   are preserved by the inherited builder and source validation gates.
 * No sample storage enabled; no new write/erase access.

HANDOFF: BUILD FIRST; DO NOT FLASH
----------------------------------
Run these four commands in the Mac repository:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta698_ReadOnly_Page_Scan_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta698*.py' -v
bash ./scripts/build-hardware-beta698-macos.sh

Return these 3 files from hardware/ac791n/build/ for independent audit:
  FM1_BBoy_Hardware_Beta698.fwsc
  Beta698_Build_Report.txt
  Beta698_Preflight.txt

Do not flash Beta698 without explicit independent compiled-binary clearance.
The provided host utility must NOT be used on the installed Beta697: the new
command only exists in Beta698 and is for a later controlled hardware test.

AFTER AUDIT/FLASH/REGRESSION CHECKS ONLY
----------------------------------------
For the approved FM-1_993 device, stop transport/audio, release keys and close
Companion, then run:
  bash ./scripts/run-beta698-readonly-scan-macos.sh
The tool requests an explicit YES, checks prior GET_CAPS fields and, if all
safety checks continue passing, queries at most one 256-byte flash page every
20 ms. Ctrl-C saves a partial report. It produces:
  hardware/ac791n/build/Beta698_Physical_VM_Page_Survey.txt
Return that file for analysis. No app/device sample write capability follows
from all-FF page results: ownership, update migration and erased-sector safe
reuse need separate review before any writes are authorised.

CAVEATS
-------
The present host-side C harness checks protocol and simulated flash returns.
It does NOT compile firmware for JieLi pi32v2 or verify physical audio timing.
The actual Mac target build and independent FWSC binary audit are required
before flashing. After flashing, performance + USB stability are checked first.
