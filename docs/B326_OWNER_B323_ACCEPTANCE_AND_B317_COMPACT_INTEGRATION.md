# B326 — Owner B323 native acceptance and B317 compact C0HX integration preflight

**Evidence date:** 27 December 2026.  
**Disposition:** **PASS** independently audited B323 CPU0/CPU1 native ELF + nine-case musical parity.  
**Integration:** B326 read-only source adapter prepared; the newly combined **B323 gain + B317 C0HX** program **has NOT yet been compiled on PI32v2, timed or emulated**. No firmware generated, no physical hardware action.

## 1. Owner's actual B323 archive independently inspected

Exact owner-uploaded `B323_PI32V2_CHOP_GAIN_MATRIX_EMULATOR_REVIEW_ONLY.zip`: **3,659,803 bytes**, SHA-256 **`9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264`**, **71** unique CRC-clean members, all filenames safe. Genuine JieLi PI32v2 ELF, parent/app, source, disassembly for all four variant builds and native nine-case emulator logs were opened directly and compared independently with SHA-pinned B313 and B308 owner reference ZIPs (not just the top-level receipt).

**Source:** The selected `signed32` main C differs byte-for-byte from original B313 `main_b300.c` in exactly **one bounded A/B/C channel-gain function**; original signed 64-bit multiply/divide by 100 is replaced with signed 32-bit multiply/divide by 100. Original channel volume is `uint8_t` (≤255), and original chopped voice max sample output is 8,388,352, so max absolute multiplication result **2,139,029,760** fits signed 32-bit (`INT32_MAX=2,147,483,647`). No gain rounding, sample state, mute, filters, synth, drummer or project format changed. New actual native source SHA-256 `db30f000ce11fee34fac2079a7bc1a871f01d348735ac65085ec55315d5db476`.

**Actual target-native four-variant matrix:**

| Variant | B313 mixer `.text` bytes | B323 instruction count | Change from 328B/106 |
| --- | ---: | ---: | --- |
| signed32 | **324** | **106** | **−4 bytes / 0 instructions** |
| signed32_fast100 | 336 | 110 | +8 / +4 |
| signed32_fast100_zero | 350 | 117 | +22 / +11 |
| signed64_fast100 | 340 | 110 | +12 / +4 |

Checked each variant's **actual target ELF symbol table and original disassembly**, not self-reported matrix values. The accepted `signed32` mixer uses two native **32-bit signed divides** `r0 / r1 (s)`, replacing two original native **64/32-bit signed divides** `r1_r0 / r2 (s)`; only those exact source semantics changed. **A potentially cheaper instruction does not prove fewer hardware cycles.**

**CPU1 layout and full binary:** selected B323 native parent **182,360 bytes** (SHA-256 `06e77381ed171827afc81a6c0bc0eb59cadb8416110ab6c186a51431c594dafd`) and full auto/filter-rebased application **185,276 bytes** (SHA-256 `7815ccf3325d787b44bf7145ea52fd9e5e98a05b43ebedb882f1609c2e8fe68c`). Both total sizes match original B313; shortening one function by four bytes was absorbed by alignment, **not a four-byte whole-program saving**. Authentic 64-byte-aligned mailbox `0x01C1DB40`, 3,072B CPU1 stack `0x01C1DBC0..0x01C1E7C0`, original 20B link `0x01C1E8F8`, BSS end `0x01C1E920`, **5,856B** original free static RAM across all four variants.

Independently reencoded **all nine** original PI32v2 relative CALL destinations using `(dest-pc-4)/2`, checked all before/after instruction bytes; the original parent and linked candidate differ by **27 bytes, all within exactly the nine authorised CALL windows**. The externally linked AUTO/filter `.text` segments match their genuine ELF sections and are concatenated at the expected addresses.

**Emulator:** opened B323 inner ZIP and authenticated its **nine individual case logs by SHA-256**, then independently compared **9 × 5 = 45 audio/voice/drum/gain/nonzero values** against both accepted B313 and B308 inner emulators. All 9/9 cases PASS, no trace exhaustion or nonzero returncode. `parallel_digest_fault` retains `cases[].words.first_failure=6`, the other eight retain 0. No waveform or state drift detected in those reference workloads. The reference nine-case suite is not a calibrated heavy active-Sample-C performance workload; it does **not** demonstrate any hardware glitch improvement.

The independent machine-readable audit is `B326_B323_INDEPENDENT_NATIVE_DUAL_CORE_ACCEPTANCE.json`, SHA-256 **`ddaaf6ab1b4f6c0d4421cf95b8c9ab4e3de2fe936dbde11c1076706e32ac9df0`**, retained with the owner report.

## 2. Why B323 cannot simply be flashed / copied into B317

