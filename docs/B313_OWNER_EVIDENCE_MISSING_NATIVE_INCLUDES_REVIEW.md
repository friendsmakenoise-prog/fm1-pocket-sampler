# B313 owner archive — independent STOP review, 23 December 2026

**Owner archive:** `B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip`  
**SHA-256:** `eaffe0c774dc3fd8d202cc4dde7b92c2d2c5ed4fb47f16bf7560ed23bad3a60e`  
**Disposition:** **PARTIAL PASS / NATIVE STOP**. Never treat this as an accepted hardware firmware.

## Independently verified

- The uploaded ZIP is present, intact (`testzip() is None`), with **25 unique members**, no duplicate path; contains no FWSC, ELF or native application binary.
- Owner `receipt.json`: `guards_pass=false`, `native_compiled` unset, `firmware_generated=false`, `flash_approved=false`, `hardware_timer_calibrated=false`, `adaptive_second_voice_enabled=false`.
- The precise STOP comes from `native_review()`'s directory preflight, **before invoking the JieLi compiler**:
  `ValueError: STOP B313: native SDK/includes unavailable`.
- It was **not** an ACK failure, audio hash mismatch, nine-hook failure, or native compiler diagnostic. Those stages were **not reached**.
- Independently re-extracted `b313_host.c`, `b250_render.h`, `bboy_msfa_core.h`, `b312_probe.h`; compiled with `cc -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`. Compilation and execution both exit **0** and report **57 ABI-safe timed handoff cases PASS**.
- B313 generated a 20-byte/five-field `b250_link` in the review header, a source read-only mailbox readiness probe, and a zero-WCET/zero-reserve default that cannot permit a second pre-join FM voice. The actual target instrumentation has **not been compiled or observed**.
- This independent review makes **no claim** about native RAM, protected flash, two-core emulator parity, hardware TIMER calibration, or the audible Sample C clipping root cause.

## Why the project branch alone cannot repair the workspace

B313 expects these directories from earlier native builds/SDK setup:

1. `hardware/ac791n/.deps/sloop-fm1/firmware/hal`
2. `hardware/ac791n/.deps/sloop-fm1/firmware/src`
3. `hardware/ac791n/build/beta43_src`
4. `hardware/ac791n/project`
5. `hardware/ac791n/build/beta242_fm846_filter_characters_review/source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c`

`.deps` and `build` are untracked/generated in the GitHub tree. A `git pull` does not recreate them. `scripts/setup-hardware-beta01-macos.sh` checks out the pinned SLOOP reference `d691ba7b2d922f1a1f41a3622cffe29ce41c5506` and JieLi toolchain, but it **does not regenerate historical Beta43/Beta242 build trees**. Do not substitute unrelated or newer headers: that would invalidate the reproducible native source base.

## Runner correction

B313's generic missing-include check has been upgraded to report **each absent directory** and a precise recovery hint. First run a **directory-only diagnosis** to distinguish a missing pinned SDK from a lost historical generated source workspace. Do not re-run the costly native/emulator build until required exact paths exist.

Once the original dependencies are verified and restored, re-run the consolidated B313 source/native/emulator command. The expected archive is a **new** B313 review ZIP; repeat independent audit only when `guards_pass=true`, `native_compiled=true`, and `emulator_cases_passed=9`.

**FM857 stays installed; Companion Web 0.3.35 stays on the existing server.**
