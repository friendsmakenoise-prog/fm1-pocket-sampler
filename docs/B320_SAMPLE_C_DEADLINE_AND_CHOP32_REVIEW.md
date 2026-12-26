# B320 — FM857 Sample C timing root-cause/source arithmetic review

**Date:** 26 December 2026  
**Disposition:** PASS **offline host C arithmetic and real-sample voice-state parity**; PI32v2 native timing, emulator and firmware build **NOT YET VERIFIED**. FM857 stays installed; B317 FM858 remains separately audited REVIEW ONLY, not approved to flash.

## Observed hardware evidence

User compared the *same* FM857 Synth Performance busy project with Sample C playing versus muted. User confirmed **reducing Sample C volume did not alter audible crackling or glitching**.

| Counter | Sample C playing | Sample C muted |
| --- | ---: | ---: |
| CTL | 40 µs | 39 µs |
| OPS | 2,846 µs | 2,806 µs |
| MIX | 3,312 µs | 2,951 µs |
| **TOT** | **6,203 µs** | **5,798 µs** |
| **LATE** | **566** | **0** |
| FLIP | 1,576 | 82 |

Counters `CTL/OPS/MIX` are captured from the **same 256-frame render buffer when a new TOT peak is recorded**, but they do not isolate Sample C alone. `LATE` and `FLIP` accumulate across elapsed playback and can have different reset points; they are **not directly comparable per second** without identical reset/duration. Peaks are **not typical or average CPU utilisation**.

From the **actual owner-accepted B313 native source**, `BB_HALF_FRAMES=256`, sample rate **44,100 Hz**, `BB_AUDIO_HALF_US=(256*1000000)/44100=5,804 µs` (integer floor). `bb_audio_service()` marks `LATE` if **render time > 5,804 µs**. Hence the observed playing peak exceeds the threshold by **399 µs**, while the muted peak is only **6 µs under**. This is direct evidence of a real-time deadline-risk regime. The unchanged audible problem when lowering volume argues against simple master-output amplitude clipping as the sole explanation, but does **not** isolate one DSP function as the definite cause.

## Actual Sample C processing path (not an imagined drum sample)

The B-Boy unit has **three independently playable A/B/C chopped loop tracks**, `BB410_TRACKS=3`. In the accepted source:

`bb_fm_render` → `bb_sample_mix_one` (16 drum voices, possibly on CPU1) → `bb_chop_mix_one` (A/B/C chopped loop tracks on CPU0) → `bb76_insert_bus(t,bus)` (filter/crush/delay) → preview/master/clipping → DMA buffer.

**Critical observation:** In `bb_chop_mix_one`, Sample C's current or fading tail voices are **rendered and advance their phase even while the C channel is muted**. `bb53_gain_i32(input,t)` returns zero for a muted channel, but it runs **after** `bb_chop_render_voice` has computed the current sample. Its filter/crusher/delay insert still runs per track and frame, receiving a zero bus when muted; internal tail state and filter response may differ. It is not correct to claim muting automatically saves all sample decoding work or to skip an insert based only on mute status. No user-facing feature or audible tail may be removed to make a benchmark look good.

## Safe candidate: eliminate avoidable 64-bit hot-path arithmetic

`bb_chop_render_voice` (original `main_b300.c` from exact owner B313 archive) uses signed 64-bit multiplications in **four** per-active-voice operations: Q16 linear interpolation, two gain stages and final sample multiplication. These are strong candidate costs on a small PI32v2 microcontroller, although their actual cost must be measured on the native toolchain. No broad performance improvement is claimed yet.

B320's source patch changes **only those statements** to bounded unsigned 32-bit products, preserving the exact truncation/floor rounding for negative PCM samples:

- Original μ-law lookup yields `int16_t` samples, so each difference magnitude is at most **65,535**; `65535*65535+65535` fits `uint32_t` and produces the original Q16 arithmetic signed-floor interpolation.
- Envelope `gain_q15` is at most **32,767**; crossfade `extra_gain_q15` at most **32,768**, from the only two original call sites. Track/slice `bb40_gain_mul` caps the playback gain at **131,068**; the two gain multiplications fit `uint32_t`.
- Final interpolated PCM magnitude is at most **32,768**. Even `32768*131068+511` fits `uint32_t`, so 32-bit output scaling preserves the original signed-floor right shift by nine.
- The original **64-bit phase accumulator stays 64-bit** because track loops can exceed 65,535 frames; loop modes, reverse playback, edge fades, retrigger tails and the existing three tracks are not modified.
- The original 16-drum CPU1 worker, DX7/MSFA synth, resonant filters, crush/delay, firmware identity, project storage and display remain unchanged.

