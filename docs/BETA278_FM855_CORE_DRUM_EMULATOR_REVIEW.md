# B278 FM855 CPU1 drum emulator verification (no flash)

Runs an exact FM855 candidate application in the FM1 two-core emulator using the validated B253 emulator-only injection harness with the actual B275 native linked symbols. On CPU0, invokes the real 256-frame render. On CPU1, exercises the real B275 extended worker and transport with 4 and 16 active drum voice slots.

Required installed dependencies: the existing pinned JieLi Docker native compiler and repo emulator downloader (`scripts/beta245_emulator_review.py`). The existing B253 test-only source and overlay runtime are SHA-pinned. The B277 FM855 review candidate and exact B275 linked native ELF are enclosed, SHA pinned; no firmware is generated.

Runs serial_4 vs parallel_4, serial_16 vs parallel_16. It requires matching final stereo audio hash, FM voice-state hash, drum voice-state hash, gain-state hash, nonzero count, and successful CPU1 worker execution **four times** with 4 validated joins, before marking PASS. An emulator timeout is a STOP, not a pass; the script archives stdout/logs even if a native build fails. Each mode may require substantial processor-emulator execution time.

This test is an architecture gate and cannot prove absolute hardware timing or flash safety. The FM854 to FM855 application is a source rebuild, not byte-exact FM854. Filter persistence and post-export PLAY crash remain unfixed. Do not flash the FM855 review candidate until a separate owner-approved hardware trial.


## R1 runner correction
- Rename the case-specific local `fixture` to `emulated_image` to prevent Python from treating `fixture()` as a local variable before assignment.
- Preserve `python_exception.log` and a STOP receipt on unforeseen Python errors, rather than leaving the user without an uploadable diagnostic archive.
- Enclosed SHA-pinned FM855 candidate and B275 ELF have NOT changed; R1 is an emulator runner-only correction.
- No firmware generated. Do not flash the B277 candidate until reviewed and explicitly approved.


## R2: Prevent emulator breakpoint starvation

The first uploaded R1 evidence recorded a completed serial 4-drum render
(phase=5, 512 nonzero output words, valid checksums, no audio fault).
The emulator recorded its maximum of 64 breakpoint events during original
boot/flash quiescence in `b228_hold` and `b251_quiet`. Consequently the
checks for `bb_fm_render` and CPU1 had no entries, and the runner STOPped
at `serial_4`. This was **missing test instrumentation**, not evidence of
a native CPU1 fault.

R2 records only these six events: emulator-only `b253_run`, actual
`bb_fm_render`, `b251_compute`, `b275_worker`, `b275_snapshot`, and
`b250_audio_fault`. It deliberately excludes high-frequency idle and boot
functions and the infinite end-of-case loop. R2 refuses to pass if the
64-event trace limit is reached, and still requires four distinct worker
hits on CPU1 and exact serial/parallel output and drum state hashes.

No target code, source headers, firmware image, memory map, fixture hashes,
review-only status, or 4/16 voice test scenarios changed. The review
package is not flashable.

## R3 — serial 16-voice worker-canary correction (2026-12-17)

B278 R2 emulator evidence: serial_4 and parallel_4 PASS with identical audio (0x35584401), FM state (0x3494d345), drum state (0x3be7bac9), and gain state (0x794e6df5); parallel_4 dispatches four jobs to CPU1 with four ACKs/joins, four b275_worker CPU1 breakpoints, and zero audio faults. serial_16 completed with audio hash 0xd9902351 and drum-state hash 0x5ca63995 but failed the canary test (Q[15]=0), because test mode 5 deliberately skips b251_start_review and therefore never initialises the CPU1 canary stack. R3 changes **only the emulator-only source generator** to skip that canary test in mode 5 while requiring it in parallel modes 1 and 6. Original firmware binaries, ELF, linker code, workload and all verification requirements are unchanged. Full parallel_16 result awaits native emulator rerun. DO NOT FLASH FM855.
