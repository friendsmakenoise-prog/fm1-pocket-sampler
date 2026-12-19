# B303 — Exact B301 silent DMA and flash-quiet emulator review

19 December 2026. REVIEW ONLY. No firmware or device operations.

## Independently accepted B302 owner archive

The owner-uploaded B302_FAST_DRUM_INTEGRATED_EMULATOR_EVIDENCE_REVIEW_ONLY.zip has SHA-256 496822172a537d4aaad1c86f20183b5f813b0d26469419f1660806c12d0fa513, 23,762 bytes, 13 unique ZIP entries, and clean CRC. The receipt reports 9/9 cases PASS, no hardware or flash access. All nine original raw logs were independently verified against their receipt SHA-256s and 32-word SRAM dumps: serial and parallel cases match exact audio, drum state, gain, voice and nonzero counts, CPU1 seq=ack=4 per job set, digest fault retires worker with the serial reference audio, and no trace limit/audio fatal occurs.

All B301 source pins are immutable: native parent 7b8909e9985bd5c2debe1e82caefb65a41c183267ead12e0e0d2c90f19e00ae0, complete app 1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece (185180 B), original B288 external filter declaration restored and both auto-core/fast-filter native overlays independently checked. B302 is NOT physical 1 ms worker timing or real audio DMA proof.

## B303 lifetime review

B303 reuses the exact established B292 source-generator and parser, without changing its checks, plus B302's validated exact native image and ELF symbol map. It identifies B301's real B265 flash-quiet entry from the native auto-overlay symbols and verifies its address is inside the appended B301 application. The old B292 fixed B290 native addresses are intentionally NOT reused. It also checks B302's 9/9 receipt and all nine raw log SHA-256s on every fixture initialization.

The three established cases are serial_silent_32 (0 CPU1 jobs), cpu1_silent_32 (128 seq=ack/joins in 32 silent 256-frame render blocks), and cpu1_silent_then_flash_quiet (128 CPU1 jobs and one explicit post-entry B265 flash-quiet call). Cases confirm original audio hashes, first-failure 0, no fatal worker, bounded breakpoints, retired worker after quiet and reason code before audio stop. Original B292 generator is captured before overriding the shared harness, avoiding self-recursive code generation. The 40 startup flash-quiet calls are distinguished from the one explicit test event.

This is 32 directly invoked render blocks, not a wall-clock idle/USB/saved-project/physical DMA test. **No flash approval** and no FM857 installer created by B303.

## Run on Mac

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch feature/b303-fm857-fast-drum-silent-flash-emulator 2>/dev/null || \
    git switch --track origin/feature/b303-fm857-fast-drum-silent-flash-emulator
    git pull --ff-only origin feature/b303-fm857-fast-drum-silent-flash-emulator
    python3 -m py_compile scripts/beta303_fast_drum_silent_flash_emulator_review.py
    python3 -m unittest discover -s tests -p 'test_beta303*.py' -q
    python3 scripts/beta303_fast_drum_silent_flash_emulator_review.py --prepare-only
    python3 scripts/beta303_fast_drum_silent_flash_emulator_review.py

Upload B303_FAST_DRUM_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip from a hardware/ac791n/build/B286_FM855_DIAG_EMU_*/ folder whether PASS or STOP. This stage does not create a flashable firmware. Preserve FM856 installation, existing complete project backups and untracked fixtures. Do not treat prepare-only PASS as 3/3 completed emulator evidence.

On B303 complete PASS only, the next gate can package ONE FM-1_857 review-only candidate against exact FM854 rollback, rerun independent UFW/SFC/JLFS code-region/VM preservation checks, and patch full Companion exact identity gates plus complete-project exporter. After owner-approved SHA and verified backup, hardware acceptance remains TOT, LATE/FLIP and audible manual-pad stress in BOTH SINGLE and DUAL modes. No numerical host or emulator test can guarantee actual performance improvement.
