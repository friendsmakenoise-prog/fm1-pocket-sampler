# B290 — CPU0 FM / CPU1 drums with FM855 automatic-core and fast-filter rebase

**18 December 2026 — SOURCE STAGED, NATIVE MAC EXECUTION PENDING.** Review only; no FWSC, no hardware communication, no approval to flash.

## Independently accepted B289 owner evidence

Uploaded `B289_CPU0_FM_CPU1_DRUM_EMULATOR_EVIDENCE_REVIEW_ONLY.zip`: SHA-256 `89284942c2187eaea01e3fd5eaebc3f6f6bf22abb2779340df9c72a1b5ed94e6`. ZIP CRC passes, 13 unique members, and the checksums of all nine raw emulator logs match the receipt.

**PASS 9/9:**
- 4-drums serial vs CPU1, 16-drums serial vs CPU1,
- 4- and 16-drum synthetic-retrigger serial vs CPU1,
- deliberate first-worker output digest corruption with safe retirement.

All four parallel workload tests show four `b251_compute` hits and four `b275_worker` hits on CPU1, four snapshots on CPU0, `seq=ack=joins=4`, no fatal audio faults and no first-error latch. Each parallel result exactly matches its serial counterpart in 256-frame stereo audio checksum, seven FM/Bass voice state, 16 drum voice state, drum gain state and 512 nonzero words. The deliberate corruption records `first_failure=6` (WORK/DIGEST), executes the diagnostic on CPU0, retires CPU1 safely and produces the same serial reference output/state hash.

This is **bounded emulator audio/state correctness**, not a calibrated physical deadline, STOP/idle lifecycle, flash journal recovery, SONG restore or hardware SAVE/reset fix.

## Exact parent and old-overlay pins

- B288 reviewed native ZIP SHA-256: `2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37`.
- B288 ELF SHA-256: `c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5`.
- B288 reconstructed program SHA-256: `88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e`; **182,232 bytes**.
- B285 exact auto-core and resonant-filter native source ZIP SHA-256: `6b7441ad14192aee239932a795524a4ca3a43d2967a2c5c19964a21ce85b48f2`. Includes B283 R1 WORK/FLASH diagnostic.
- 53 B285 source-symbol aliases have been independently checked against the actual B288 symbol table: **53/53 unique native symbol targets found**.
- Actual B288 free static SRAM: **5,876 B**, with 2,804 B above mandatory 3,072 B reserve. CPU1 batch 256 B; stack 3,072 B.

## Nine newly pinned native B288 CALL sites

These were independently traced by comparing the B284 native disassembly against B288 and checking both the **original four-byte machine instruction** and the **exact disassembly label** on the native B288 file, not by guessing offsets.

| Role | B288 hook address | Original call |
|---|---|---|
| Auto-core prepare | `0x0201cdc4` | `show_normal` |
| Auto-core poll | `0x0201b004` | `bb_audio_service` |
| Flash-guard retire | `0x0201ea60` | `b251_quiet` |
| Audio stop quiet | `0x02000ce4` | `b251_quiet` |
| Four CPU status footer calls | `0x0200b776`, `0x0200b78c`, `0x0200b7a2`, `0x0200b7b6` | `bb903_text` |
| Resonant filter | `0x02001988` | `b237_run` |

Older B276/B285 hook addresses are invalid on the B288 native parent.

## What the B290 runner does

Reads exact B288 and B285 zip fixtures; independently recomputes the B288 authentic native load image from its ELF; verifies all nine original CALL instructions and 53 aliases; then runs the B288 five-mode handoff host regression, B271 fast-filter audio/state regression and B265 R1 diagnostic host syntax check.

It recompiles the B285 automatic-core and fast-filter sources against **B288 headers/ABI**, links their XIP overlays using JieLi pi32v2 native compiler, checks no new RAM/forbidden sections, appends both code overlays and patches **only** the nine allowed original native call instructions. It measures the resulting application-to-bank gap and maintains the B288 5,876 B RAM requirement. It returns a **REVIEW-ONLY binary and source/ELF evidence**; it does not rebuild a .fwsc, install firmware, or access the user’s sounds.

A B290 PASS would mean native source and hook/link geometry passes; **not** that physical performance, SAVE/PLAY reset or CPU1 timing is fixed.

## Mac commands

From a clean worktree:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b290-drum-only-fm855-overlay-native-review
    python3 -m unittest discover -s tests -p 'test_beta290*.py' -q
    python3 scripts/beta290_drum_only_fm855_overlay_native_review.py --preflight-only
    python3 scripts/beta290_drum_only_fm855_overlay_native_review.py

If the branch already exists locally, switch to `feature/b290-drum-only-fm855-overlay-native-review` and pull `--ff-only` instead. Do not discard unrelated local edits. Both prior archives should be available in their original unique build folders (B288_DRUM_ONLY_NATIVE_*/ and B276_FM854_DRUM_*/) or in Downloads; they are located by **exact SHA**, not by name alone.

The Mac requires the pinned JieLi Docker toolchain already used for B288 and B285. On PASS or STOP, find the `UPLOAD:` line pointing to:

    B290_DRUM_ONLY_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY.zip

Upload this ZIP for independent review, including if it reports STOP. Do not flash or install a file from it.

## Remaining gates before any physical test

1. Validate the actual B290 native result and inspect overlay disassembly, 9/9 call changes, RAM and bank gap.
2. Emulator with **the full B290 auto-core/filter image** under matching modes, plus prolonged silent STOP/idle workloads, worker timeout/fallback and flash-quiet lifecycle transitions. B289 tests only the B288 native base, not the new complete rebase.
3. Independently verify firmware wrapper layout and protected boot/flash/journal/bank bytes, exact FM854 rollback image and complete project/sound backups.
4. Physical benchmark design comparing matched Overloaded project audio timing and the intermittent STOP/SAVE/PLAY reset. Confirm worker deadlines and observed first failure.
5. Only a new, exact-hash candidate with explicit owner approval may be installed. The previous approval applied solely to original FM855.

No loss of six FM voices, Bass, A/B/C samples, 16 drums, filters, FX, DX7 banks, or Companion restore compatibility is authorised.