- The exact original accepted FM857 executable code occupies **185,180 bytes**, including a suffix that is **not necessarily all FF**. B323 full app is **185,276 bytes**—**96 bytes beyond the original occupied executable**, although it is smaller than the allocated JLFS app slot.
- The accepted B317 `FM-1_858` `C0HX` diagnostic achieves **185,128 bytes**, exactly **52 bytes smaller than original FM857 executable** by optimising and rebasing the AUTO/footer/filter overlays. The original B317 candidate was reviewed separately, including protected sectors, headers and historical rollback, but is **not flash-approved**.
- The B323 gain source changes target code by 4 bytes *inside* the CPU0 renderer and moves **12 absolute AUTO linker symbol aliases**, along with seven original native CALL-site addresses (others unchanged). Reusing original B317 `b314_nine_hooks.json` bytes or overlay absolute-address assumptions would be unsafe, even though B323 and B313 parent program lengths both equal 182,360 bytes.
- B317 preserves the last two original FMUS `bb903_text` CALLs: original B313 at `0x0200B796 / 0x0200B7AA`, now in B323 at `0x0200B792 / 0x0200B7A6`. The **semantic ordinal** matters, not the old fixed addresses.
- Integrating the 32-bit gain in the C0HX release requires **real target recompilation and rebasing**, nine exact original source CALL windows, and musical emulation. Never splice the B323 parent into the old B317 app and leave stale overlay relocations.

## 3. B326 exact source adapter prepared — source only

`scripts/beta326_gain_b317_compact_native_preflight_review.py` authenticates three **exact SHA-pinned** owner ZIPs:

| Accepted owner input | ZIP SHA-256 |
| --- | --- |
| B313 original native parent and 9-case emulator | `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32` |
| B323 selected gain native target + 9-case emulator | `9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264` |
| B317 original compact `C0HX` diagnostic/recovery reference | `ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5` |

The new integration must: preserve the exact 1-function B323 main difference, the unchanged shared SRAM/mailbox and 20-byte link; **rebase 53 original overlay linker aliases** from real B323 symbols (12 moved) without changing unrelated functions; use **unchanged B317 C0HX/HEX source and header** with `-Oz` and the approved `launch` qualifier; compile/rebase the original resonant filter and auto overlays; preserve **two direct original FMUS CALLs**, relocates the other **seven**; reject ANY changes outside the intended CALL sites; **hard stop if linked app exceeds 185,180 bytes**; and run the existing JieLi 9-case emulator against original B313 **and** signed32 B323 for all 45 musical hashes and fault code 6.

The output is only `B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip`, with candidate review APP `FM-1_994` placeholder **not a flashable FWSC**. A passing binary will remain strictly review-only pending independent project/NOR/rollback and hardware timer calibration. Source-only `--source-only` mode runs no native compiler or emulator and must never be reported as full integration acceptance.

## 4. CPU symbiosis remains a distinct parallel goal

B324/325 proved retrospective trace ordering and exact render stages: CPU1 drum coordination and join wait count towards CPU0 `OPS`, while A/B/C chop, FX and master work occur in **post-join `MIX`**. The original user Sample C playing vs muted measured **TOT +405µs, MIX +361µs, OPS +40µs**; the main new load is after the join. Consequently, even if we make CPU1 acknowledgement fast, any adaptive extra CPU0 work must reserve conservative post-join Sample C and FX time. `B324`'s source-only admission rule remains `calibration_valid=0` until true physical CPU0/CPU1/timer WCET and IRQ/memory margins can be proven; no extra adaptive voice is authorised.

**No B323 firmware flash, no original FM858 B317 flash, no Companion restart, no user sounds or presets compromised.** The original two FM857 Complete Project backups remain the recovery evidence.

## 5. One-shot owner JieLi target preflight (only if source gates pass)

This is the first step that requires the owner's Mac compiler. It **does not** flash or restart the existing FM857/Companion. Keep all three accepted B313/B323/B317 owner ZIPs in their original `hardware/ac791n/build` output folders or `~/Downloads`; the script accepts explicit `--b313-zip`, `--b323-zip`, `--b317-zip` paths if SHA-pinned originals were moved.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b326-b323-b317-compact-integration-preflight 2>/dev/null || git switch --track origin/feature/b326-b323-b317-compact-integration-preflight
git pull --ff-only origin feature/b326-b323-b317-compact-integration-preflight
python3 -m py_compile scripts/beta326_gain_b317_compact_native_preflight_review.py && python3 -m unittest discover -s tests -p 'test_beta326*.py' -q && python3 scripts/beta326_gain_b317_compact_native_preflight_review.py --source-only && python3 scripts/beta326_gain_b317_compact_native_preflight_review.py
```

Output for review (PASS or STOP): `B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip`. Upload that ZIP, **not the internal `.bin`** and not the original B317 FWSC. A successful 9/9 emulator run is **not a speed or physical crackle fix**; a separate hardware diagnostic/approval is required. If the saved FM857 executable cap is exceeded, the B326 script must STOP rather than overwrite the occupied suffix.
