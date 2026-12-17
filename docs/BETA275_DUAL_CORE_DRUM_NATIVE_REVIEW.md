# B275 — Dual-Core Drum Offload (native source integration, review only)

**Status:** source edit and host regression complete; native pi32v2 compilation and hardware timing *not yet verified*. Do not flash. No FWSC generated. The original-source parent here is the B254 FM846 native linked tree, NOT the FM854 flashable composite. An FM854-specific build/rebase and independent audit are required before any flashable candidate.

## Real integration change

* Keep the existing 64-sample, 3-voice worker mailbox; add a detached drum job to the **same** CPU1 dispatch after rendering the three remote FM voices.
* Snapshot 16 drum voices, trigger velocities, pad gains, sample data/length pointers and drum bus gain before the worker dispatch. CPU0's live states remain untouched during the worker.
* CPU1 renders 64 raw drum samples after FM synthesis completes using the existing **512-byte scratch**, with just 256 bytes for an int32 drum bus. This is safely bounded by 16*32124*65791/512 < 2^31, even with velocity 255.
* Include detached drum input, final state and output bus in the existing 32-bit mailbox digests. No mailbox layout or job-number protocol changes.
* On verified `B250_DONE`, CPU0 commits the detached drum state and consumes raw drum bus from scratch while preserving the original insert filter, compressor, delay, saturation and mixer order. On `QUIESCENT`, CPU0 renders the **original** drum path and leaves live state intact. On `FATAL`, the existing audio fault path is retained.
* CPU1 never accesses the live drum state or the audio output buffers. The original 1 ms job and 5 ms half-buffer limits are **unchanged** until hardware measurement; they may need rebalancing if this offload costs longer than expected.

## Resource budget

The detached snapshot on the 32-bit target should be 580 bytes (16*20 bytes voice + 16+16 velocity + 16*4 full gain + 16*2 pad gain + 16*4 lengths + 16*4 pointers + 2 control bytes + pad alignment). Two byte flags are also required, rounded by linker layout. Starting from 4004 B free, expected reserve ~3420 B, above the 3072 B minimum. **These are estimates until the native ELF is checked.** No new 512-byte output buffer is allocated.

## Host regression already run

1,280,000 frame comparisons with original drum loop (not a substitute rendering algorithm) and 20,000 randomized final-state comparisons. 2,858 simulated `QUIESCENT` fallback cases preserve live drum voice state; digest corruption check exercised. `-fsanitize=undefined` passed. Exact source loop and generated detached version are included in the native review receipt. Host-side arithmetic is not calibrated JieLi instruction timing and does not reproduce the full FM mixer.

## Mac native review command

Save **B275_Dual_Core_Drum_Native_Patch.zip** to Downloads, then:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
unzip -o "$HOME/Downloads/B275_Dual_Core_Drum_Native_Patch.zip"
python3 scripts/beta275_core_drum_review.py
```

Upload the generated `B275_DETACHED_DRUM_NATIVE_REVIEW_ONLY.zip`. If it says STOP, upload it anyway for diagnosis. Do not flash anything from the review build.

Native prerequisites include your existing Docker/`build_beta01.py` toolchain, HAL dependencies and exact B242 FM846 filter characters source. The script pins the B254 archive SHA, original ELF SHA and original main source SHA, then rebuilds the whole native main and CPU1 transport for the review. It does **not** alter the repository branch or installed FM854 firmware.

## Deferred / independent work

FM854 resonant fast filter must be rebased on a passing B275 native layout, with the automatic core policy preserved. Filter character persistence remains on the immediate follow-on firmware build, once drum-offload timing is evaluated. The post-export PLAY crash remains a known deferred issue. Neither is silently claimed fixed by this package.

## R1 runner correction (17 December 2026)

Fixes native `fm1_time.h` not found by changing native `-I` search paths
from Mac host-absolute paths to Docker `/work`-relative paths (the convention
used by pinned B254). The originally pinned project source, original host
regression, detached DSP algorithm and FM846 baseline archive are unchanged.
Compiler `SystemExit` now still produces a STOP review ZIP and `native_build.log`;
static functions eligible for compiler inlining no longer require separate
linked symbols. Does not claim a completed native link or FM854 hardware build.
