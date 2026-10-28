STAGE AN / FM-1_794 -- ACTUAL JIELI LINK EXPERIMENT (REVIEW ONLY)

This source package links a NEW JieLi application, not a simulated NOR test.
It uses pinned Beta905/FM-1_793 source, removes embedded Sample A, replaces
its router pointer with the proposed 0x80400 XIP address, compiles Stage AM's
host-tested transaction core but keeps it write-locked, and disables the
inherited experimental project journal writing into OEM VM.

DO NOT FLASH THIS OR ANY OUTPUT FROM THE STAGE AN LINK TEST.
This is a linker experiment, NOT a completed sample-swap firmware.

The old firmware layout's sample A is NOT yet present in a rebuilt FWSC.
A correct boot validation, SFC-encrypted sample storage, JLFS relocation,
USB-to-NOR data path and Companion upload still need to be linked and audited.
A successful ELF link is not hardware or upload verification.

Steps on Mac, after ZIP in Downloads and using the previously downloaded
Beta905 review bundle plus installed Stage AM source:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageAN_JieLi_Link_SOURCE.zip
 bash scripts/run-stagean-macos.sh
 cat hardware/ac791n/build/stagean_link/StageAN_Link_Report.txt

The linker may STOP on a resource/legacy source dependency. That is actionable
compiler information, not a request to repeat prior flash ownership tests.
On STOP upload StageAN_Compiler_Log.txt; on success upload StageAN_Link_Report.txt.
