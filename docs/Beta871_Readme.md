# B-Boy Beta 8.7.1 — FM-1_775, more assertive dual-bus VCA

**REVIEW ONLY. DO NOT FLASH BEFORE MAC BUILD + INDEPENDENT FWSC AUDIT.**

This source patch builds on the **independently audited FM-1_773 DSP source**, which is byte-for-byte the same executable code as the **sample-only FM-1_774**. It targets the **next sequential firmware version, FM-1_775**. Unlike simply rebuilding the original 773, the package contains the **exact, SHA-pinned FM-1_774 custom A/B/C bank** and an offline post-link stage that carries those 230,400 bytes forward into FM-1_775. Rebanking cannot modify executable code or version identities. No USB device access or hardware flash writes.

## Audio change

- Old normal compressor target: `0.5 + 0.5*(threshold/peak)` as gain factor. With a loud peak its maximum gain reduction approaches 6 dB and may be less or inaudible if the threshold isn't crossed.
- Revised normal compressor target: `32768 - min(24576, max(peak - threshold, 0) * amount / 4)` in Q15; threshold `160 + 12*(100 - amount)` detector units. Max reduction is approximately 12 dB; no makeup gain. The gain envelope smoothing and two-bus routing are unchanged.
- The low-end-aware high-pass MUSIC *detector*, full-range audio, independent DRUM compressor, pad-selected sidechain, 64-frame control schedule, controls and display are unchanged.
- No variable division in the new normal compression target. We also calculate the MUSIC detector's full-band floor once rather than twice each sample.

**Not** a brick-wall limiter. Avoid running everything at 100% initially. Large gain reductions can sound like pumping; that's the intended effect at extremes. The stage cannot undo earlier clipping.

## Safety and samples

- The original source SHA-256, target source SHA-256, exact reference firmware SHA-256, old/new ROM bank hashes and unique legacy bank signature are pinned. The full generated source is reversible exactly to 773.
- Original bootloader, OTA/recovery, USB Project Sync and vendor JLFS structures retained by inherited builder and strict carry-forward checks.
- The sample bank from **FM-1_774** is preserved, not the older FM-1_773 samples.
- The pre-bank internal build is not released as a flashable image.
- The build inherits all app-reserve, static RAM and fast-code gates unchanged. The real JieLi linker alone determines linked code-space savings; local host compilation is not a reliable indicator.
- Local regression tests include C-compiled dual-bus DSP, gain limits, sidechain bit-for-bit equivalence, precise bypass, detector low-end response and a complete synthetic FWSC ROM-bank carry-forward with CRC and allowlist checks.

## Corrected build order — 2026-10-20

This is the **BUILD_FIXED** revision of the FM-1_775 review-only source patch.
The original patch passed its 25 audio and bank tests but failed in the inherited
FM-1_773 builder with `STOP: 773 generated source fingerprint mismatch`.
The parent `beta87_dual_comp_controls.patch()` and `.shadow()` read the mutable
`TARGET_SHA` module setting. The first wrapper incorrectly replaced that
expected 773 digest with the final 775 digest **before** asking the parent
builder to authenticate its own intermediate source.

This revision temporarily restores the parent 773 hash **only while executing
its own patch/shadow transformation**, then always restores the 775 hash.
It never weakens either verification step, modifies the actual DSP, changes
bank offsets, or modifies ROM-bank/post-link checksum protection.
Five new tests exercise the original failure, real hash-pinned 772→773→775
forward and reverse transformations, state cleanup after failure, and the
production builder's use of the tested helper.

**30/30 offline tests pass**; full JieLi compile/link and the review-bundle
audit are still required before flashing. Keep FM-1_774 installed.

## Run (four Terminal commands)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta871_Compressor_Punch_Source_Patch_BUILD_FIXED.zip
python3 -m unittest discover -s tests -p 'test_beta871*.py' -v
bash ./scripts/build-beta871-comp-punch-macos.sh
```

When all checks pass, **upload** `hardware/ac791n/build/Beta871_CompPunch_Review_Bundle.zip`. If the original linker guard stops, upload `hardware/ac791n/build/Beta871_CompPunch_Resource_Diagnostic.txt`. An unrelated build traceback should be copied as text; do not flash.

### Important firmware version compatibility

Companion v0.14.25 recognises firmware up to **FM-1_774** and its sample compiler is intentionally pinned to 773→774. Don't use it to compile FM-1_775. After independent audit, a Companion compatibility update is needed before installing FM-1_775.

Keep FM-1_774 and the last performance-tested firmware available as backups. No installation approval or hardware CPU-timing claims are provided by this patch.
