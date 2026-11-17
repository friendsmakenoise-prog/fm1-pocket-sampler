# B167: FM821 audio phase profiler — source and native review only

## Why
17 November 2026: physical FM821 + busy project, all delay sends OFF, FMUS freshly reset, several keys pressed -> **5899 microseconds**. 256 frames at 44.1kHz have only ~5805us to render. FMUS is a retained maximum, not a mean or confirmed DMA underrun count. Do not repeat delay tests; profile workload.

## Instrumentation

Actual Mac-linked B164/FM821 C SHA 37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12, linked native SHA 23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d. Production script regenerates this exact source from pinned FM820 ancestry or STOPs.

Add 256-frame per-render timing for 4x64-sample oscillator/control phase and the existing per-sample mixer/drums/A/B/C/chop/FX/clip phase. In SYNTH PERFORMANCE guidance row, S0000 = synth block max us, M0000 = audio/mix block max us, L000 = number of individual audio renderer durations >=5805us since reset. Retain VPEK/HPEK/FMUS footer and original LCD scheduling. These three new counters reset along with existing FMUS via K1 MODE/idle note start. S and M represent independently retained peaks and **must not be added** as though from the same buffer. L represents measured late renders, **not actual DMA underruns**. Added timing calls themselves have measurable overhead and may raise FMUS.

The whole six-voice FM and Bass, drums, A/B/C, FX, project, original 10kHz Timer5, USB, physical writes and transport architecture remain unchanged. Renderer remains in flash .text to avoid failed B163 SRAM far-jump. Review-only B167 does not create an FWSC or open any device.

Real Mac native linker must confirm Timer5/input remain .ram_text, renderer remains .text, 16-row LCD strip unchanged, original 10572B fast SRAM code, free RAM >=3072B and original 16-pad drum bank safety gap >=4096B. This is NOT a speedup candidate; instrument only.

## Owner Mac review commands (NO FLASH)

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b167-audio-phase-profiler-review

    python3 -m unittest discover -s tests/beta124 \
      -p 'test_beta167_fm821_audio_phase_profiler_review.py' -q && \
    python3 scripts/beta167_fm821_audio_phase_profiler_review.py --source-only && \
    python3 scripts/beta167_fm821_audio_phase_profiler_review.py --link-review

If the branch is already present, switch to it and git pull --ff-only; never reset/clean ignored builds. Upload Beta167_FM821_Audio_Phase_Profiler_Native_Review_Bundle.zip from the SHA-addressed hardware/ac791n/build/beta167_fm821_audio_profile_review/source-*/ directory. No FWSC in ZIP. Keep working physical FM821 and Companion 1.3.11 unchanged.

## Separate Companion Restore Profile diagnosis

Full Companion 1.3.11 inherited bboy_beta130_restore_profile.execute, which invokes three independent USB NOR senders: A/B/C, DX7+Bass and each changed drum. For each source, a callback explicitly asks the user to hold HOME+SELECT. More importantly the firmware itself checks physical HOME+SELECT at each destructive BEGIN; in drum case see hardware/ac791n/project/beta126_drum_firmware.c physical confirmation and beta126_drum_wire_core.h gate. The repeated UI is not just cosmetic. Simply suppressing popups will not permit later banks to erase, and would be unsafe to pretend otherwise.

Goal: new capability-negotiated **one-gesture bounded restore authorisation session** implemented and enforced on device; one HOME+SELECT for a previously prepared immutable ordered manifest, nonce, expected before/after bank CRC and time limit. Each subsequent BEGIN must match exactly one authorised item; each item still must pass normal CRC/readback, with unused authorisations invalidated on failure, timeout, loss of idle/HOME, reboot, device or plan change. Pre-restore snapshot, original firmware/gap guards and fail-closed partial receipts remain. Existing 0x03/0x04/0x05 writers remain strict until new firmware protocol is linked/audited and independently authorised. Faster transport analysis follows once this works. Tracked in GitHub #34.

**No device writes or automatic firmware changes from this review.**
