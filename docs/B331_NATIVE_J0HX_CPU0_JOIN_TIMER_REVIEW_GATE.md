# B331 — native J0HX CPU0 join-wait observer with preserved B323 mixer

**Date:** 29 December 2026  
**Status:** 4 SHA-pinned actual owner archives PASS independent offline source feasibility and 57/57 handoff cases × 4 host compiler builds. **New JieLi PI32v2 compilation and 9-case simulation have not been executed yet.** Strictly **review only**, **no FWSC or flash approval**.

## Exact existing evidence and what is being changed

The source family is:
- B313 original native CPU0+CPU1 project/archive SHA `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`, original main C SHA `87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98`.
- B323 selected signed32 mixer/archive SHA `9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264`, only changed original B313 `bb53_gain_i32`; main SHA `db30f000ce11fee34fac2079a7bc1a871f01d348735ac65085ec55315d5db476`.
- B326 integrated B323 mixer + B317 compact `C0HX` source/archive SHA `327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec`. Native program 185,128B; exact original occupied executable cap from FM857 is 185,180B, leaving only 52B. CPU1 64-byte mailbox, 3,072B stack, 20-byte link and 5,856B free RAM preserved; 9/9 emulator cases, 45/45 audio/state hashes against original families.
- B330 join-wait source review/archive SHA `9dca0514df221e8cd25458c763bad96e2dbc9c2db3d544b4f83ac7333bbe8031`.

**The B330 change is strictly diagnostic.** It takes the already-present raw CPU0 TIMER hooks `b313_voice_begin/end` from around the first synth voice and places them around the existing `link->join()` call, without moving or adding FM processing, drum jobs, filters, sound playback, crossfades, memory fields or notes. The AUTO overlay source changes its four-character footer label from `C0HX` to `J0HX`. These variants are mutually exclusive and reuse the same original B313 timer BSS. J0HX means **CPU0 time inside join(), not total CPU1 processing time**. Hardware TIMER frequency is uncalibrated.

Source SHA pins:
- Original `b250_render.h` = `a7e1e4ebbd254e41b25ca1bdc3ddcd30e34bb539ad83c68b13b82bcf3dd34ba5`.
- B330 moved-hook header = `51a1cd2b4eb87309386b89dc2acff8521ee590efead9838d5c595923149bcf1e`.
- Original B326 optimized AUTO `b265_live.c` = `f4a59e566d821044779fe7df5710ed18cff718e42ea65a16b7c2769d97bd7fb2`.
- B330 changed J0HX AUTO source = `fba48b5715f817c4796d4704b45553d2df9853266b200464640b2f7ab3d7ce7a`.

## Independently executed local preflight

Reopened the four actual accepted owner ZIPs, validated all source archive SHA-256s, every member's CRC and name safety, three original 9-case `guards_pass` receipts, B330's accepted original host receipt, and exactly three unique code modifications:

1. **B323:** one signed 64-bit multiply/divide-by-100 converted to bounded signed32 inside `bb53_gain_i32`, no other original main-source byte altered.
2. **B330:** two existing TIMER call anchors moved from around first FM voice to around CPU1 `join()`; the transformation is reversible to the exact original native `b250_render.h`.
3. **B330:** exactly four-character `C0HX`→`J0HX` label substitution in the B326 AUTO source, with CPU1 launch/action/retirement unchanged.

The B326 native parent was 182,360B with exactly nine original 4-byte CALL sites, seven overlay redirects and two original direct FMUS calls, and 185,128B total compact app.

Also compiled and ran the **actual B330 source archive's original 57-case B313 handoff C harness**, with the B330 moved header on GCC and Clang, `-O0`/`-O2`, with `-Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`. **All 57 cases PASS in every build**, including original submit/join/retire/fault/zero-job checks.

Independent source-only JSON `B331_JOIN_WAIT_NATIVE_INPUT_FEASIBILITY_READ_ONLY.json` records the exact SHA pins and explicitly reports `new_PI32v2_program_compiled=false`, `new_nine_case_emulator_run=false`, `new_PI32v2_executable_fits_proven=false` and `flash_approved=false`.

## Native JieLi preflight implementation

`scripts/beta331_j0hx_native_compact_dualcore_pretrial_review.py` reuses the accepted B313 native toolchain/host/PI32v2 linker and original overlay build, **not a replacement emulator or a new CPU1 ABI**. It:

