# B323 — one consolidated PI32v2 target test for Sample C chopped-volume hot path

**Date:** 26 December 2026  
**Status:** target native build and emulator still pending. Review only; **do not flash**.  
**Branch:** `feature/b323-native-chop-gain-matrix-preflight`

## Background: B321 is functionally safe but not a proven optimisation

The B321 owner archive's actual JieLi ELF and all 9 native two-core emulator cases are independently accepted, matching 45/45 musical hash values from B308 and B313, despite its final receipt reporting STOP due to a now-fixed `cases[].words.first_failure` JSON error. However, B321 increased `bb_chop_render_voice` from **434 to 448 bytes**, 131 to 139 instructions. It should **not** be promoted as a performance optimisation without target cycles; the PI32v2 processor efficiently compiles the original 64-bit signed multiply/shift using native register pairs.

The more promising source bottleneck is in the **original** `bb_chop_mix_one` at `0x02001E6C`: the level scaling inlines **two native signed register-pair multiply plus 64/32 divide-by-100 operations per chopped current/tail voice pair**. Across A/B/C, up to six operations per output frame. This only happens when the respective voices are active; muting zeroes their contribution after rendering, so mute is not equivalent to skipping all playback/FX work.

B322 proves that, for this exact local chop renderer, the maximum sample result magnitude is **8,388,352**, and the absolute product with even an invalid maximum `uint8_t` channel level 255 remains **2,139,029,760**, below `INT32_MAX`. Therefore signed 32-bit multiplication/division-by-100 is bit-identical to the original signed 64-bit operation on every possible valid chop output (including negative truncation and mute states). Four variants use unsigned-byte levels without reinterpreting mixer UI controls and include 100%/zero-volume shortcuts. Host C tests compile and execute the actual function strings at -O0/-O2 with UBSan, all **256 level values, mute on/off, A/B/C and one million random bounded samples**.

## Exact native scope

B323 reuses the complete accepted **B313 JieLi compile, link, CPU0/CPU1 mailbox and nine-call emulator runner**. It authenticates original B313 ZIP SHA `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32` and real ELF SHA `78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6`.

The original compiler output is **328 bytes / 106 disassembled instructions** for `bb_chop_mix_one`. The script stages four separately SHA-verified and **byte-for-byte reversible** source variants:

| Variant | Native experiment |
| --- | --- |
| `signed32` | 32-bit signed product and 32-bit signed /100, every unmuted level |
| `signed32_fast100` | Same, bypass gain exactly at 100% |
| `signed32_fast100_zero` | Same, bypass gain at 100% and zero |
| `signed64_fast100` | Original 64-bit signed division for other levels, bypass exactly 100% |

Each full native build must independently retain mailbox at `0x01C1DB40` with 64-byte alignment, 3,072-byte CPU1 stack at `0x01C1DBC0`, 20-byte `link` at `0x01C1E8F8`, exact B313 20-byte post-link observer BSS and **5,856 bytes RAM reserve**, and two original AUTO/filter overlays with the original nine approved PI32 CALL patch sites. Original FM and drum DSP, reverse/loop, crossfades, filters, audio effects and 64-bit sample phase are untouched.

The runner records the actual `bb_chop_mix_one` **native text bytes and disassembled instruction count** for each variant in `B323_NATIVE_VARIANT_COST_MATRIX.json`. It chooses a candidate ONLY if at least one static metric is smaller than the real original. If none is smaller, it **STOPs without an emulator or FWSC** (native complexity alone is not a reason to proceed). The chosen candidate alone is replayed through the nine-case native emulator with B308 equivalence and an additional **45/45 direct audio/voice/drum/gain/nonzero hash comparison against original B313**, including the exact `words.first_failure=6` CPU1 digest-fault fail-closed case.

**Important:** target instruction count and text bytes are *static proxies*, not measured cycles or evidence of Sample C deadline relief. The nine inherited emulator cases protect sound/state but do **not** reproduce the user's busiest A/B/C Sample C audio workload, and they cannot replace a real performance trial.

## One consolidated offline Mac command, only after source CI

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b323-native-chop-gain-matrix-preflight 2>/dev/null || git switch --track origin/feature/b323-native-chop-gain-matrix-preflight
git pull --ff-only origin feature/b323-native-chop-gain-matrix-preflight
python3 -m py_compile scripts/beta323_native_gain_matrix_emulator_pretrial_review.py && python3 -m unittest discover -s tests -p 'test_beta323*.py' -q && python3 scripts/beta323_native_gain_matrix_emulator_pretrial_review.py
```

Output, PASS or STOP: `B323_PI32V2_CHOP_GAIN_MATRIX_EMULATOR_REVIEW_ONLY.zip`, containing selected real ELF, all four variant compile logs, cost matrix, ABI/nine-hook evidence and (only if a variant is statically improving) the nine-case actual emulator evidence.

If no original B313 source/SDK is found, original accepted B313 switch inputs may be supplied as `--b313-zip`, `--b307-zip`, `--b308-zip`, `--b312-zip`, `--b288-zip`. The runner does not download arbitrary missing SDK headers, weaken native guards or flash.

## Hardware gate unchanged

FM857 is installed, Companion 0.3.35 remains on port 8765 unless explicitly restarted. The independently verified B317 FM858 readout firmware exists but remains REVIEW ONLY. Before any physical firmware trial, current backups, physical NOR/sound bank protection, rollback, Companion FM858 compatibility and explicit owner consent to an exact immutable FWSC SHA are still mandatory.

The physical comparison must have the same busy project, filter, Sample C mute and volume states and **reset/elapsed playback time** for `TOT/MIX/LATE/FLIP`, then on approved diagnostic `C0HX` raw TIMER peak and audible glitching. There is no claim yet that this optimisation fixes crackle.
