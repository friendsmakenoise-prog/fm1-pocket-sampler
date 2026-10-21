# B-Boy Beta 8.8 / FM-1_779 — Memory Recovery, REVIEW ONLY

**Do not flash.** This is a source patch that requires the original authenticated Mac JieLi toolchain, pinned source and an independent audit of the resulting FWSC before any hardware installation.

**Reverse-validation source patch:** the first Beta 8.8 package failed the Mac's byte-exact
reverse-source validation at `FX quick return reset`, before any C compilation.
The original reverse check used a generic `bb430_silence_input_edges(notes);`
statement that occurs in several unrelated UI paths. This revision scopes the
home, mixer-navigation and FX reset replacements to unique surrounding context
in *both directions*. The forward changes, sound logic, and protected firmware
checks are unchanged. A duplicate-context regression test is now included.

Changes ONLY against exact FM-1_778 compiled-source lineage:

- Remove Beta 7.8 momentary Beat Repeat **DSP** (capturing, looping, rate switching and fades). It no longer interrupts or clears FX1 delay. Upper mixer repeat keys are reserved/unassigned.
- Preserve A/B/C/FM/DR/Bass existing mixer mutes, on/off page LED status, sequencers, stronger dual compressors and sample/audio playback.
- Restore shared `bb77_delay_mix()` where audio formerly passed through `bb78_output_mix()`.
- Shrink the **shared FX1 mono G.711 ring buffer from 3072 to 2560 bytes**, saving **512 static RAM bytes**. At 44.1kHz / 8, the maximum delay interval changes from approximately 557ms to 464ms. Slow dotted-eighth notes may clamp earlier; audible differences must be tested.
- **Keep the 8-second tail counter exactly the same**; shortening a timer alone does not save its buffer.
- **Do not change** the A/B/C 230,400-byte prepared sample bank or its fixed three-track layout, USB protocol, `.bboyproj`, flash write permission, bootloader or recovery path.

## Install the source patch and run review build (four Mac Terminal commands)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_FM779_MemoryRecovery_PINNED_HASH_FIX.zip
python3 -m unittest discover -s tests -p 'test_beta880*.py' -v
bash ./scripts/build-beta880-memory-recovery-macos.sh
```

A passing Mac build generates `hardware/ac791n/build/Beta880_MemoryRecovery_Review_Bundle.zip`, which must be uploaded for independent binary/resource/ROM bank/OTA validation **before flashing**. The hardware should remain on working `FM-1_778` for now. If the build stops on a missing pinned parent or the original memory guard, do not bypass the check; report the full terminal error and generated resource diagnostic instead.

Source transformation is pinned to SHA256 of FM-1_778 generated C (`cf2bf7bd...`). A target SHA256 is deterministically derived from the pinned FM-1_773 baseline and the existing authenticated 775 and 778 reversible source edits. The full 779 source must reverse byte-exactly to 778, and the inherited build still enforces original ROM-bank, application, static RAM, fast RAM and protected boot preflights. Historical 763 marker is retained solely for inherited link provenance: **it does not mean Beat Repeat remains enabled.**

## Hardware test AFTER approval

1. Confirm firmware ID FM-1_779 and Companion recognition (may need an explicit version allowlist update).
2. Mixer low keys mute/unmute all channels; upper keys no longer trigger repeats.
3. FX1 ROOM, SLAP, eighth, dotted eighth, sixteenth and triplet; higher tempo and slow tempo; note capped timings.
4. Delay feedback, natural tail after mute, FX2 crusher, filter, both compressors and pad-triggered sidechain.
5. A/B/C sample-bank integrity, manual chops, MIDI/ARP, drum pad mutes, sequencer overdub, USB project upload/download.
6. Maximum six-note FM chord + bass + drum + samples + FX stress test; LED masks unchanged.

Sample-pool reduction is explicitly **deferred**, as requested.

## Launcher argument correction (21 October 2026)

Previous `REVERSE_FIX` source checks advanced successfully to the inherited
hardware builder, but the shell launcher did not forward the three required
`--stock`, `--reference998` and `--reference999` options. This `ARGS_FIX`
archive changes **only the launcher and its tests/docs**. The DSP patch,
source fingerprints, source reverse-shadows, original boot/OTA/ROM-bank guards
and firmware builder are byte-identical to the previous `REVERSE_FIX` ZIP.

The launcher now supplies the **exact same defaults** as
`scripts/report-beta878-resources.py` and recognises its existing environment
overrides `FM1_STOCK_V15`, `FM1_BBOY_998`, and `FM1_BBOY_999`.
It explicitly fails if any of those three files is missing; it never silently
substitutes another firmware image or changes an inherited hash check.

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_FM779_MemoryRecovery_PINNED_HASH_FIX.zip
python3 -m unittest discover -s tests -p 'test_beta880*.py' -v
bash ./scripts/build-beta880-memory-recovery-macos.sh
```

**REVIEW ONLY / DO NOT FLASH**: upload
`hardware/ac791n/build/Beta880_MemoryRecovery_Review_Bundle.zip` if the Mac
JieLi build and all inherited resource/boot preflights pass.

## Pinned FM-1_778 hash-hand-off correction (21 October 2026)

This supersedes `ARGS_FIX` after the Mac progressed into the authenticated
firmware build and raised:
`STOP: output FM-1_778 source digest mismatch`.

**Cause:** beta880's outer build temporarily changes the inherited
`beta878_chop_only_controls.TARGET_SHA` to the new FM-1_779 source SHA for
its final linked-source validation. The nested wrapper previously called
`old_patch` and `old_shadow` directly; both original FM-1_778 functions
consult their module-global `TARGET_SHA`, so they wrongly compared real
FM-1_778 output to the FM-1_779 SHA.

**Correction:** `build_beta880_memory_recovery.make_transformers` invokes the
existing pinned `beta871_stage_order.run_parent_transform` for both original
778 patch and 778 shadow. The helper swaps ONLY the expected source SHA to
its already-audited original 778 SHA for that operation, always restoring
779 immediately afterwards, including on exceptions. No hash check is skipped;
none of the production source patch, delay engine, sample data, LED mapping,
USB, boot or memory guard code changed.

**Testing:** `test_beta880_parent_hash.py` checks both transformation
orders, the hash restoration on failure, and (on the Mac checkout) the
byte-exact real 773->775->778->779 forward/reverse round-trip with both
source hashes. It catches the exact defect in the previous build wrapper.

Four commands:

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_FM779_MemoryRecovery_PINNED_HASH_FIX.zip
python3 -m unittest discover -s tests -p 'test_beta880*.py' -v
bash ./scripts/build-beta880-memory-recovery-macos.sh
```

The Mac's native JieLi compilation/link and protected FWSC preflight have
**not** been run by this package. Remain on FM-1_778 until the compiled
`Beta880_MemoryRecovery_Review_Bundle.zip` has been audited independently.
