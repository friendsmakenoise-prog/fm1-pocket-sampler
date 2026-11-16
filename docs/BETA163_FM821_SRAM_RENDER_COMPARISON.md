# Beta163 — FM821 fast-SRAM renderer comparison (review only)

## Why this experiment

Owner-measured physical FM820 busy project peak FMUS is 5,721–6,040 microseconds versus ~5,805 microseconds for 256 frames at 44,100Hz. Isolated low/high synth notes sound clean at ~3,150us. See GitHub issue #27.

The actual owner's B162 FM821 source-only CPU pilot has been LINKED ON THE OWNER'S MAC and separately audited 26/26. B162 linked application SHA-256:
cbd4c79ef87e1e4102ee75be82aefbc3585e4a8e4878865ed5a05e52cd145016.
B162 source SHA-256:
772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e.
The uploaded ZIP SHA-256:
3d6fb531557945e295fa53bb46f45a66879fd25d549131ff03862d029067ab32.

| Independent actual B162 metric | Observed value |
| --- | ---: |
| Native binary | 345,952 bytes (64 fewer than working FM820) |
| Static RAM remaining | 10,864 bytes |
| Native-to-BBD1 drum-bank gap | 6,016 bytes |
| Fast SRAM code section .ram_text | 10,572 bytes |
| Main bb_fm_render | 4,564 bytes in flash/XIP .text |
| MSFA 6-op synth core bb_msfa_voice_compute | 1,212 bytes in flash/XIP .text |
| Timer5/input scan | Existing fast SRAM .ram_text |

The two B162 optimisation edits (six crusher cached targets, exact-zero FM lane skip) are preserved exactly. Actual audio CPU savings have NOT yet been measured.

## M-VAVE FM1 Open V14 inspiration

M-VAVE's official public repository has a strict native SRAM-DSP contract in sdk/Build.ps1 and actual audio DMA overrun counters in app/board/audio.c. Our current FM821 main 256-frame renderer is in XIP flash while Timer5 is already correctly fast-SRAM resident. Moving the renderer alone into SRAM is a plausible way to improve worst-case latency without changing DSP mathematics. This is a hypothesis only, not measured performance. We do not import the vendor's binary DSP SDK, alter the linker memory map, nor claim it is a drop-in implementation.

## B163 sole source edit

Exact previous signature:

    static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)

Proposed placement-only signature:

    static __attribute__((noinline,used,section(".ram_text"))) void bb_fm_render(int32_t *out)

The complete body is unchanged. Every FM voice, envelope, Bass, 16-pad drum, A/B/C chop, compressor/sidechain, delay, quantiser, LED, timer, project, read/write guards and UI logic remains the B162 source.

Estimated additional SRAM code from B162 symbol sizes: ~4,564 bytes, taking the 10,572-byte section to ~15,136 bytes; actual output and alignment MUST be measured by genuine JieLi link. Keep original 24,576-byte fast-code limit, 3,072-byte static-RAM minimum and 4,096-byte code-to-BBD1 safety gap. No device writes permitted.

## Tests and critical gates

- Production parent must regenerate the physical owner B162 source and match its exact SHA. Historical FM793 synthetic fixture is never accepted for production linking.
- One and only one source function signature changes, fully reversible. Whole renderer body, all audio, Timer5 6us glow, USB, LCD, storage, project and sound-bank ownership functions must match.
- Actual Mac PI32v2 linker must report exactly one bb_fm_render symbol in .ram_text, expected function size (3–8KiB), unchanged Timer5/input scanner in .ram_text, crusher target cache in .bss, 15KiB dual LCD strip, BBD1 app gap >=4KiB, free static RAM >=3KiB, .ram_text <=24KiB and protected marker/placeholder count.
- Outputs are content-addressed source, native application binary, linked ELF and a verified native review ZIP. No packaged FWSC.
- Compare B162 XIP and B163 SRAM native reports and ELF before considering one controlled physical performance trial. No claim of speedup merely because the function was moved.

## Mac command: link review only, no flash

From a clean or understood checkout, preserving all ignored build artifacts, banks and projects:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b163-sram-render-comparison

    python3 -m unittest discover -s tests/beta124 \
      -p 'test_beta163_fm821_sram_render_comparison.py' -q && \
    python3 scripts/beta163_fm821_sram_render_comparison.py --source-only && \
    python3 scripts/beta163_fm821_sram_render_comparison.py --link-review

If the branch already exists locally, switch to it and git pull --ff-only. Do not reset, clean or overwrite your existing FM820/821 project files.

If native-link PASS, upload the file named Beta163_FM821_SRAM_Native_Link_Review_Bundle.zip under the ignored SHA-addressed hardware/ac791n/build/beta163_fm821_sram_render_review/source-*/ directory. Contains no firmware. Stop and share an exact STOP message if resource guards fail.

The real unit stays on owner-working FM820 with Companion 1.3.10. Any later FM821 firmware installation, including a review candidate, requires separate exact-image user permission and rollback preparation.
