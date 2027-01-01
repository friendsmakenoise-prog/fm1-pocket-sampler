# B332 — independent B331 J0HX native acceptance + saved-FM857 FWSC wrapper

**Evidence: 1 January 2027. DISPOSITION: offline PASS ONLY, NOT hardware-approved.**

## B331 owner JieLi native result independently audited

Exact uploaded ZIP `B331_NATIVE_B323_GAIN_J0HX_JOIN_WAIT_EMULATOR_REVIEW_ONLY.zip`, SHA-256 `cfdd36b693f01aef958b9ef135aeb2fa1033187b513a165de5b0c6c1dcef00f3`; **49 unique, safe, CRC-clean members**. The original receipt says `guards_pass=true`, `emulator_cases_passed=9`, `firmware_generated=false`, `flash_approved=false`. The actual independent owner audit is `B331_INDEPENDENT_NATIVE_JOIN_WAIT_ACCEPTANCE.json`, SHA-256 **`4a043da2052230c36d11d990dbbdecf8d6ec74d70dfaae44982f29aa25026fca`**.

Independently opened actual ELF32 PI32v2 `.text`, `.ram_text`, `.data`, `.symtab` and compiled AUTO/filter sections, compared their bytes with the native binaries and reviewed CALL relocations:

| Property | Original B326 C0HX | New B331 J0HX |
| --- | ---: | ---: |
| Main CPU0/CPU1 native parent | 182,360 B | **182,328 B** |
| AUTO compact overlay | 2,540 B | 2,540 B |
| Filter overlay | 228 B | 228 B |
| Final executable | 185,128 B | **185,096 B** |
| Existing FM857 occupied executable | 185,180 B | 185,180 B |
| Remaining executable headroom | 52 B | **84 B** |
| Static RAM remaining | 5,856 B | 5,856 B |

B331 original final native app SHA-256 **`f4435749617addc582e17a00009515844b3ba47449cac8a57d51a35a4a425c39`**. The original bounded B323 32-bit chop mixer C source is byte-exact in B331; the B330 two-site join-wait TIMER header and exact J0HX display source are byte-exact. No differences in CPU1 detached drum transport, existing HEX telemetry header, FM/samples, filter source or host handoff reference.

The actual B331 native parent has 64-byte-aligned mailbox at `0x01C1DB40`, CPU1 stack `0x01C1DBC0..0x01C1E7C0` (3,072B), original 20B transport link at `0x01C1E8F8`, BSS end `0x01C1E920`. The actual PI32v2 linker created exactly **seven redirected AUTO/filter CALLs and two unchanged direct FMUS calls**. Independently reencoded all nine relative instructions from PC and destination: 21 changed parent bytes, **zero differences outside seven approved call windows**. B331's actual compiled AUTO `launch()` retains a direct CPU1 startup CALL into `b251_start_review()` at `0x0202CF5A`. Actual linked APP contains one `J0HX` caption and no `C0HX` caption.

Independently reopened all B331 nine musical emulator case logs and each log's SHA-256. **Nine of nine pass**, no trace exhaustion or nonzero exit status. **45/45** audio, voice, drum voice, drum gain and nonzero-output values match each of **B308, B313, B323 and B326**: 180 independent reference field comparisons. CPU1 digest fault remains code **6**. These are regression tests, not calibrated hardware timing.

**Evidence packaging correction:** The user-uploaded B331 ZIP has a legacy file `B314_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin` which is an **intermediate nine-redirect image**, differing by six bytes at exactly the two FMUS CALL sites from the final, emulator-tested `B331_J0HX_JOIN_WAIT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin`. The latter is the **only accepted final app** and matches the B313-named final alias. The B331 runner source was corrected in commit `145c9f26864d9af99c265c691d872a38ddd63058` to make all three output filenames point to the same final native app in future archives. This does **not** invalidate the already-tested B331 app or require an expensive owner native rerun. Never use the legacy intermediate as an installation source.

