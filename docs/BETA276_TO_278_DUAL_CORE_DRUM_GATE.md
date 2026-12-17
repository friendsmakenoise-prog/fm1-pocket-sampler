# B276–B278 dual-core drum integration audit (2026-12-17)

## B276 — native link: PASS, not hardware ready

Uploaded `B276_FM854_DUAL_CORE_DRUM_NATIVE_REVIEW_ONLY.zip`, ZIP SHA-256 `c8a97d21da7581541f8bebf6d6efed04e42f5a043cdee2089455b8557ff4dff1` (CRC OK). The receipt independently verifies nine exact hook sites and their call encodings against the FM846-source B275 full native link. Eight calls rebuild the FM851 automatic CPU1 lifecycle overlay and one rebuilds the FM854 resonant fast filter. Target overlay .text sizes: 2,484 + 228 B; final application 203,620 B, SHA `3c9aa02394986a2dee449df963d5cebf0ad4c5dc36784bff192e79f6f8f08d72`. The native `b251_compute` disassembly at `0x0201e73c` calls `b275_worker` at `0x02000772` after FM private computation. The original CPU0 drum path remains available for fallback.

Memory pin: B275 compiled `_bss_end=0x01c1f29c`, leaving 3,428 bytes of static SRAM, 356 B above the required 3,072 B reserve. B265 overlay state variables resolve to the original, already allocated `b251_transport.c` static variables (e.g., `enabled=0x01c1f254`, `failed=0x01c1f250`), **not free RAM**; no overlay .data/.bss growth. Host regression results: 1,280,000 exact drum-frame comparisons / 20,000 randomized blocks / 2,858 simulated quiet fallbacks and 1,032,192 exact resonant kernel comparisons.

## B277 — assembled offline FM855 REVIEW-ONLY package, not approved to flash

Candidate `FM855_B277_DUAL_CORE_DRUM_REVIEW_ONLY_DO_NOT_FLASH.fwsc` SHA-256 `1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e`, 699,956 bytes. It is a **B275 FM846 full source recompilation** with B265/B271 overlay symbols rebased, **not** a byte-exact FM854 base. The two placeholder identity literals were changed to FM-1_855 and the outer firmware identity was updated to match. The StageAZ UFW/JLFS decoder confirms protected flash geometry, valid CRCs, unchanged boot/preflash bytes, unchanged bank 0x5a000 onward and cfg_tool.bin, seven unchanged non-flash UFW payloads and descriptors, and exactly nine call-hook changes inside original B275 application bytes. Bank gap is 148,348 B. Exact rollback: `FM854_Beta272_RESONANT_FAST.fwsc`, SHA `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`.

**DO NOT FLASH B277 YET.** The draft FM855 image has not run the two-core emulator or physical timing/stack/audio tests; the nominal 1ms worker and 5ms half cutoffs remain provisional. Filter persistence is not included; post-export PLAY reset remains deferred.

## B278 — next gate: native emulator

An offline Mac-only emulator review patch `B278_FM855_Core_Drum_Emulator_Patch.zip` uses the SHA-pinned B277 candidate, B275 native ELF and repo's B253 emulator-only lifecycle source/runtime to test four scenarios: serial/parallel with 4 active drum slots, and serial/parallel with 16. Must match 256-frame stereo output hash, FM voices hash, all 16 drum voice states and gain hash; require four CPU1 worker calls and four validated joins for each parallel case, rather than silently passing on CPU0 fallback. It inserts an emulator-only boot hook and never produces firmware. Emulator cycle timing is not calibrated to FM-1 physical hardware; success would justify **consideration**, not proof, of a specifically owner-approved flash trial. No emulator results yet.

Development priority remains actual CPU1 drum offload and musical capacity. Filter-character persistence next usable firmware, post-export PLAY crash on future-fixes list. No claims of performance improvement yet.

## B278 R1 emulator STOP and R2 correction (2026-12-17)

The uploaded `B278_FM855_CORE_DRUM_EMULATOR_EVIDENCE.zip` has valid ZIP CRC, native compile/link and emulator version 0.6.0. It STOPped on the first `serial_4` scenario because its raw trace filled the **global 64-breakpoint event limit** before entering the emulator-only overlay: 32 hits on `b228_hold`, 31 on `b251_quiet`, one on `fm1_cstart`. Therefore the expected `bb_fm_render` breakpoint was absent, though the test report reached `phase=5`, gave 512 nonzero output words, valid audio and drum-state hashes, canary intact, no audio fault, and the final PC sat in the intentional `b253_done` spin. This is a trace-instrumentation failure, **not CPU1 proof or a confirmed firmware crash**. No parallel scenario was executed.

The corrected `B278_FM855_Core_Drum_Emulator_Patch_R2.zip` limits traces to `b253_run`, `bb_fm_render`, `b251_compute`, `b275_worker`, `b275_snapshot`, and `b250_audio_fault`. It explicitly rejects a full 64-event trace. The ZIP and runner Python syntax were checked, and both embedded B275 native and B277 firmware review binaries are byte-identical to R1; no target code or firmware changed. **R2 emulator execution pending on Mac; DO NOT FLASH FM855.**

## B278 R2 emulator evidence and R3 fix (2026-12-17)

Uploaded `B278_FM855_CORE_DRUM_EMULATOR_EVIDENCE.zip`: ZIP CRC PASS, three cases captured. `serial_4` PASS with stereo output checksum 0x35584401, FM state 0x3494d345, drum state 0x3be7bac9 and gain state 0x794e6df5. `parallel_4` PASS with **the same four checksums**, `seq=ack=joins=4`, `b251_compute` and `b275_worker` each hit four times on **CPU1**, `b275_snapshot` four times on CPU0, worker stack canary PASS, no audio fault. This verifies real emulated CPU1 drum execution (not physical timing).

`serial_16` emitted 512 nonzero output words and reached completed phase 5 with audio checksum 0xd9902351, drum state 0x5ca63995, no audio fault, but `canary=0` and case_pass=false. The underlying B253 emulator-only harness unconditionally tests CPU1 worker stack canaries for any nonzero case; B278 serial_16 uses case 5 without calling `b251_start_review()`, so the stack is intentionally never initialised. This is **harness error**, not proof of drum hardware memory overflow. No `parallel_16` run happened.

The generated `B278_FM855_Core_Drum_Emulator_Patch_R3.zip` changes only the emulator-overlay source generator: guard canary check with `b253_case && b253_case != 5u`, preserving the canary in active CPU1 cases 1 and 6. Full source anchor match, Python compile, archive CRC, nested ZIP CRC, and byte-for-byte identity of original B275 native and B277 FM855 candidate all verified. **R3 emulator execution pending on Mac. FM855 remains REVIEW ONLY, DO NOT FLASH**. The physical 1ms job budget and worst-case 16-drum scheduling are not yet proven.
