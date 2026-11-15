# FM821 / Beta162 — real-time CPU optimisation, first source/link experiment

**Current owner hardware: FM820. Not FM821.** The complete FM820
Companion 1.3.10 is installed. No FM821 FWSC, firmware installer,
new app or hardware write is created by Beta162.

## Owner-measured problem, 15 November 2026

At 44.1 kHz / 256 frames, the audio half-buffer occupies ~5,805 us.
The existing FMUS instrument measures the time of bb_fm_render inside
bb_audio_service, not all competing IRQs/UI/USB.

| Project/state | observed FMUS peak | audio result |
| --- | ---: | --- |
| isolated low or high FM note | ~3,150 us | both seemed clean |
| busy project, Synth delay disabled | 5,721 us | fewer glitches, many key pops |
| busy project, lower mixer channel levels | 5,955 us | worse pops/glitches |
| busy project, Synth delay enabled | 6,040 us | clicks/glitching |

Busy project uses A/B/C layered samples, several drum pads, Bass,
multiple FM voices, Sample A crush, Synth delay, compression and
sidechain. Observations are non-simultaneous peaks, not controlled
per-feature cycle costs. At the worst observed peak, rendering alone
exceeds the DMA half-buffer window; preserving six-voice and FX
functionality while increasing headroom is the priority.

## What we inspected in M-VAVE's official FM1 Open V14

Repo: https://github.com/m-vave/fm1_open

Official sources directly inspected:
- sdk/Build.ps1: native build maintains a required SRAM residency
  contract for hot DSP functions, checking symbol addresses; code in
  the audio path must not silently migrate to slow XiP flash.
- app/board/audio.c: firmware tracks actual overruns, block timing,
  peak timer ticks and audio buffer ownership/commit deadlines.
- app/audio_output.c: output mixing uses a bounded integer saturator
  and avoids a redundant 64-bit path for small 16-bit Bluetooth PCM.
- web/engine/effects.c: block-oriented delay/reverb work includes
  silent-tail early exit and amortises ring updates.
- sdk/lib/libfm1_engine.a: native musical engine is a binary SDK
  under distinct terms. The web engine is NOT a directly source-
  equivalent implementation of our independent FM819/820 engine.
  **Do not copy/link that engine into B-Boy or weaken SDK checks.**

These are architectural ideas, not a claim that M-VAVE's native DSP
is byte-equivalent or faster than the user's custom B-Boy firmware.
FM821 does NOT change linker sections, invoke the official SDK, alter
cache geometry or port any third-party DSP. First measure our own
bounded hot-path change; later experiment with SRAM placement only
after exact JieLi ELF symbol/map and Timer5 coexistence audits.

## B162 source-only changes

Based **exactly** on physical FM820 B158 generated C SHA
a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e.
FM819 B155, 6us/10kHz Timer5 and BBD1 sound bank remain immutable.
Future distinct FWSC identity, **if ever approved**, will be FM-1_821.

1. Crusher control-rate cache: the exact expression
   ((int32_t)bb74_crush[channel]*32767)/100 is moved from
   bb76_crush_sample's per-sample path to bb76_crush_prepare,
   which runs once before each 64-frame inner render block.
   6 signed 32-bit cached targets add **24 bytes of static RAM**.
   **No changes** to crusher wet interpolation, peak follower, bit
   count, sample/hold, dry/bypass value, per-channel mix, delay,
   sound/voice or persisted projects. Controls are owned by the
   foreground input loop and applied between audio render blocks.
   If hardware/compiler scheduling invalidates that ownership
   assumption, STOP instead of shipping.
2. Zero FM lane skip: inside the existing six-voice summation, if a
   voice produces raw 0 and has no in-progress continuity fade,
   original bb690_apply(0)=0 with or without envelope bypass and
   original last_sample=0. Skip the redundant multiplier, set
   last_sample=0 and contribute zero; otherwise run the **complete
   original math**. All six oscillator/envelope/voice/priority
   paths still compute; active musical voices and fading tails are
   retained unaltered.

The source transformation allows edits ONLY in
bb76_crush_prepare, bb76_crush_sample and bb_fm_render, plus exactly
one six-int cache declaration. All other audio, UI, LED, Timer5,
sound transport, sequencer, mixer and flash-write functions are
source-checked against the FM820 parent.

## Test and required measurement gates

- 14 focused host tests rebuild the older source fixture and inspect
  exactly the three permitted function changes, verify zero/fade
  mathematical equivalence across thousands of signed random
  samples, crusher wet-ramp consistency across 64-frame blocks,
  source-SHA fail-closed behavior, 16-pad/6-voice and protected
  scanner/USB architecture, and no physical write code.
- GitHub-host tests are NOT native PI32v2 timing and do not prove
  real-device FMUS improvements.
- Native linker report must check original Timer5 and input scanner
  in .ram_text, 16-row dual LCD strips, at least 3 KiB static RAM,
  at least 4 KiB native-to-BBD1 bank gap, exact linked identity
  placeholders and protected USB/drum markers. A JieLi linker PASS is
  **EXPERIMENTAL REVIEW ONLY**, not release/flash approval.
- Later only: controlled comparative FM820 vs separate independently
  audited FM821 image on the same saved project and patch,
  measure FMUS and audible pops on 1/2/4/6 notes with matched
  delay, compression, drums and Sample A crush.
- Aspirational target: peak <=4,800 us during the reported worst-case
  arrangement (margin >=~1 ms) while maintaining audio identity.
  This first minimal experiment may not achieve that; do not imply
  measured savings before hardware data. If small, profile and
  iterate rather than remove features.

### Owner Mac commands for source and native link review (NO FWSC)

First review local git status; keep every ignored real-source and
native build artifact, existing FM819/FM820 archives and projects.

~~~bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b162-audio-cpu-bypass-review

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta162_fm821_cpu_bypass_review.py' -q && \
python3 scripts/beta162_fm821_cpu_bypass_review.py --source-only && \
python3 scripts/beta162_fm821_cpu_bypass_review.py --link-review
~~~

If branch exists locally, run git switch and git pull --ff-only.
A STOP means source, code budget, legacy sound ownership or compiler
conditions differ; report exact console output, never bypass.

After a link PASS, upload the newly created
`Beta162_FM821_CPU_Native_Link_Review_Bundle.zip` from the
SHA-addressed `hardware/ac791n/build/beta162_fm821_cpu_bypass_review/source-*/`
directory. It includes the exact generated C source, real PI32v2 linked
application binary, real ELF and JSON link receipt for independent audit;
it deliberately contains **NO .fwsc firmware**. If the native link
or review ZIP gate fails, do not bypass it. No audio-performance claim
until controlled hardware measurement.

## Sidechain follow-up

Known separate concern: older B-Boy DSP's shared sidechain gain
uses the master compressor amount, while per-channel DUCK sliders
may not feed the active shared gain stage. Verify exact FM820 audio
source before routing changes. Treat as a distinct audio-control
revision with own tests; **do not merge into first CPU pilot**.

**DO NOT FLASH, DO NOT MODIFY ORIGINAL FM820 COMPANION / BANKS.**
