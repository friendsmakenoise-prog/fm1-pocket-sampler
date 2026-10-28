STAGE AH / FM-1_793 — PINNED ROM RELOCATION + CORRECTED ELF AUDIT (FIX 3)
==============================================================================
SOURCE-ONLY REVIEW AMENDMENT. NO FIRMWARE INCLUDED. DO NOT FLASH.

Diagnosis from physical user's failed Mac build diagnostic bundle, 28 October 2026:
  Compiled intermediate FM1_BBoy_Hardware_Beta699.fwsc SHA256:
    305543bcb87031b246449a90bcd464653fb35fcb0ec56c02b9f1e188eafc6132
  Decrypted compiled app SHA256:
    b3846ee8657ef41f3b2be0566cbc76b91a7a4b769a9f8011ae500d42876fd582
  Sample A app offset 0x17176, B 0x29D76, C 0x3C976.
  Delta from historical offsets: -188049 bytes for all three.
  All three original 76800-byte source assets uniquely fingerprinted and
  validated using FULL SHA256, contiguous combined bank SHA256:
    56f27a50497163f78d599dc46afe6688e5664bc9fb89db2aa6e697ab8e1cb99f

The old Stage D locate_legacy_bank() uses a +/-64 KiB restriction on top of
full audio authentication. This FIX does not remove or globally increase it.
It first executes the ORIGINAL locator and catches only its exact historical
relocation STOP. It grants one single exception if:
  - Compiled intermediate FWSC SHA is an EXACT match to the audited image;
  - Compiled application SHA is an EXACT match;
  - Protected firmware parser validates app CRC, JLFS and geometry;
  - all three full asset digests, unique signatures, sizes, offsets, shared
    -188049-byte delta and joined bank hash match;
  - Stage D packager is the exact same module instance being wrapped.
Any other error remains a STOP; all original functions are restored even
if the full nested firmware build fails.

Previous diagnostic reported an ELF-vs-FWSC audio mismatch. This was not
staleness: the pre-repackage ELF has original BB420_SOURCE samples, while the
inherited Beta693 packaging step has already replaced these bytes in its FWSC.
The corrected read-only diagnostic authenticates raw ELF source hashes,
checks VMA-to-app offsets, and expects the post-link sample difference.

No USB, device, flash erase/program, sample activation, or ownership change.
FM-1_791 physical installation remains the hardware baseline.
FM-1_793 remains REVIEW-ONLY after successful link until independent audit.

4 Mac Terminal commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAH_ROM_ExactOffset_FIX3.zip
  bash scripts/run-stageAH-audio-router-macos.sh
  bash scripts/build-beta905-fm793-macos.sh

Expected on success:
 hardware/ac791n/build/Beta905_FM793_Audio_Route_Review_Bundle.zip
Upload for independent linked firmware + DSP + ROM + boot audit.