1. Authenticates the three required owner native ZIP SHA-256s (B313, B323, B326) and recreates B330's exact source transformations with pinned SHA-256s. The original B330 14KB ZIP can be independently supplied as an optional additional source check, but is **not required on the owner's Mac**.
2. Patches only B313's staged original main with the selected B323 bounded gain and original `b250_render.h` with B330 join-hook timing. Recompiles the **entire CPU0/CPU1 native program** with the original `-Os` flags, original RAM layout and original nine CALL windows.
3. Derives AUTO linker aliases from the **newly linked native ELF symbols**, re-renders exact B326 `J0HX` source with `-Oz` and existing HEX telemetry header, then rebuilds the unchanged filter, enforcing no new RAM/data/BSS.
4. Re-encodes original nine PI32 CALL windows; restores the final two original direct FMUS CALLs, retaining exactly seven approved AUTO/filter redirects. Ensures no parent bytes changed outside approved CALL windows.
5. **HARD STOP if the new total APP exceeds 185,180B**, or any original 64B mailbox, 3072B CPU1 stack, 20B transport link, original 5,856B static free RAM or flash identity invariant changes. B326's old 52-byte margin cannot be assumed to carry over through recompilation.
6. Runs all nine musical dual-core emulator scenarios, compares **45/45 musical audio/voice/drum/gain/nonzero hashes separately against accepted B313, B323 and B326**, and checks the intentional CPU1 digest fault first_failure=6.
7. Emits a no-FWSC `B331_NATIVE_B323_GAIN_J0HX_JOIN_WAIT_EMULATOR_REVIEW_ONLY.zip` whether the native run passes or stops. No firmware image is built and no device is accessed.

`--source-only` mode requires only the three original B313, B323 and B326 native ZIPs and runs no native toolchain. If the original B330 source ZIP is available, it may be checked with optional `--b330-zip`; its absence does not relax the pinned header/footer SHA-256 gates. The public GitHub Mac/Linux CI only runs script syntax and pure source guards and must not be mistaken for actual target acceptance.

**Build input simplification:** The actual selected B330 J0HX header and overlay C files have immutable SHA-256s from the independently executed four-archive source audit. The native runner reconstructs those files directly from B313/B326 and refuses any checksum drift. **Owner Mac needs no separate B330 ZIP.**

## Expected owner Mac test (only when requested)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b331-native-j0hx-cpu1-join-observer-preflight 2>/dev/null || git switch --track origin/feature/b331-native-j0hx-cpu1-join-observer-preflight
git pull --ff-only origin feature/b331-native-j0hx-cpu1-join-observer-preflight
python3 -m py_compile scripts/beta331_j0hx_native_compact_dualcore_pretrial_review.py
python3 -m unittest discover -s tests -p 'test_beta331*.py' -q
python3 scripts/beta331_j0hx_native_compact_dualcore_pretrial_review.py --source-only
python3 scripts/beta331_j0hx_native_compact_dualcore_pretrial_review.py
```

If the **three required** B313/B323/B326 native ZIPs are not in historical `hardware/ac791n/build/B3*/` folders or `~/Downloads`, supply `--b313-zip`, `--b323-zip` and `--b326-zip` with actual paths. B330 is recreated exactly from those sources: no B330 download needed. The B313 native backend still accepts its original source input switches `--b307-zip`, `--b308-zip`, `--b312-zip`, `--b288-zip`, only when needed. No code path flashes the unit.

## Hardware and recovery boundary

The currently installed firmware is **FM857**. There is no physical TIMER calibration, nor proof the installed FM857 and the review-only B327 candidate both have active CPU1 after a fresh Play/note trigger. The B329 linked activation mechanism is confirmed in **B326/B327**, not a direct physical FM857 readback.

The bespoke FM857 did not enter M-Flasher mask-ROM download mode, as confirmed by the owner; **B328 physical 1MiB readback remains blocked and is not a mandatory step to run B331 offline**. The two Complete Project backups and B319 recovery kit protect sounds/song data but do not establish factory NOR/bootloader/project-journal or actual rollback recovery. No m-bootloader installation, ROM soft-key patch, physical update, Companion restart or flash authorisation is part of B331.

**The objective remains CPU symbiosis:** quantify CPU0 join wait separately from postjoin Sample C `MIX` and full `TOT/LATE/FLIP`, before enabling any extra CPU0 overlap. A faster mix opcode or earlier CPU1 ACK alone does not establish that the 5,804 µs half-buffer deadline is met.
