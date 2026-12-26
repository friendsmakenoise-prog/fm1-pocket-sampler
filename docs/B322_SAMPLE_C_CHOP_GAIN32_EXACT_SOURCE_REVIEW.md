# B322 — exact Sample C chopped-channel volume arithmetic experiment

**Date: 26 December 2026**. **Review only. No FWSC. No device access.**

## What B321 actually demonstrated

The owner's `B321_PI32V2_CHOP32_NATIVE_NINE_CASE_REVIEW_ONLY.zip`, SHA-256 `8317c99cf90f3bb1bb8de19f35ea547e92a39f20898cafca7e51fc2e8cc0dfbb`, includes a completed, fully linked JieLi PI32v2 program with the original 64-byte CPU1 mailbox/20-byte link and successful native dual-core emulator.

Independent replay of actual B321/B313/B308 emulator ZIPs confirmed **nine matching cases and 45/45 identical musical hash values**. `parallel_digest_fault` has `cases[].words.first_failure = 6`; the final B321 report was **STOP** only because its script mistakenly looked at `cases[].first_failure` (fixed and regression-tested). **No B321 rerun is needed to recover these facts.**

Crucially, B321's rewritten per-voice signed 64-bit multiplies **increased** the compiled PI32v2 chop function from **434 B/131 instructions to 448 B/139 instructions**. The JieLi CPU natively supports register-pair signed multiply/shift and can already lower the original expression efficiently. No evidence yet shows B321 faster on hardware. The optimized audio source is NOT promoted into a firmware candidate.

## A narrower, more promising target

From the **original exact B313 main source**, `bb_chop_mix_one` calls `bb53_gain_i32` **twice per chopped track when current and fading tail are active**. Across sample channels A/B/C, that can be **six volume operations per output frame** at 44.1 kHz. In the actual original PI32v2 disassembly of `bb_chop_mix_one` at `0x02001E6C`, both calls inline a **register-pair 64-bit signed multiply and 64/32 signed divide by 100** (for example `r11_r10 = r1_r0 / r2 (s)`). That is much more directly connected to the extra mixer load than globally replacing each 64-bit chop multiply.

`bb53_gain_i32` is used **only** in the A/B/C chopped loop mixer (two calls, no synth/drum uses). Its input comes from `bb_chop_render_voice` and is bounded by the source's original int16 PCM sample and `bb40_gain_mul` limit:

- `|sample| ≤ 32768`, gain after original attack/edge/extra and track-slice gain ≤ `131068`.
- Absolute output magnitude after original Q9 signed-floor scaling ≤ `(32768×131068+511)/512 = 8,388,352`.
- A/B/C mixer channel level is an unsigned **8-bit** value (0–255). Even the maximum possible product **`8,388,352×255 = 2,139,029,760` fits signed 32-bit (`INT32_MAX=2,147,483,647`)**.

Thus in the *chop mixer only*, computing `(input * (int32_t)level)/100` in signed 32-bit has the exact same truncation toward zero and numerical output as `(int32_t)(((int64_t)input*level)/100)` for every **valid renderer output**. This does **not** justify applying the 32-bit version to unrestricted synth or drum signals.

Four reversible variants of the same single function:

| Variant | Change |
| --- | --- |
| `signed32` | Use safe signed 32-bit product and native signed 32-bit /100 for all levels |
| `signed32_fast100` | Also skip arithmetic exactly when channel level is 100 |
| `signed32_fast100_zero` | Additional zero-level shortcut |
| `signed64_fast100` | Keep the original signed 64-bit division for non-100 levels, only fast-path exactly 100 |

All variants first retain **original mute behaviour**; reading the volume is done only if unmuted. There is no change to the volume UI, save/restore, A/B/C samples, crossfade tail stepping, filter/crush/delay, synth, CPU1 worker, journals or sample sound files. Each transformation is **byte-for-byte reversible** against the SHA-pinned original native `main_b300.c` `87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98` from exact original B313 ZIP `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`.

## Host C checks, then native

`tests/test_beta322_chop_channel_gain_ci.py` recompiles the **actual original function and four variant source strings** under `-Wall -Wextra -Werror -fsanitize=undefined`, at `-O0` and `-O2`. It compares original vs all four candidate outputs across:

- all **256** possible 8-bit channel volume levels;
- mute on and off, each A/B/C channel, signed edge-input extremes and one million random bounded input/volume/mute combinations;
- negative-number division rounding and the original exact 100% volume case.

This is a mathematical and host-native source proof, **not** a PI32v2 execution-time benchmark. A follow-on B323 native preflight must compile four variants against the full exact original B313 PI32v2 source, require identical CPU1 mailbox/stack/link/BSS alignment, evaluate the actual `bb_chop_mix_one` native instruction bytes and count against the original **328-byte / 106-instruction** mixer, and replay the real nine-case emulator against B313/B308 before consideration.

Even a smaller PI32v2 mixer does **not** prove a 405-µs Sample C benefit or eliminate `LATE` without actual on-unit instrumentation. No firmware has been generated, no installed FM857 changed, and B317 FM858 remains separately REVIEW ONLY with independent backup/rollback gates intact.

**Avoid another owner run until source/CI checks and the native B323 runner itself are preflighted.**
