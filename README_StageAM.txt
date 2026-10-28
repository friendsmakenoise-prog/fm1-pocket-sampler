M-VAVE FM-1 B-BOY — STAGE AM SAMPLE-A HOT-SWAP IMPLEMENTATION CORE
28 OCT 2026

STATUS: SOURCE IMPLEMENTATION + ONE INTEGRATED HOST TEST PASSED.
NO FM-1 FIRMWARE HAS BEEN COMPILED FROM THESE NEW SOURCES.
DO NOT FLASH / DO NOT SEND MIDI TO FM-1.

Referenced pin:
  FM-1_793 / Beta905 / Stage AH, SHA-256
  df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380

What is implemented:
  * One-copy Sample A slot transaction format with 1024-byte metadata +
    76800-byte 8-bit u-law payload, 19 x 4096-byte sectors.
  * Bounded range 0x80000..0x92FFF (end exclusive 0x93000).
  * Streamed 32-byte BBX1 frames, packed into 256-byte flash page operations.
  * BEGIN/DATA/VERIFY/ACTIVATE/ABORT BBX1 framing in pure C.
  * Guards for ownership, explicit write permission, stopped transport,
    blank project and Companion backup confirmation.
  * CRC32 stream verification and independent complete flash readback.
  * Commit marker programmed LAST; power loss leaves invalid audio.
  * Final packaged FM-1_793 original Sample A extracted into a precise
    77824-byte offline seed image after verifying 230400-byte A/B/C SHA.
  * A temporary C-source excerpt with embedded A removed for the future
    linker rewrite. Clearly named DRAFT_NOT_LINKABLE.

What is NOT implemented, and must not be falsely implied:
  * New firmware link / app.bin geometry, JLFS app_area_head CRC reduction,
    physical flash access, flash ownership or XIP access in actual AC791N.
  * A safe ROM-to-partition relocation and post-link application check.
  * Wiring the new BBX1 handler to the FM-1 USB dispatch in a linked image.
  * Actual Companion backup UI/transfer and physical hardware swap.
  * Full A/B/C variable-length layout.

Why one slot first:
  Removing embedded Sample A releases 76800B. The old image's allocated
  app.bin would then nominally end at 0x7F4DC, below proposed A slot 0x80000.
  This is only a geometric estimate; new code growth, JLFS/app-area checksum
  ownership and build changes must be measured with the JieLi toolchain.
  The older 0x56000 three-slot plan CANNOT be automatically certified from
  Stage AH's existing image; it would overlap its current app allocation.

The sample slot cannot safely be written until a new packaged JLFS image
explicitly excludes its range from code / filesystem checksums AND updater
behaviour is established. Passing this test grants NO NOR WRITE AUTHORITY.

Four Mac commands (after moving ZIP to Downloads):
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageAM_SampleA_Implementation_SOURCE.zip
 bash scripts/run-stageam-macos.sh
 cat hardware/ac791n/build/stageam_candidate/StageAM_Source_Manifest.json

The C test is one integrated test, not a run of repeated flash ownership
surveys. It never communicates with an FM-1, and it uses a mock NOR buffer.
The next integration must be actual new linker/JLFS layout plus USB bindings,
then a review-only FWSC output from the Mac's JieLi compiler.
