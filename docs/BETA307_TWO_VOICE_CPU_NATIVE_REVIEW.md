# B307 — Native two-voice CPU overlap / strict review only

Date: 19 December 2026. **No FWSC, not authorised to flash.** Actual installed baseline is FM857, owner reports audible drum-triggered crackling with TOT 5807us, LATE1 and FLIP125 after pressing pads, relatively quiet before drum-pad triggering even with Extreme filter. The sequencer was already playing; synth ARP/CHORD selection did not add performed notes.

## B306 independent source acceptance

Owner B306 ZIP SHA-256 `452c8c4c9db1ffccdd43bf891e44fe2c5dcd020fff91735ba9ab82b9bd13a7cc`, 22 entries, CRC valid and no duplicates. All four receipt header and fixture SHA-256s validated. Each alternative header is **EXACTLY** the B301 FM857 native header after replacing the one CPU0 prejoin and one postjoin loop bound; unchanged CPU1 transport and DSP source. An independent Linux C recompile and UBSan execution of all four variants passed 4/4, five handoff paths each (DONE, QUIESCENT, NO_JOB, DIGEST retirement, FATAL), 20/20 mock scenarios. It does not prove CPU1 timing or buffer scheduling on AC791N.

## Controlled candidate

The first native change is join after TWO CPU0 FM voices, rather than ONE, while all seven FM/Bass voices and 16 drums remain active. The exact alternative B306 header SHA-256 is `fe407bb019b196659e04a11abb43c119a8d770c8f1649e97724cffe5af6718e4`. The previously accepted FM857/B301 header SHA-256 is `303834b4f34c6d42c81f5767c5e16023371ae0065251e7ed4790cdf4ff664bf7`.

**Important:** The B251 worker deadline remains 24,000 ticks (~1ms) and the audio-half cutoff 120,000 ticks (~5ms). Delaying the join can **increase** the chance of false timeout because the existing join condition checks the timer before inspecting an existing ACK. Never increase these guards blindly. Do not claim the two-voice schedule helps until observed on physical device and with read-only CPU1 counters.

## Native method

`scripts/beta307_two_voice_native_review.py` is derived from the exact proven B301 native link/overlay procedure on its own new branch. It reads and validates the SHA-pinned B300 fast32, B288 original filter declaration, B285 B265/B271 overlays and B306 4/4 source evidence. The ONLY replacement in the B300 main source compilation is its `b250_render.h` include, with the exact B306 two-voice header. No unverified inline filter header is used. It recompiles the main file using the actual Mac JieLi PI32v2 compiler, links with the preserved authentic transport, bank, HAL and other objects, checks memory and 3072B worker stack, discovers the nine actual semantic firmware hook CALL addresses, relinks B265 auto-core and B271 resonant filter overlays, writes a checked rebased native app image and a read-only review ZIP. Zero `.fwsc` files or device actions are generated.

Exact parent native source and header checks are in `tests/test_beta307_two_voice_native_review.py`. If any provenance, original filter ABI, 9 hooks, memory/flash boundary or host equivalence fails, B307 STOPS with error; do not install.

## Mac review commands

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git fetch origin
    git switch feature/b307-two-voice-native-review 2>/dev/null || \
    git switch --track origin/feature/b307-two-voice-native-review
    git pull --ff-only origin feature/b307-two-voice-native-review
    python3 -m py_compile scripts/beta307_two_voice_native_review.py && \
    python3 -m unittest discover -s tests -p 'test_beta307*.py' -q && \
    python3 scripts/beta307_two_voice_native_review.py

Upload `B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip` even if it reports STOP, so exact Mac native output/logs can be investigated.

## Hold before any hardware comparison

B307 is a native program review, NOT FM858 firmware. After native/ELF integrity checks, we must run the exact dual-core emulator and silent/flash-quiet lifecycle against the new linked image, measure host/mock job timing and preferably add low-overhead on-device CPU1 timing counters. A new separately approved FWSC would only follow a full independent firmware/Companion audit and an explicit user decision. Preserve FM857 as currently working baseline, the FM854 known rollback, and the user's FM856 complete-project backup.
