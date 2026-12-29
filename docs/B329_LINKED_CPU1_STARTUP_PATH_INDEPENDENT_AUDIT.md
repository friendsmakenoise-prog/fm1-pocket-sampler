# B329 — full linked CPU1 startup and recovery-path audit

**29 December 2026. PASS: actual accepted B326/B327 linked program contains a guarded CPU1 startup route.** No hardware interaction, flash approval, new binary or bootloader change.

## Critical source-visibility correction

An initial inspection of the original `B313/main_b300.c` and `B313/b251_transport.c` identified `b251_start_review()` as a review-only function and found **no direct main-source caller**. That is true but **insufficient**: the completed B326 native application links a separate AUTO overlay at the original program's approved CALL-site redirects. B329 independently checked the actual signed/shasum-pinned B313, B326, and B327 owner ZIP evidence, not just source comments.

The accepted `B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip` is SHA-256 `327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec`. Original accepted B313 is `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`; accepted B327 wrapper is `25025e16e7b4224ca9cc8a6bea5cb4fe735d28b316d5b00360f96fc8aced7f1c`.

## Authenticated actual machine-code lifecycle

The B326 application's real JieLi PI32v2 ELF32 `.text` is 2,540 bytes, embedded byte-for-byte into its 185,128-byte final review APP. The underlying B323 CPU0/CPU1 native parent is unchanged at 182,360 bytes; mailbox, stack, 20-byte link and 5,856-byte free RAM baseline are unchanged.

The following four key **real** application CALLs are present in the native APP and independently recalculated using `(destination-pc-4)/2`:

| Application CALL at PC | Original target | Replacement |
| --- | --- | --- |
| `0x0201CDB4` | `show_normal` | `b265_prepare` at `0x0202C978` |
| `0x0201AFF4` | `bb_audio_service` | `b265_poll` at `0x0202D004` |
| `0x0201EAE2` | `b251_quiet` | `b265_flash_quiet` at `0x0202CA7C` |
| `0x02000CEA` | `b251_quiet` | `b265_audio_quiet` at `0x0202CAB2` |

**Even more conclusively:** ELF symbol `launch()` is at `0x0202CC72` (860 bytes). Its exact generated 4-byte PI32v2 `CALL` at **`0x0202CF7A`** is **`BF EA D2 8B`**, independently decoded to `b251_start_review()` at **`0x0201E722`**. The audit found **exactly one** such call inside `launch()`. It is not merely an unreferenced C declaration or kept-alive function. Other original hooks still preserve two direct FMUS display calls and one relocated filter call; the nine-case emulator/45 hashes were separately accepted in B326.

## What actually causes a CPU1 startup

B326's `b265_poll` runs the ordinary audio service first. Its guarded setup requires a released input and fresh Play edge or new synthesizer note through the exact `b265_action` predicate; an eligible action is accepted only if **no live flash/restore writer** and **`quiet_music()`** are true. It pauses audio, checks CPU1 held, rails and power preconditions, then calls `b251_start_review()` and checks that the original detached drum batch link is present before restarting audio. It contains no continual/background retry and no automatic cold-boot startup.

The overlay's `b265_prepare` can disable CPU1 activation for the boot when **SELECT was held during the splash**. The flash/audio quiet hooks are linked into the original worker-retirement paths, with fail-closed digest/watchdog/park behaviour retained. Thus tests of the dual-core worker must consider **whether an eligible startup action actually occurred**.

The B317/B326 overlay displays `C0HX` only when `enabled` is true. The hexadecimal value is shown only once `b313_voice_count` is nonzero: the B313 CPU0 first-voice probe only executes when a CPU1 drum job was submitted. `C0HX` is raw TIMER (not calibrated µs), not CPU1 join wait and not the complete Sample C MIX workload.

## Independent host regression evidence

The owner-download `B329_CPU1_FULL_LINKED_STARTUP_EVIDENCE_REVIEW_ONLY.zip` contains the full standalone audit script, actual unmodified `b265_policy.h`, C host harness, five Python tests, and a SHA-pinned JSON evidence receipt; it contains **no owner's samples, firmware, USB commands or bootloader payload**.

- Original owner B313/B326/B327 ZIP SHA, safe members and CRCs rechecked.
- All four critical PIC32? **JieLi PI32v2** CALL instruction encodings, source-to-linked ELF section bytes and ELF symbol values independently checked.
- **600,000 random Play/note activation-policy comparisons per compiler build** and exact retirement guard negatives: GCC/Clang, `-O0`/`-O2`, `-Wall -Wextra -Werror -fsanitize=undefined` all PASS.
- Five complete Python tests PASS, including deliberately corrupting the real AUTO `launch` machine-code call, altering the actual audio-poll redirect and bypassing the `quiet_music` guard; all three changes correctly STOP.
- ZIP SHA-256 `fa4a953285aec17e111922cfe8ff43af5792bb83a6e72760ab8822f23d51768b` (10,243 bytes). The local source tests were run against *actual accepted owner archives*, unlike public CI environments which may have none.

## Scope and next development step

A valid linked CPU1 startup route **is not evidence of physical CPU1 use on the owner's currently installed FM857**. The saved FM857 executable is a different build from the B313/B326 parent; we have not read back the physical live code or measured CPU1 ACK latency or calibrated TIMER. The owner's reported `DUAL CORE` screen is consistent with activation but not a calibrated CPU1 utilization benchmark.

**Do not flash B327 or update/install M-Flasher/m-bootloader.** Owner confirmed the bespoke firmware cannot enter M-Flasher ROM download mode; B328 full-NOR acquisition remains HOLD. The two independently consistent Complete Project backups, B319 offline recovery and exact saved FM857 rollback remain our evidence; actual full-NOR rollback is not tested.

**Next B330 review-only measurement design:** replace the *existing* first-voice TIMER observer (in one mutually exclusive diagnostic variant) with CPU0 **join-wait TIMER** recorded on the same CPU0 clock; retain the old `MIX/TOT/LATE/FLIP` counters and all musical DSP, CPU1 mailbox/stack, link and recovery guards. A separate unchanged-source control variant retains the old `C0HX`. No speculative adaptive CPU0 second voice. All native code-size, 9-case parity and executable-suffix gates remain mandatory before any separately consented hardware trial.

**Disposition:** B329 linked activation-path audit PASS, physical active-CPU1 and scheduling improvement *still unmeasured*. No owner action needed for B329.
