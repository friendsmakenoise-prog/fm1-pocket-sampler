# B-BOY Stage AR — FM-1_796 read-only status & guarded playback transitions

This is a **real AC791N JieLi firmware LINK + UFW package attempt** from the
existing FM-1_795 Stage AQ Mac build, not a new transport design. Run on Mac.

Adds to the existing Stage AQ bridge:
- BBX1 read-only opcode 0x16 to return Sample A validity from the boot
  CRC, in the existing 15-byte ACK: index bit 0=valid; status 2 valid / 8 bad.
- Adds playback invalidation **before** future destructive BEGIN and full
  Sample A revalidation after successful ACTIVATE. These paths are wired for
  a future authorised writer; they are NOT exercised on physical hardware.
- Preserves all normal BBX1 opcodes 0x10..0x15, Sample B/C audio and Stage AO
  boot validation. It does not modify the existing Crate application.
- Maintains the Stage AN manufacturer VM project-save write block.

### IMPORTANT
- `STAGEAR_WRITE_GATE` is **0**, `write_authorised` is **0**, and
  blank-project and Companion backup permissions are **0**. Physical NOR
  writes cannot be requested by a MIDI message in this build.
- The altered JLFS app/config/audio partition has not been boot-tested on
  an FM-1. No device install or writer approval is implied by LINK PASS.
- The new 0x16 status command requires an accompanying Companion feature
  update later; old Crate remains unchanged.
- The active physical unit is running FM-1_793; preserve it.
- This is an implementation checkpoint, not the live Sample A swap release.
- Failing the build must STOP without flashing any device.

### Four Mac commands
```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAR_FM796_GuardedStatus_SOURCE.zip
bash scripts/run-stagear-macos.sh
cat hardware/ac791n/build/stagear_link/StageAR_Link_Report.json hardware/ac791n/build/stagear_link/StageAR_Package_Report.json
```

Dependencies already installed by previous work: Stage AM sample C source,
Stage AO packaging/decoding scripts, Stage AQ package and JieLi Mac toolchain,
plus authenticated Beta905 review bundle in Downloads. Do not overwrite
Stage AQ source or projects; these files are additive.

Generated firmware:
`hardware/ac791n/build/stagear_link/FM1_BBoy_StageAR_FM-1_796_REVIEW_ONLY.fwsc`

The next *separate* hardware gate is a read-only boot/XIP check of the
repartitioned image, followed by authorization policy for blank project &
verified Companion backup and controlled physical NOR trial. This package
must NOT be flashed without further review/approval.
