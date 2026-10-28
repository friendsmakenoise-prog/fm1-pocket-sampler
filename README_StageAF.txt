STAGE AF — FM-1_792 — LOSSLESS LEGACY FM VOICE DEDUPLICATION
===========================================================
STATUS: SOURCE REVIEW ONLY; Mac JieLi compilation not yet performed.

The independently audited FM791 linked ELF contains both:
  - BB46_FACTORY_VCED[8][155]: 1,240 legacy engineering-preset bytes
  - BB54_PACKED[50][128]: 6,400 bytes of the 50 curated factory voices.

Decoded bank entries at ORIGINAL factory IDs 0,1,2,3,32,33,34,35
match the eight VCED fallback voices exactly (155 of 155 bytes per voice).
The exact source patch removes only the redundant 8x155 raw table, and
maps legacy engineering fallback IDs 128..135 to those eight original factory
IDs before calling the existing VMEM->VCED decoder.

No FM synthesis equations, 50 curated presets, B-Boy sample bank, drum bank,
project save/load, flash write regions, OTA updater or USB receiver are changed.
Original factory IDs remain intact. A direct byte-for-byte source reversal gate
is enforced. If prior build binary checks demand the redundant table, the
builder will STOP; do not bypass checks without a separate audit.

Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAF_FM792_Lossless_Voice_Dedup_SOURCE.zip
  bash scripts/run-stageAF-voice-dedup-macos.sh
  bash scripts/build-beta904-fm792-macos.sh

If successful upload:
  hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip

DO NOT FLASH FM792 until its linked firmware and RAM/resource checks are
independently reviewed. FM791 remains the working physical baseline.

This creates code/storage headroom only. It does NOT enable sample writes.
The audio-storage ownership question (manufacturer VM) remains unresolved.
