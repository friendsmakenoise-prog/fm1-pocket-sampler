# B306 — CPU0/CPU1 overlap scheduling review

**Review-only, no FWSC, no device writes.** Keep FM857 installed.

## Observed FM857 hardware issue

With the same sequenced project already playing, owner saw Legacy TOT 5369us LATE0/FLIP0, Extreme TOT 5441us LATE0/FLIP0, and after manual drum triggers TOT 5807us LATE1/FLIP125 with audible crackling. Audio was relatively quiet before pressing pads. Changing the synth performance page ARP/CHORD mode did not add played notes. These are independent recorded peaks, not same-frame deltas.

## Exact source discovery

B288 source ZIP SHA-256 2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37. B301 native ZIP SHA-256 72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6. The ACTUAL B301 compiled b250_render.h matches the original B288 header SHA-256 303834b4f34c6d42c81f5767c5e16023371ae0065251e7ed4790cdf4ff664bf7.

CPU1 receives a detached 16-drum, 64-frame job. CPU0 renders only FM voice zero, joins CPU1 (or safely retires/falls back), and then renders the other five FM voices and Bass. Exactly ONE CPU0 voice overlaps CPU1 currently, not all seven. Four CPU1 jobs are necessary for each 256-frame audio half.

Original b251 transport has JOB_TICKS=24000 (1ms at 24MHz) and HALF_TICKS=120000 (5ms). Its join checks the job deadline before reading the mailbox ACK. Joining too late can reject an ALREADY COMPLETED worker job. Blindly moving join after all seven CPU0 voices is therefore unsafe and may trigger serial fallback.

## Source-only experiment

Run scripts/beta306_cpu_overlap_source_matrix_review.py. It reads the exact pinned B288 and B301 source archives and emits reviewed variants joining after 1, 2, 3, or 4 CPU0 voices. Only the two CPU0 render-loop bounds change; all seven voices remain ordered, with unchanged CPU1 batch, digest, retirement, original deadline, 5ms guard, and fail-closed behaviour.

Each header variant compiles and runs the original B288 native-header mock against five independently checked paths: authenticated CPU1 DONE, QUIESCENT serial fallback, no-job serial, digest mismatch retirement, FATAL. Four variants * five cases = 20 host cases. These are mock tests, not target timing proof.

An explicitly SYNTHETIC timing illustration assumes 8000 ticks per CPU0 voice and 16000 ticks CPU1 drum completion. Under this made-up timing model, joining after one voice waits around 8000 ticks, after two voices waits zero, while after three or four voices the original 24000-tick guard already expires. These synthetic tick lengths MUST NOT be represented as observed hardware measurements.

## Mac commands

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git fetch origin
    git switch feature/b306-cpu0-cpu1-overlap-review 2>/dev/null || \
    git switch --track origin/feature/b306-cpu0-cpu1-overlap-review
    git pull --ff-only origin feature/b306-cpu0-cpu1-overlap-review
    python3 -m unittest discover -s tests -p 'test_beta306*.py' -q && \
    python3 scripts/beta306_cpu_overlap_source_matrix_review.py

Upload B306_CPU0_CPU1_OVERLAP_SOURCE_MATRIX_REVIEW_ONLY.zip for source/gate review. No FWSC is generated.

## Next stage

Rebuild a selected two-voice variant using native PI32v2, independently rebase all B265 CPU1 and B271 original-filter hooks with the B288 EXTERNAL filter header, and audit original audio/restore/sound sector geometry. Add minimal CPU0-owned counters for submitted/verified jobs, deadline skips, fallback, retire, digest and join-wait peak, then emulator tests. No timing or quality claim until matched physical tests with reset TOT/LATE/FLIP and listening. A job is only VERIFIED after the CPU0 digest check, even if CPU1 returned DONE.

Preserve all six FM voices, Bass, sixteen drums, all filter characters, FX and project/sound features. Do not disable worker deadlines. Do not flash B306 sources.
