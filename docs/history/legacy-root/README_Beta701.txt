B-BOY BETA 7.0.1 — OFFLINE STOCK VM OWNERSHIP & RESTORE GATE
===========================================================

This is a MAC/PC FORENSIC PACKAGE only. IT IS NOT FIRMWARE, and it cannot
write, erase or access any memory on the plugged-in FM-1. No MIDI or USB
library is imported. No flash permissions are changed. Leave your tested
FM-1 Beta 6.9.9 / FM-1_994 installed and Companion v0.11 unchanged.

WHY THIS CHECKPOINT EXISTS
--------------------------
The candidate 0xA0000..0xDC000 is 240 KiB which the device read as all 0xFF,
with two known-programmed positive-control reads matching expected bytes.
The identical all-FF scan BEFORE AND AFTER an upgrade DOES NOT prove the
updater preserved data: it could have erased the same region and left it 0xFF.
Moreover, the stock image reserves the region as VM. The current firmware
installer is not a complete backup of dynamic flash memory.

WHAT THE TOOL VERIFIES
----------------------
* SHA-256 pins of original stock V15 and audited B-Boy Beta698/Beta699.
* FWSC payload boundaries, header/table/member CRCs, seven protected outer
  members and unchanged boot/config and VM/BTIF/USR directory metadata.
* The firmware package flash.bin ends 0x93000, before the candidate region.
* Two page-by-page 960/960 reports and two known-programmed read controls.
* Explicit separate PASS/NO-GO statuses for read validity, physical bytes,
  manufacturer VM ownership, update preservation and stock restoration.
* A deterministic preserve-versus-erase scenario showing all-FF ambiguity.

PACKAGE CONTENTS
----------------
hardware/ac791n/tools/beta701_ownership_gate.py
scripts/run-beta701-ownership-gate-macos.sh
tests/test_beta701_ownership_gate.py
README_Beta701.txt

MAC TERMINAL — FOUR COMMANDS
----------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta701_Offline_Stock_VM_Ownership_Gate.zip -d .
python3 -m unittest discover -s tests -p 'test_beta701*.py' -v
bash ./scripts/run-beta701-ownership-gate-macos.sh

Required existing files (from earlier phases):
hardware/ac791n/reference/FM-1.fwsc (PINNED ORIGINAL V15)
hardware/ac791n/build/FM1_BBoy_Hardware_Beta698.fwsc
hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc
hardware/ac791n/build/Beta698_Full_960_Pages.txt
hardware/ac791n/build/Beta700_After_Upgrade_960_Pages.txt
hardware/ac791n/build/Beta699_Physical_Read_Control.txt

If the stock image lives elsewhere, set FM1_STOCK_V15 to its FULL path while
running the last command. The tool REJECTS any stock image with a different
SHA-256, even if the filename matches. If a required file is missing it stops.

OUTPUT FILES IN hardware/ac791n/build/ — PLEASE RETURN ALL THREE:
Beta701_Ownership_Gate.txt
Beta701_Stock_Restore_Contract.txt
Beta701_Preflight.txt

IMPORTANT DISTINCTIONS
----------------------
The expected good result is PASS for OFFLINE FORENSICS and BLOCKED for
PERSISTENT STORAGE OWNERSHIP. A successful forensic verification is NOT a
hardware write clearance. NEVER interpret 240 KiB of readable 0xFF as free
writable capacity. Official stock VM reservation has not been relinquished.

A verified stock restore package alone cannot recover any future samples,
settings, projects or live VM without separately acquired verified backups.

The next viable work after this gate is either (a) actual authoritative VM
ownership evidence and a fully isolated write protocol with recovery, or
(b) a safer custom-sample firmware-ROM build workflow using the existing
16-second total compiled sample payload — without programming VM.
