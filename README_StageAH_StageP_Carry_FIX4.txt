STAGE AH / FM-1_793 — STAGE-P (FM786) EXACT CARRY FIX 4
===========================================================
SOURCE-ONLY. REVIEW ONLY. NO HARDWARE WRITES. DO NOT FLASH.

Observed Mac failure:
  STOP: FM786 sample relocation: sample layout outside separately reviewed bounded relocation

The earlier Stage-D +/-64KiB locator stop was fixed using an exact hash-pinned
intermediate FWSC and full sample SHA256 checks. This *different* inherited
FM-1_786 wrapper imposes +/-65536 bytes from the old FM-1_774 ROM offset
0x48887. Stage AH's audited original A offset is 0x17176 (difference 202513B).

This patch changes ONLY the Stage AH nested BUILD orchestration and adds a
scoped, fail-closed adapter to the older carry checker:
  - Runs beta898_stagep_carry.allow_verified_stagep() UNCHANGED first.
  - Handles ONLY its EXACT sample-relocation STOP. Other errors pass through.
  - Requires the original beta898 constants and historical beta871 move_bank
    source/bytecode to remain intact (original 4096-byte limit).
  - Requires the independently audited FM793 Beta699 intermediate FWSC SHA:
      305543bcb87031b246449a90bcd464653fb35fcb0ec56c02b9f1e188eafc6132
  - Requires exact FM793 generated C SHA:
      e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6
  - Requires FM775 prebank A at EXACT 0x17176 and the entire 230400-byte
    original bank SHA256 d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4.
  - Invokes the ORIGINAL historical beta871 sample carrier, changing only the
    single comparison constant 4096->202513 in one temporary function object.
    All original CRC, protected boot, vendor JLFS, fixed reference digest,
    sample output digest and postlink allowed-change mask checks still run.
  - Restores the original beta898 factory in finally even after errors.
  - Records the exact FM775 intermediate input/output SHA256 and proof
    details inside the review ZIP as StageAH_FM793_SampleCarry_Proof.json.

Important: The actual FM775 prebank candidate hash is not known before your
Mac link runs; it will be captured in that proof file. This is a constrained
source+layout+bank verification, not a prior exact-SHA pin of that candidate.
A new unexpected relocation or source/asset mismatch MUST still STOP.

Existing Stage AH source, FM-1_792 voice dedup, project journal,
read-only BBX1 receiver, ROM sample bytes, OTA protection and 16KiB app reserve
are UNCHANGED. Physical device stays on FM-1_791.

Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAH_FM793_StageP_Carry_FIX4.zip
  bash scripts/run-stageAH-audio-router-macos.sh
  bash scripts/build-beta905-fm793-macos.sh

Upload on clean success only:
  hardware/ac791n/build/Beta905_FM793_Audio_Route_Review_Bundle.zip

Mac linker is still required. This ZIP contains NO firmware and NO flash permission.
