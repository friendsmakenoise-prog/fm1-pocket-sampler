# B314 owner ZIP independent review — filter include staging STOP

**Owner-uploaded file:** `B314_OWNER_VISIBLE_TIMER_NATIVE_EMULATOR_REVIEW_ONLY.zip`  
**SHA-256:** `d2c748ff8c4f0259d69cd28bd930ccacb2dd0135ded7f31088810c39dec863b5`  
**Disposition:** **INCOMPLETE — ACCEPT AUTO DISPLAY LINK ONLY; FAIL CLOSED FOR FILTER/EMULATOR.** No firmware, no physical trial approval.

## Exact evidence

- **17 unique ZIP members**, CRC test clean; `receipt.json` has `guards_pass=false`, `emulator_cases_passed=0`, `native_overlay_compiled=false` (entire pair not yet linked), `firmware_generated=false`, `flash_approved=false`, `device_access=false`.
- First four JieLi tool invocations in `native_build.log` completed: compile `b265_live.c`, compile `runtime.c`, link `B314_AUTO_READOUT_REVIEW_ONLY.elf`, and objdump symbol extraction. The actual native AUTO readout **compiled and linked**.
- Failure in fifth tool invocation, compiling untouched `b271_fast.c`: `b271_fast.h:3:10: fatal error: 'b237_filter.h' file not found`. No `fast_overlay.o`, filter ELF, rebased native application, nine-hook audit or emulator evidence was generated.
- The error is in B314's temporary staged source dependency list, **not** new filter code: accepted B313 and B307 archives both already contain byte-identical `b237_filter.h` and its transitive `b237_coeff.h`. They were inadvertently omitted from B314's include staging.
- Independent archive hashes for the unchanged headers:
  - `b237_filter.h` SHA-256 `d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c` (1,072 B).
  - `b237_coeff.h` SHA-256 `fad826ded3f29607ee8ce16ab99b11fb9297f3a6e084871d205ffd0fd9a721a0` (4,375 B).
- Independent replay: extracted the exact four B313 source files `b271_fast.c`, `b271_fast.h`, `b237_filter.h`, `b237_coeff.h` into a temporary directory. Host `cc -std=c11 -Os -Wall -Wextra -Werror -I TMP -c b271_fast.c` **compiled with exit 0** and no warnings.
- No CPU1 mailbox, transport link, audio DSP or installed FM857 firmware was modified. The B314 receipt STOP must not be promoted to a successful nine-case acceptance.

## Correction committed

B314 now copies both filter dependencies **from the pinned owner B313 ZIP** into its own native staging directory. It refuses SHA mismatch against original B307/B313 headers and verifies both staged files are byte-identical to owner evidence. There is no unpinned fallback to the repository's ambient `project/b237_filter.h`.

New regression checks assert the exact native include/transitive closure, and when the pinned owner B313 ZIP is present, compile the exact four-file filter fixture **before** running the expensive JieLi overlay build. The existing Mac/Linux source CI stays source-only; no claim of native/emulator PASS before Mac receipt.

## Next gate

Rerun only the consolidated corrected B314 script on the existing branch. Require a new owner ZIP with `native_overlay_compiled=true`, `guards_pass=true`, `emulator_cases_passed=9`, original B313 CPU0/CPU1 parent byte-identical, 64-byte CPU1 mailbox and 20-byte link unchanged, protected bank margin and strict nine audio/voice/drum/gain/state hash parity. Preserve FM857/Companion, no flashing.
