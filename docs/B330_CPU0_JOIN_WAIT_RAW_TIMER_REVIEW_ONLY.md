# B330 — CPU0 join-wait diagnostic, using existing TIMER counters only

**29 December 2026. Source/host PASS. Native PI32v2 build and emulator NOT YET RUN. Review only, no FWSC, no hardware write.**

B329 proved that the accepted B326/B327 **full linked AUTO overlay** has a genuine CPU1 activation CALL inside `launch()` at `0x0202CF7A` → `b251_start_review` at `0x0201E722` (PI32v2 opcode `BF EA D2 8B`). The original main C source alone has no call, but this is not a production-link defect; `b265_poll` is hooked to the original audio-service call and launches the worker only after an eligible new Play/note action, idle music, no active writers and safe CPU1 power/held state. Native `C0HX` displays CPU0's first synth-voice peak only after a parallel CPU1 job has been submitted. **Physical FM857 CPU1 activation has not been independently measured.**

The next measurement gap is **CPU0 wait time at CPU1's join** (which contributes to OPS), versus **Sample C postjoin mixing** (in MIX). The original screenshots show C playing TOT 6203 / MIX 3312; C muted TOT 5798 / MIX 2951; playback volume does not change glitching. The 5804µs audio-buffer budget and postjoin MIX prevent indiscriminate extra CPU0 voices.

## Strict mutually-exclusive diagnostic proposal: J0HX

The B313 `b250_render.h` contains exactly one first-voice timing pair:

```c
if(sent)b313_voice_begin();
b250_voice(v[0],o[0]);
if(sent)b313_voice_end();
```

B330's **byte-reversible source patch** removes only those two timing calls from around the **unchanged** first voice; it places them directly before and after the original `link->join(link->ctx,&digest)` inside the original `if(sent)` block:

```c
b313_voice_begin();
result=link->join(link->ctx,&digest);
b313_voice_end();
```

**No work is moved between CPU0/CPU1.** The same original seven FM voices render in the same order. Original detached drum data and submit/join/retire digest/fault logic remain unchanged. Only what the existing `b313_peak_voice_ticks`/`b313_voice_count` observer records is altered; the **same original 20 bytes of B313 diagnostic BSS** are reused. No new mailbox fields, scratch buffers, global state, IRQ handlers, sample/FX processing, USB commands or firmware identity. A source-only overlay label changes `C0HX` to `J0HX` exactly, retaining all other `b265_prepare/poll/quiet/flash` functions and existing footer refresh rules.

**Interpretation is constrained:** J0HX is CPU0 **elapsed TIMER ticks spent inside join()**, including CPU0 polling/retirement overhead. It does *not* measure total CPU1 execution time from job publication to ACK, it does not measure postjoin Sample C mixer WCET, and raw TIMER ticks are not calibrated microseconds. Since C0HX and J0HX reuse the **same two existing counters**, they are different review builds; one firmware cannot report both simultaneously using this approach.

## Independently executed host tests

From exact accepted owner B313 ZIP SHA `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32` and B326 source ZIP SHA `327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec`:

- Original exact B313 `b250_render.h` SHA `a7e1e4ebbd254e41b25ca1bdc3ddcd30e34bb539ad83c68b13b82bcf3dd34ba5`, actual B326 `b265_live.c` SHA `f4a59e566d821044779fe7df5710ed18cff718e42ea65a16b7c2769d97bd7fb2`.
- Both source transformations invert back **byte-for-byte** to original; only two timing-hook relocation positions and four-character status label differ. All original safety and audio code is retained.
- Adapted original 57-case B313 host fixture asserts the TIMER begin/end callbacks now surround **the existing join** after one or two prejoin FM voices. Original `b250_link` is still exactly 20 bytes. Original pass/fault, digest, retires, no-worker, bounded WCET and fail-closed paths are preserved.
- Compiled host tests with **GCC and Clang, each at -O0 and -O2** with `-Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`: **57/57 cases PASS in all four builds**. This is functional host acceptance, **NOT** native target timing or 9-case musical emulator acceptance.
- Owner-download review ZIP: `B330_CPU0_JOIN_WAIT_TIMER_SOURCE_REVIEW_ONLY.zip` **14,846 bytes**, SHA-256 `9dca0514df221e8cd25458c763bad96e2dbc9c2db3d544b4f83ac7333bbe8031`; contains only source, reversibility patches, test fixture, compiler receipt and strict README. No firmware nor owner sample audio.

## Mandatory gates before an optional owner Mac PI32v2 build

A future B331 target preflight must compile the **full B323 bounded signed32 mixer native source with B330's relocated timer observer**, then rebase actual B326 AUTO/filter against its **new parent ELF symbols**. Source transformation is insufficient: the parent executable size and hook PCs may change. Keep original 64B CPU1 mailbox, 3,072B CPU1 stack, 20B transport, 5,856B static free RAM; reencode approved nine CALL sites including two original direct FMUS; reject **any candidate over FM857 occupied 185,180 bytes** or touching original saved non-FF suffix. Run the native nine-case emulator and compare **45/45** B313/B323/B326 musical hashes before proposing any separately approved firmware wrapper.

Even a PASS does not prove speedup: instrumented code itself can add cycles. The correct later hardware comparison would use the exact busy project, matched resets/play duration, Sample C active/muted, original filters and `TOT/MIX/LATE/FLIP`, and consider J0HX alongside actual CPU1 activation state. **No automatic extra CPU0 voice scheduling.**

**B328 M-Flasher download mode is blocked on the existing bespoke FM857**, so a current 1MiB physical NOR readback is unavailable; this project remains on the agreed two verified Complete Project backups and saved FM857 rollback path with additional unverified factory NOR/journal risk. No firmware flash is approved. No owner action for B330.