A small `b320_chop32.h` contains the signed-floor helper functions, with **no new globals**. `scripts/beta320_sample_c_mix32_source_review.py` authenticates the exact B313 archive SHA-256 `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32` and native `main_b300.c` SHA-256 `87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98`, verifies bounds/call sites, performs three uniquely anchored source replacements, and proves the inverse restores **every byte** of original source. It generates **source-only** review ZIP, *never* an ELF/FWSC or firmware candidate.

## Standalone B320 owner-download review evidence

A CRC-clean review ZIP was independently generated in the analysis workspace:

- `B320_SAMPLE_C_MIX32_SOURCE_AND_HOST_REVIEW_ONLY.zip`, **105,684 bytes**, exact SHA-256 **`2b19aa905796d808bc11f272bb324d921a912b2793e7733880e1932b5a1109ba`**.
- Includes inverse-guarded `B320_EXACT_SOURCE_DELTA.patch`, candidate main C source, arithmetic header, real-function host parity harness, JSON test receipt and review-only README.
- **Does not** contain any owner's sound data, FM858/FWSC firmware, PI32v2 binary or a hardware flashing utility.
- Derived sound file SHA-256 fingerprints from accepted owner's second Complete Project: A `46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc`; B `ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a`; C `d8ee89d1211e1eb8746f187354b7ac9289c259496be8cfcf2d4cd5377f8d3c15`.
- A successful `guards_pass_for_host_arithmetic_only` entry must **never** be promoted to native PI32v2/firmware/hardware approval.

## Independent host-parity work already done

Using the exact Sample A/B/C sound data from the user's verified second FM857 Complete Project backup (not synthetic substitutes), independently extracted the original source's **real μ-law decode lookup table, `bb_chop_voice_t` layout and original `bb_chop_render_voice` function**, compiled both original and altered voice functions into one host test, then advanced identical independent voice states.

**PASS across four separate compiler builds:**

- GCC `-O0`, GCC `-O2`, Clang `-O0`, Clang `-O2`; all with `-Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`.
- **14,976 sample-sourced slice scenarios**, each advanced for **36 successive frames** = **539,136 sample-output and complete voice-state comparisons per compiler**, including A/B/C, reverse/loop, wide step values, attack/tail fade ages, silence, maximum gain and intermediate gain.
- **1,500,000 additional signed-16 PCM/fraction/gain/output arithmetic comparisons per compiler**, including negative/fractional rounding. No mismatched samples, phase or state; no UBSan errors.
- The review-only evidence ZIP contains **code and test harness, but no private sample audio**; the sample-bank SHA fingerprints are recorded to authenticate this evidence. It does not contain firmware.

This proves candidate C bit equivalence on the host under those tested conditions. It does **not** establish that PI32v2 compiler lowers multiplication more efficiently, or that loaded FM857/FM858 workload and all 9 native dual-core emulator hashes remain bit-equal after a new main-app compile.

## Acceptance sequence, without repeatedly consuming owner's Mac test allocation

1. **B320 source and portable C CI** on Linux and macOS; the GitHub suite uses 1.5M standalone arithmetic cases in each of two compiler optimisation modes (without hardware).
2. If green, prepare a *separate* authenticated target-native B321 experiment. It must compile the complete parent with **identical 64-byte CPU1 mailbox, 3,072-byte CPU1 stack, 20-byte transport link, original sound banks, reserved RAM and no new transient unsafe shared memory**; rebase existing AUTO/filter overlays; and verify the original 9 CALL windows.
3. Compare full 9/9 two-core emulator cases, including overlapping drums, Sample C, reverse/loop/retrigger and original digest-fault fail-closed path. **Emulator fixture may need an explicit active Sample C workload**; former B308 nine cases prove legacy parity, not maximum sample C stress.
4. Measure native PI32v2 static instruction/disassembly and, when independently approved, on-device `TOT/MIX/LATE/FLIP` and `C0HX` (raw TIMER peak) using the *same* project, volume and active A/B/C workloads. **Do not infer speedup from host benchmark.**
5. No flash instruction until independent FWSC wrapper and exact FM857 rollback/sounds/Companion checks have been re-run and owner explicitly approves the exact SHA.

**Current disposition:** verified implementation hypothesis and bounded proof; no musical features removed, no changes to the user's installed FM857 or running Companion. The source branch remains **review only**.
