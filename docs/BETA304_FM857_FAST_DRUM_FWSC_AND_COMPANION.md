# B304 — FM857 fast-drum candidate packaging and Companion 0.3.34

19 December 2026. OFFLINE REVIEW-ONLY. DO NOT FLASH UNTIL INDEPENDENT AUDIT, BACKUP AND EXPLICIT OWNER APPROVAL OF ONE EXACT SHA.

## B303 owner evidence confirmed

Exact owner B303 ZIP SHA-256 b5b79df151cd9bd3433e5abd3e427a04473aab0e0a2a2776b8f76422a6a2ae24 (15,734 B, seven unique members, CRC PASS). All three SHA-pinned case logs and 32-word SRAM dumps independently verified. Serial quiet 32 blocks passed with 0 worker jobs; CPU1 quiet 32 blocks passed 128 seq=ack=join with no first fault and eventual worker retirement; CPU1 flash-quiet case passed 128 worker jobs and one explicit successful post-entry flash-quiet, reason 2 before audio stop. No fatal audio fault. Normal startup flash quiet calls are distinguished from the test-specific one. Emulator evidence does NOT establish real 5.8ms DMA deadlines, device storage, project SAVE/PLAY, or physical speedup.

## New hardware filter observation

The owner measured the same busy project around TOT 5,600us in Legacy and **5,900+us when the desired non-Legacy filter was selected**, consistent with at least roughly +300us peak expense under those conditions. Nominal 256-frame/44.1kHz period is approximately 5,805us, so selected filter alone can consume ~95us beyond the deadline. Independent maxima are not a strict paired per-frame cost, and no CPU-cycle profile of each filter algorithm is yet available.

The filter path in B301 remains the approved original FM854/B271 resonant fixed-point kernel with three signed 64bit multiplies per output bus sample and full filter-state equivalence. It is processed per bus, not per drum pad. The B300 32bit change specifically targets only the TWO drum renderer paths, not the filter. Thus FM857 is an isolated drum optimization/hardware comparison candidate and **is not claimed to eliminate non-Legacy filter crackling**. Keep the filter character; any future optimization requires independent bit-identical filter output/state and genuine target timer savings, not a forced Legacy downgrade.

## What B304 constructs

B304 scripts/beta304_fm857_fast_drum_fwsc_candidate_review.py reads exact B301 integrated app (185180 B, SHA-256 1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece), exact B303 three-case log proof and the B294-authenticated FM854 rollback (SHA-256 6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf). It strictly rechecks source ZIP hashes and nine native hook/auto/filter status.

All B301 payload code is retained; only the TWO FM-1_994 identity placeholders become FM-1_857, with identical byte count. The code occupies 185180 B of app.bin, with original suffix intact and 166788 B separation from the first protected ROM sound bank. It rewrites only the app prefix and the two required JLFS CRC/header fields. It reconstructs the encrypted SFC/UFW FWSC wrapper, independently decodes and checks all eight UFW members and JLFS CRCs and refuses edits to factory config, sample banks, DX7 ROM, project/journal or remainder of flash.

**Important:** The FM854 firmware backup's protected sound bank is retained. This does not prove that the installed FM856's currently customised samples/project flash match the rollback, so the owner must have a complete independently verified project backup before any hardware flash.

Candidate output in B304_FM857_FAST_DRUM_FWSC_CANDIDATE_REVIEW_ONLY.zip:

- FM857_B304_FAST_DRUM_REVIEW_ONLY_DO_NOT_FLASH.fwsc — *NOT approved*.
- FM854_EXACT_ROLLBACK_DO_NOT_FLASH.fwsc — exact authenticated rollback.
- receipt.json and README_DO_NOT_FLASH.txt.

## Web Companion 0.3.34

Existing FM855 and FM856 source identity, restoration and double-read complete project save are preserved. Exact new FM857 is allowed in packed sound/song restore, physical backup identity validation and sampler slice-mode compatibility; FM858, unknown/malformed and FM831-specific gate features stay rejected. Both historical FM856 and new FM857 local launch scripts accept the 0.3.34 app; neither launches a firmware updater. Companion 0.3.34 shows restore-before-PLAY guidance for all three trial identities. Tests re-run original FM855/FM856 negative controls and add the new FM857 captured-song consistency checks.

## Run on Mac

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch feature/b304-fm857-fast-drum-firmware-companion-review 2>/dev/null || \
    git switch --track origin/feature/b304-fm857-fast-drum-firmware-companion-review
    git pull --ff-only origin feature/b304-fm857-fast-drum-firmware-companion-review
    python3 -m py_compile scripts/beta304_fm857_fast_drum_fwsc_candidate_review.py
    python3 -m unittest discover -s tests -p 'test_beta304*.py' -q
    sh scripts/run-bboy-web-tests.sh
    python3 scripts/beta304_fm857_fast_drum_fwsc_candidate_review.py --preflight-only
    python3 scripts/beta304_fm857_fast_drum_fwsc_candidate_review.py

Upload the B304 review ZIP whether PASS or STOP. A preflight-only PASS does NOT contain firmware. The existing firmware on the FM-1 remains untouched.

## Next acceptance

Independent **B305** review must independently parse the B304 outer firmware and verify exact candidate/rollback SHA, all UFW/JLFS CRC, protected 0x5a000+ flash identity and source B301 app hash; negative mutation controls and Node tests. Only then consider explicit approval of a specific FM857 FWSC. Hardware acceptance tests the same project and reproducible manual pads on SINGLE/DUAL, including filter Legacy vs selected mode, TOT, LATE, FLIP, clicks and CPU1 footer. Until then NO claim of crackle-free hardware. This build does not remove a voice, a drum pad, sample, filter character, FX or complete project facility.

## B304 full Node fixture-path correction

The owner rerun passed 4/4 B304 Python tests but the full Node suite reported 42 failures out of 116, all rooted in missing mandatory synthetic fixture paths. Errors included 'fixture path missing' and ENOENT undefined/drum-old.raw. The original instructions invoked all 116 tests without first creating and exporting BBOY_WEB_FIXTURE, BBOY_WEB_SYNTH_FIXTURE and BBOY_WEB_DRUM_DIR, as established in .github/workflows/bboy-web.yml. This is a harness invocation issue, not evidence that the B304 Companion logic failed.

The new command is: sh scripts/run-bboy-web-tests.sh

The new shell runner creates a unique temporary fixture directory, runs the original scripts/bboy_web_test_fixture.py generator, exports all three fixture variables exactly as the original CI, checks each fixture file exists, runs all unmodified Node tests, and removes only its own temporary directory. Do not remove tests or skip failures. The original && command correctly stopped before FM857 packaging.
