# Stage AX — remove early sample-XIP reads, preserve recovery

## Confirmed from firmware images (host-only)

- Known-working, installed **FM-1_793** authentic firmware has a larger `app_area_head` allocation and `cfg_tool.bin` near the end of the 0x93000-byte carried flash image.
- The experimental one-copy **FM-1_800** uses three sector-aligned sample slots from `0x5A000` through `0x92FFF`; its application area is shorter and `cfg_tool.bin` has moved.
- CRC16 for the new JLFS entries is valid in the packaged image, but this **does not** demonstrate that the manufacturer's boot/update code accepts the geometry.
- FM-1_795 did not boot on hardware; the cause has never been isolated. Its firmware also ran synchronous Sample A CRC validation early in startup, which could have contributed to boot trouble, but this remains unproven.

## Source implementation

Stage AX changes the FM-1_800 generated source by inserting a single `stageax_boot_epoch_ms` timestamp **after `bb40_boot_splash()`**, preserving the original `boot_recovery_requested()` check preceding it. While `bb_ms() - epoch` is below 5000 ms, no `stageaw_validation_tick()` call can occur. Thereafter, the existing bounded `stageaw_crc_tick()` reads at most one 256-byte audio page per quiet foreground pass. Sample playback stays invalid until each full CRC passes; read-only BBX1 0x16/0x17/0x18 status replies do not grant write permissions.

No code is added that changes the flash layout, the original sample hashes, project journal ownership or OTA path; the new application source still links against the existing one-copy engine. This is a boot-*risk reduction*, **not** a known-good hardware fix.

## Reproducibility and next engineering decision

Actual Mac link report must be `LINK SUCCESS — REVIEW ONLY`, the package must pass SHA and JLFS checks, and `StageAX_Boot_Layout_Comparison.json` must show exact confirmed structural differences relative to FM-1_793. Then undertake a deliberately planned, owner-approved boot-only test with known-good recovery image and flash backups available. There must be **no** sample erase/write or project-VM write in this candidate, even if the package is ever installed after separate approval.

**Never flash FM-1_801 merely because the scripts pass.**