## B332 — exact saved-image wrapper, two original byte-exact positive controls

Using the **original accepted saved FM857** `FM857_ACCEPTED_ORIGINAL_DO_NOT_FLASH.fwsc`, SHA-256 `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2`, first rewrapped:

1. Original accepted B317 C0HX app to its original B317 FM858 FWSC **byte-for-byte**, SHA-256 `9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57`.
2. Original B326 app to accepted B327 C0HX FM858 FWSC **byte-for-byte**, SHA-256 `038e0745b1d79bd58b29fd1f0613812125fef612e0a16752d6cc11154f7465a4`.

Only then repackaged the exact B331 J0HX final executable with the separate `FM-1_858` identity. The new **review-only** `B332_FM858_J0HX_JOIN_WAIT_REVIEW_ONLY_DO_NOT_FLASH.fwsc` is **699,956 bytes** and has SHA-256:

`eda9557d897fb8753c8eec334408357db2c4b5a96e2fce1924b1a0668bfb45e0`

Reopened all 20 outer identity frames, eight UFW entries, decrypted rolling-XOR flash, seven JLFS descriptors, app/area CRCs and all seven nonflash UFW members. Compared the new decoded image with exact saved FM857 plaintext:

- **162,750 differing bytes within the new application**, exactly **eight** more in two required JLFS checksum/header words.
- **ZERO differences outside those allowed ranges**, including saved sound bank `0x5A000..0x93000`, VM and song journal, seven original nonflash UFW members, original first `0x4000` bytes and the original **84-byte occupied executable suffix**, SHA-256 `4b5166961d4f26027d6f0b9a16c64110f2c16b62e063a4139b587624dea42453`.
- New app remains 84 bytes **below** original FM857's occupied code boundary, with no additional static RAM.

B332 review bundle `B332_B331_J0HX_FM858_SAVED_WRAPPER_REVIEW_ONLY.zip`, 529,365B, SHA-256 **`a75d2988e804da75cadcef88e51161c2a003b162e1d399a604ec8c23c28df368`**, contains strict DO_NOT_FLASH README, independent audit receipt and the review-only firmware FWSC. GitHub reproducer `scripts/beta332_j0hx_fm858_saved_wrapper_review.py` uses the established repository `beta315.package` and `beta327.generate` positive-control codecs; public macOS/Linux CI checks source and intentionally skips absent private owner archives.

## What B332 does **not** establish

- The owner confirmed M-Flasher cannot enter ROM download mode from bespoke FM857. No **physical** 1MiB NOR readback exists. The above preservation proof is for the saved FWSC, **not current live NOR**, user firmware VM, live project journal, calibration or recovery after an interrupted upgrade.
- Two previously verified FM857 Complete Project files do preserve user songs, A/B/C, DX7/Bass and drum audio at the logical backup level. **Factory NV, bootloader, project-journal layout and live whole-flash restore remain unverified.**
- J0HX would show raw **CPU0 wait INSIDE CPU1 join()**, not total CPU1 job time from submit to ACK, not postjoin Sample C MIX and not calibrated microseconds.
- Hardware join wait, CPU1 WCET, real Sample C/glitch performance and adaptive second FM voice are unmeasured/disabled. Emulator parity is not a realtime speed or crackle guarantee.
- **NO FLASH APPROVAL OR USER CONSENT IS IMPLIED.** Do not place B332 in M-UPGRADE or M-Flasher. The installed FM857, Web Companion 0.3.35, two Complete Projects and original fallback remain unchanged.

**Next recommended work:** prepare the hardware trial worksheet and any necessary independent USB/Companion FM858 preflight **offline**. A physical firmware trial may proceed only after a separate explicit owner decision acknowledging the missing full-NOR backup/restore risk and matching the exact immutable candidate hash. CPU symbiosis remains the goal: measure `J0HX` alongside `OPS/MIX/TOT/LATE/FLIP` with Sample C muted and active under matched playback windows before considering adaptive CPU0 work.
