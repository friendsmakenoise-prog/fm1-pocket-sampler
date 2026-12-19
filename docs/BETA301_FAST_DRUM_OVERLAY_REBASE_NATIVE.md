# B301 — Restore native filter ABI and rebase B300 fast-drums FM855 overlays

**19 December 2026; review only; no FWSC or flash.**

## B300 accepted host/native evidence

User B300 ZIP SHA-256: 87de65b471487dcf7ea5e1b2b3abb1e04518ebeacfefe1a8d611fca39fbdd22f. Native ELF SHA: 2c0cc294d5f5927f56184d1a2410a531584b86be5b0c5e6cba835ce58d5b202a. Main source SHA: 87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98. ZIP CRC, native receipt, ELF/source/host hash, 1,280,000 bit-exact drum samples, 20,000 randomized frames and 2,858 forced fallback blocks all PASS. Static RAM still 5,876B free (2,804B above reserve) and CPU1 batch still 256B. **No hardware timing claim.**

## Critical compiler filter input discrepancy

B300 used a different filter header than the original B288 accepted image. The pinned B288 header SHA-256 d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c DECLARES external b237_run. The repository hardware/ac791n/project/b237_filter.h instead defines a different inline b237_run. The B300 runner did not copy the exact B288 header into its source build folder; as a result, its native compiler inlined the DIFFERENT filter function, changing the filter behavior and eliminating B290's required original b237_run CALL instruction. The earlier numerical equivalence test exercised the sample renderer, not the full filter. **This was caught before a new firmware was packaged. Do not flash the B300 ELF.**

B301 restores the EXACT B288 filter and coefficient headers into the B300 source build directory, recompiles only the optimized main, and relinks the original B288 remaining objects. This should recreate the original external b237_run CALL and preserve filter character and resonant-fast overlay ABI. No new filter formula, no feature cut and no bypass.

## Nine real overlay hooks, not stale addresses

B301 re-discovers the original native CALLs by source/assembly semantics: fm1_cstart to show_normal, the specific audio_service call after csync/sti and before a TIMER read, flash guard to b251_quiet, audio stop to b251_quiet, the four FM text rows at x=75/114/144/185 and y=220, and the original b237_run call inside bb76_insert_bus. It requires exactly nine different positions, authentic call encoding and no unapproved original-byte change. The B301 host unit test reconstructs the exact previous B288/B290 hooks and rejects B300's missing filter hook. B265 automatic-core/WORK/FLASH and B271 fast-filter are linked anew against native B301 symbol addresses. The whole app remains REVIEW ONLY until native/emulator/packaged evidence and owner consent.

## Run on Mac

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch feature/b301-fast-drum-overlay-rebase-native 2>/dev/null || \
    git switch --track origin/feature/b301-fast-drum-overlay-rebase-native
    git pull --ff-only origin feature/b301-fast-drum-overlay-rebase-native
    python3 -m py_compile scripts/beta301_fast_drum_fm855_overlay_native_review.py
    python3 -m unittest discover -s tests -p 'test_beta301*.py' -q
    python3 scripts/beta301_fast_drum_fm855_overlay_native_review.py --preflight-only
    python3 scripts/beta301_fast_drum_fm855_overlay_native_review.py

Keep the previous untracked scripts/b276/ fixtures and all backups. STOP results must not be overridden; the output ZIP contains the receipt and traceback. The full build should yield:

    B301_FAST_DRUM_FM855_OVERLAY_NATIVE_REVIEW_ONLY.zip

Upload whether PASS or STOP. This does not emit FWSC firmware or modify your FM-1.

After verified B301 PASS, replay meaningful B291/B292 CPU0+CPU1 and flash-quiet emulator tests on this actual image. Then a separate exact FM857 package may be prepared with all current sound/bank protections and Companion identity checks. No claim that hardware crackling is resolved until repeatable matched-pad physical TOT/LATE/FLIP tests demonstrate it.
