# Beta164 — FM821 drum mixer CPU fast path (review only)

## What happened to B163

The owner ran the real Mac PI32v2 JieLi link of B163 and received:

    B163_FM821_SRAM_RENDER_REVIEW_ONLY_DO_NOT_FLASH.c:(.ram_text+0xf52):
    relocation truncated to fit: R_PI32V2_LONG_JUMP_23M2 against 'bb690_fm_voice_sync'
    target tool failed: pi32v2/bin/ld

Moving the full 256-frame renderer into SRAM left calls to functions in XIP flash outside the CPU's direct branch range. This is a real machine instruction/linker limitation, not an audio project, sample, or source corruption. B163 is BLOCKED; do not relax the link check or flash any incomplete image. Source-only B163 does not measure or prove faster CPU processing. PR #29 records the exact owner error.

## B164 safe alternative

Start from exact independently audited B162 FM821 source SHA
772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e.
Original B162 linked native SHA
cbd4c79ef87e1e4102ee75be82aefbc3585e4a8e4878865ed5a05e52cd145016.
The owner retains FM820 on physical hardware and Companion 1.3.10.

**Keep bb_fm_render in flash/XIP .text.** B164 does not alter any function's section placement, the linker script, SRAM ISR calls, flash map or BBD1 region.

Only two existing drum functions change: bb_sample_start_now and bb_sample_mix_one, plus one 64-byte (16 x 32-bit) static array. The 16-pad drum mixer previously computes an integer quotient of gain * velocity /127 using 64-bit arithmetic **on every sounding sample of every pad**. The source analysis proves gain ranges 0..32767 through 32-frame edge fades and 64-frame retriggers, while pad velocity is stored in an 8-bit field (0..255). Thus the maximum numerator is 32767*255 = 8,355,585, safely within signed int32. No precision is lost by using a 32-bit multiply/divide.

On drum starts or retriggers, the code computes the exact existing quotient (32767 * velocity) / 127 once and caches the result in the 32-bit per-pad array. All steady-gain output samples reuse it with **exact same integer rounding**. During edge and retrigger fades, when gain !=32767, it uses the unchanged mathematical quotient with a safe signed 32-bit numerator. All original decoders, interpolation, gain weighting, post-mix bus routing, sidechain triggers, velocity capture, retrigger semantics and FM/Bass/audio effects are untouched.

Why full-width uint32_t cache? Even though standard MIDI velocity is 0..127, the stored type permits 255 and the inherited operation does not clamp it. 32767*255/127 is >65535. A 16-bit cache would truncate in that edge case; the 64-byte 32-bit cache deliberately retains exact semantics.

## Test gates

- 14 focused offline regression tests: exact real source pins; source-only two-function difference; FM render remains .text (not B163 SRAM); cache updated at each trigger/retrigger; exact quotient for every velocity 0..255 and thousands of fade-gain cases; preserved 16-pad boundaries and mixer routes; source drift negative tests; existing full hardware protections.
- Genuine owner's Mac JieLi link: bb_fm_render remains in .text; both Timer5 ISR and fm1_input_tick remain in .ram_text; 16-pad cache is exactly 64B in .bss; original 10,572B .ram_text is unchanged; BBD1 gap >=4096B; free static RAM >=3072B; protected sound transport, USB, LCD and identity gates PASS.
- Real linked source/ELF/bin/JSON review ZIP is generated and reopened/byte-compared, containing NO FWSC. No USB/MIDI/NOR/device access and no firmware install.
- CPU improvement remains UNKNOWN until a later independently audited, separately owner-approved physical trial on the same saved busy project (FMUS 5721–6040us baseline); if insufficient, iterate with actual profiling rather than altering sound or reducing six FM voices.

## Exact next Mac commands

First inspect git status and preserve all ignored build products, original FM819/FM820 source, downloaded FWSC, Companion, WAV/project backups and restored sounds.

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b164-drum-velocity-cpu-review

    python3 -m unittest discover -s tests/beta124 \
      -p 'test_beta164_fm821_drum_velocity_cpu_review.py' -q && \
    python3 scripts/beta164_fm821_drum_velocity_cpu_review.py --source-only && \
    python3 scripts/beta164_fm821_drum_velocity_cpu_review.py --link-review

If the local branch already exists, git switch to it and git pull --ff-only; don't reset or clean any user data. A STOP is a hard stop, not a reason to work around the linker.

If link succeeds, upload:

    Beta164_FM821_Drum_CPU_Native_Link_Review_Bundle.zip

located under ignored hardware/ac791n/build/beta164_fm821_drum_velocity_review/source-*/. It contains source/ELF/native binary/JSON only. **No FM821 firmware package, no flashing or device write has been authorised.**
