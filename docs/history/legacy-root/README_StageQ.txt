M-VAVE FM-1 B-BOY — STAGE Q / FM-1_786 STORAGE RESEARCH AND BACKEND
=================================================================
This package DOES NOT install or flash firmware. It contains:
  hardware/ac791n/project/bbvm_store.c/.h
       Fully implemented host-tested, fail-closed dual-copy VM-key journal.
       16 distinct logical user VM ID slots are REQUIRED but NOT assigned.
       NO syscfg callbacks, flash addresses, erase commands or real-device writes.
  tests/bbvm_store_native.c
       Crash/corruption/bank/ownership test vectors.
  scripts/run-stageQ-vm-host-macos.sh
       One-shot native compiler/tests (no device involved).
  scripts/audit-fm1-stageQ-storage.py
       Offline private scanner for the user's TWO PINNED 1MiB Stage M backups.
       Produces occupancy/signature report only; the raw bytes remain local.
  docs/FM786_PhaseQ_VM_Storage_Backend.md
       Detailed architecture, known limitations and evidence gates.

FOUR MAC COMMANDS:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageQ_VM_Storage_Work.zip
 bash ./scripts/run-stageQ-vm-host-macos.sh
 python3 ./scripts/audit-fm1-stageQ-storage.py

UPLOAD ONLY THE TEXT REPORT:
 hardware/ac791n/build/StageQ_Physical_VM_ReadOnly_Audit.txt

DO NOT UPLOAD PRIVATE FULL FLASH BACKUP FILES. DO NOT FLASH THIS PACKAGE.
Physical flash ownership, logical key allocation, VM capacity, GC and firmware
update retention remain UNPROVEN. Existing FM-1_785 continues unchanged.
