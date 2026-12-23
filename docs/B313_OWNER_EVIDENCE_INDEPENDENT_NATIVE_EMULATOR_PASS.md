# B313 independently verified owner native/emulator acceptance — 23 December 2026

**Disposition: PASS — full pre-hardware native ABI, source/integrity and dual-core emulator acceptance. REVIEW ONLY. NO FWSC, no hardware timing calibration, no flashing.**

**Owner archive:** `B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip`  
**Full ZIP SHA-256:** `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`

## Independent evidence from the owner-uploaded archive

- ZIP is CRC-clean: **40 distinct safe members**; contains the **actual native PI32v2 ELF**, rebased application, two rebased overlay ELFs, complete linker map/symbols/disassembly, host harness, executable emulator sub-ZIP, matched hashes and an explicit receipt. **No FWSC**.
- **Recompiled from extracted C**, independently of the owner Mac logs: `cc -std=c11 -Wall -Wextra -Werror -O2 -fsanitize=undefined -fno-sanitize-recover=all` and a second separate `-O0 -g` build. Both compiled with exit 0, executed with exit 0 and printed **PASS B313 57 ABI-safe timed host handoff cases**. This verifies host sequencing, fail-closed predicate, digest/fault and watchdog model, *not* physical time.
- Parsed native ELF symbols/disassembly and independently verified:
  - `b228_mb = 0x01c1db40`, 64-byte aligned (two 64-byte mailbox lines untouched).
  - `b228_stack = 0x01c1dbc0`, `b228_stack_top = b251_batch = 0x01c1e7c0` (3072-byte original CPU1 stack).
  - `link = 0x01c1e8f8`, native symbol extent exactly **0x14 = 20 bytes**.
  - `_bss_end = 0x01c1e920`; **5,856 B** static free RAM. Original `_bss_end = 0x01c1e90c`: exactly five 4-byte isolated diagnostic variables appended.
  - Those five observer scalars have actual PI32v2 addresses **0x01c1e90c through 0x01c1e91c**, all after the original link; are compiled into the final `.bss` as intended by the updated linker.
- Recomputed SHA-256 for the enclosed native ELF **`78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6`**, review-only rebased program **`8e472bba7bf63a61188e911f00bcf16cadcd4992c1667d0faadc21a6b95367eb`** (185,276 bytes), and inner emulator receipt ZIP **`b53543ddf42adaf7af33b1d0d13d76389fa872237d86afbf108ff17135376752`**. All agree with owner receipt.
- **Independently decoded all nine native CALL relinks** against the raw parent/app bytes. Each prior instruction matches its recorded original bytes; each patched instruction matches its recorded bytes **and a freshly computed PI32v2 relative CALL to the expected destination**. There are no changes in the original 182,360-byte parent outside these nine 4-byte call-site windows. Both AUTO and filter rebases are present; protected flash sound-bank separation remains **166,692 bytes** (well above the 4,096-byte structural threshold).
- The embedded emulator ZIP contains **nine named cases**, all `case_pass=true`: serial and parallel 4- and 16-drum loads, retriggers, and a parallel digest-fault path; the fault case retains expected `first_failure=6`. All nine cases' five computed audio/voice/drum/gain/nonzero fields independently agree with the included matched-hash table. The actual runner says these also match the B308 reference. **The external B308 reference archive was not included in this upload**; source-B308 cross-archive equality was asserted by the pinned runner, not independently recomputed from two input archives in this inspection.
- Source fixes used for this owner run preserve exact B307 five-field ABI, refuse stale CPU1 status and are **fail-closed: next voice WCET=0, join reserve=0**. There is no adaptive two-voice activation yet.
- Native compiler produced 12 warnings, predominantly historic unused variables, braces and internal static `fm1_fault` declaration. No build errors. These warnings should be classified relative to accepted B307 before any physical firmware release; successful ELF linking does not make an unimplemented crash handler harmless.

## Exact boundary: what B313 does NOT establish

- **No real FM-1 TIMER peak or worst-case FM voice duration has been observed.** The counters `b313_peak_voice_ticks`, `b313_last_voice_ticks`, `b313_voice_count`, `b313_probe_count` are private native BSS variables with **no device screen readout, USB export or safe user-visible diagnostic transport**. An unmodified B313 firmware trial would not provide the owner observable timing values. B314 must add an independently tested, low-overhead and read-only readout before hardware diagnostic packaging.
- No real-time DMA/IRQ worst-case bound, idle vs busy readiness timing calibration or cost of the observer itself; the emulator is not a calibrated physical TIMER.
- No actual FM857 clipping/crackling improvement shown: severe combined Sample C + existing loaded project distortion remains an open amplitude-versus-CPU deadline question.
- No flashable firmware: **`firmware_generated=false`, `flash_approved=false`**. Review-only binaries are not suitable for M-UPGRADE.
- No independent physical protected-NOR, bank, journal, save/restore and rollback proof for a new image.

## Next engineering step — B314 offline hardware diagnostic readiness

1. Design **read-only, owner-visible TIMER telemetry** with a bounded snapshot cadence and no audio-callback text/display writes. Verify its intended display coordinates/current performance UI and preserve prior `FMUS/TOT/LATE/FLIP` metrics, remaining filters and transport.
2. Audit and native-compile the telemetry path. Confirm original mailbox 64-byte alignment, full 20-byte link ABI, original stack/batch, SRAM reserve, nine call patches, filter/AUTO overlay relocation, no new writes or USB opcodes and measured (emulator/instruction-count only) observer overhead.
3. Replay the accepted **9-case actual dual-core emulator** including strict fault/digest paths with the new telemetry. Preserve same audio/state hashes.
4. Only after **B314 offline preflight** prepare a *distinct* exact-identity candidate firmware with independent FWSC/UFW, CRC, PRCT/VM/journal, bank/sound and rollback checks. **Owner approval before any hardware flashing.**
5. On FM857 and later approved diagnostic firmware compare the identical loaded project with Sample C muted/unmuted and low/original mix levels. Record audible distortion, FMUS, TOT, LATE, FLIP, filter and observable native TIMER peak; distinguish digital summed-level clipping from DSP deadline pressure rather than prematurely attributing everything to CPU.

**Status: B313 offline engineering gate complete. Installed FM857 remains untouched; Companion Web 0.3.35 remains on the existing port-8765 server.**
