# B302 — B301 fast-drums integrated 9-case emulator

19 December 2026. REVIEW-ONLY / DO NOT FLASH.

## Independent B301 owner evidence

Uploaded B301 ZIP SHA-256: 72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6.
53 unique ZIP members, ZIP CRC PASS. Build receipt says PASS B301 FAST DRUM + FM855 AUTO/FILTER REBASED NATIVE - NO FWSC.

Exact native ELF SHA-256: 361964f0e5396bf24e63feabb8336937b4a8e44478dd2ef785ddba29df537eb4 (227,172 B).
Original linked load SHA-256: 7b8909e9985bd5c2debe1e82caefb65a41c183267ead12e0e0d2c90f19e00ae0 (182,264 B).
Integrated app SHA-256: 1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece (185,180 B).
Original B288 external resonant filter header SHA restored: d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c.
Independent binary comparison: exactly 27 changed native-parent byte positions, all within the approved 9 four-byte CALL sites. Each prepatch and postpatch CALL encoding matches its native source and destination. Appended B265 auto-core 2688 B and B271 fast filter 228 B are byte-identical to the two linked overlay ELF .text sections.
RAM free 5876 B, 2804 B above reserve; bank gap 166788 B; CPU1 batch 256 B and stack 3072 B. Handoff host regression and 1,032,192 filter host sample/state comparisons PASS. 12 native warnings, link completed.

## What B302 does

Reuses the previously accepted B286/B289 real CPU0/CPU1 emulator harness, but supplies the EXACT B301 integrated image and symbol mappings. All emulator ABI addresses are re-resolved from B301 symbols.txt. The genuine new normal_loop boot call (0x0201cf26) is discovered in disassembly, checked against encoded machine instructions and hooked only for the emulator; B288 stale boot PC is never reused.

Nine cases: serial/CPU1 4-drums, serial/CPU1 16-drums, their 4/16 voice-retrigger variants, and CPU1 digest-fault retirement/fallback. Compare output hashes, drum voice/gain state, seq=ack, CPU0/CPU1 breakpoint ownership and absence of fatal audio faults. A bounded emulator PASS does NOT prove hardware 1ms/5ms deadlines, FM856 audible crackle fix, saved project protection or idle/SAVE reliability.

## Mac acceptance

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch feature/b302-fm857-fast-drum-integrated-emulator 2>/dev/null || \
    git switch --track origin/feature/b302-fm857-fast-drum-integrated-emulator
    git pull --ff-only origin feature/b302-fm857-fast-drum-integrated-emulator
    python3 -m py_compile scripts/beta302_fast_drum_integrated_emulator_review.py
    python3 -m unittest discover -s tests -p 'test_beta302*.py' -q
    python3 scripts/beta302_fast_drum_integrated_emulator_review.py --prepare-only
    python3 scripts/beta302_fast_drum_integrated_emulator_review.py

Expected final file: B302_FAST_DRUM_INTEGRATED_EMULATOR_EVIDENCE_REVIEW_ONLY.zip (in hardware/ac791n/build/B286_FM855_DIAG_EMU_*/). Upload whether PASS or STOP. No firmware is emitted; keep FM856 installed and preserve project backup and untracked fixtures.

After independent emulator PASS, run extended silent/flash-quiet acceptance before any separate FM857 review-only FWSC package. Recheck complete binary/Companion identity/backup and explicitly approve the exact FM857 candidate SHA before a hardware experiment. Clean manual pad retriggers and FLIP/LATE=0 are still unproved.
