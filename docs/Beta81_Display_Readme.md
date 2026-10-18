# Beta 8.1 — FM-1_767: Display efficiency, Phase 2

**REVIEW ONLY; not cleared for M-UPGRADE until independent audit.**

Hardware-confirmed FM-1_766 had markedly fewer audio glitches on the SEQ page. This patch applies narrow off-strip culling to three remaining screens without modifying display output cadence or audio DSP.

- **Sampler edit/waveform:** if the 24-pixel strip cannot intersect the 88-pixel-high waveform, don't loop 216 columns or compute slice markers. The waveform pixels and indicators are unchanged.
- **Drum performance:** skip labels that cannot touch the current strip before formatting pad numbers and reading mute/selection state. All 16 remain visible in the complete screen.
- **Mixer FX:** ignore fader columns outside their 51–197 pixel region; only calculate/render bar fill for strips touching y=74..182, and only format numbers for strips touching y=190..197. Unchanged FX controls, mutes and beat-repeat indicators.
- **Unchanged:** full 240x24 RGB565 LCD strips, refresh deadlines, LCD DMA/SPI, fonts, global text culling and three SEQ grid optimisations from Beta8.0, sequencer, note lengths, audio playback, Project Sync, all FX.
- Generated candidate source is SHA256-pinned and reverses *exactly* to audited FM-1_766. All inherited earlier source gates retained. Firmware ID advances to **FM-1_767**.
- Original boot/recovery, A/B/C samples and protected regions must be independently audited **after** Mac build; do not flash a review bundle.
- If memory guard stops, upload `hardware/ac791n/build/Beta81_Display_Resource_Diagnostic.txt` instead.
- Once audited and Companion version recognition is updated, compare identical busy sequences on FM-1_766 and 767, plus sampler zoom/chop markers, drum pad selected/muted colours, and all Mixer faders on every FX page.

## Build wrapper correction (18 October 2026)

The original package's builder incorrectly attempted to read
`CANDIDATE/BUNDLE/REPORT/PREFLIGHT` attributes from the inherited
`build_beta721_musical_sync` module. That module defines its output
filenames **locally inside `main()`**, so the build aborted with
`AttributeError` before compiling. This package removes those unused
attribute reads and assignments. Its old Beta721 report/preflight artifacts
remain saved/restored as before, and all source/DSP/display patches are
byte-identical to the original Beta 8.1 proposal. A new mock-parent
build-contract test checks the real Beta81 entrypoint without those globals.

**Review-only. No device installation until Mac build + independent audit.**
