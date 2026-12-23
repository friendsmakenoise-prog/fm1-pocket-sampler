# B313 owner evidence: native 64-byte CPU1 mailbox alignment STOP

**Owner upload:** `B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip`  
**SHA-256:** `2cc2d656a2b2779f4c915a69be63cb2c19cf8fc4683c0a2c636864edd46ff116`  
**Date:** 2026-12-23  
**Disposition:** **PARTIAL PASS — NATIVE ELF LINKED, STRUCTURAL STOP; NOT EMULATOR/HARDWARE ACCEPTED.**

## Independent review of actual uploaded evidence

- ZIP CRC clean: **33 unique entries**, including native `B313_TIMER_PROBE_NATIVE_REVIEW_ONLY.elf`, linked symbol/section maps, RAM and text disassembly, both generated B242 includes and no FWSC.
- Independently compiled the enclosed `b313_host.c` using host `cc -std=c11 -O2 -Wall -Wextra -Werror`, once with and once without `-fsanitize=undefined -fno-sanitize-recover=all`. **Both compiled and ran 57/57** with exit status 0.
- Independently reversed the three B313 profiler additions in the enclosed `b250_render.h`. Result matches the SHA-pinned **exact B312 renderer** byte-for-byte.
- The enclosed native JieLi build log shows **two source compilations and a full ELF link**, all completed. The main compiler produced twelve warnings (unused legacy variables, an undefined-internal fm1_fault declaration and missing braces); these are **warnings not native build failures**. No native emulation was run after the structural STOP.
- ELF original **B307** symbols, independently compared with uploaded B313:
  - `b228_mb` (CPU1 mailbox) **`0x01C1DB40` → `0x01C1DB50`** (+16 bytes).
  - `b228_stack` **`0x01C1DBC0` → `0x01C1DBD0`** (+16 bytes).
  - `b251_batch` **`0x01C1E7C0` → `0x01C1E7D0`** (+16 bytes).
  - `link` **`0x01C1E8F8` → `0x01C1E918`** (+32 bytes); still 20 bytes in the candidate.
  - `_bss_end` **`0x01C1E90C` → `0x01C1E92C`** (+32 bytes).
  - Free static RAM **5876 → 5844** bytes; still greater than the 3072-byte reserve, but alignment and location invariants take precedence over RAM margin.
- The exact source `b247_protocol.h` documents two distinct **64-byte mailbox lines**, one writer per line. Baseline `0x01C1DB40` is 64-byte aligned; candidate `0x01C1DB50` is not, breaking the intended line separation. **The original fail-closed address guard was correct. Do not waive it.**

## Root cause

B313 introduced four uninitialised externally visible profiler globals that compiled as **COMMON**, allocated by the B252 linker *before* `entry.o(.bss.b251_diag)`. The diagnostic fields displaced the original mailbox by 16 bytes. The static profiler start-tick variable was allocated among later BSS fields and shifted the transport link by another 16. An ELF link PASS alone cannot prove the CPU1 mailbox layout is safe.

## Corrective source change committed to B313

All **five** diagnostic scalars are now explicitly placed in `section(".b313_diag")` with 4-byte alignment, outside `COMMON` and the legacy `.bss*` wildcard. A strictly reversible, exact-SHA-pinned amendment to the **staged** B307 linker script places `*(.b313_diag)` at the **end** of the original `.bss (NOLOAD)` section, immediately before `_bss_end`, after the original entry/mailbox/stack/link allocations.

B313 now rejects the new native ELF unless:

- `b228_mb == 0x01C1DB40` and `% 64 == 0` (both mailbox 64-byte lines intact).
- `b228_stack == b228_mb + 128 == 0x01C1DBC0`.
- `b251_batch == b228_stack + 3072 == 0x01C1E7C0`.
- `link == 0x01C1E8F8`, with **exact 20-byte** symbol extent.
- `_bss_end == 0x01C1E920` and static free SRAM equals **5856 bytes** (original 5876 minus five 4-byte diagnostic scalars).
- Each new diagnostic scalar lies **after** the 20-byte transport link and **within** `_bss_end`.
- The staged linker baseline matches original B307 SHA `1d91e46a99fcc6a9ac82f68b625064efdc310a7851530d3237c075832ac093fb`; no unpinned alternative linker accepted.

Portable source CI has tested the diagnostic section placement and host C probe, but only a **fresh JieLi-native ELF** can prove the actual target linker obeys those assertions. The nine-case emulator is still **not completed**.

## Next acceptance

Rerun the amended B313 runner on the unchanged project branch. Upload the **new** `B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip` even on STOP. Review native ELF, memory geometry, nine original hook sites, overlay relocation and 9/9 emulator parity before any firmware packaging. Maintain **FM857**, Companion Web 0.3.35 and current sound/project backups; no flash request.
