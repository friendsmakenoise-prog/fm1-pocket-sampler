# B177 — FM821 ROM-light drum architecture (READ-ONLY EXPERIMENT)

## What we verified from the OWNER'S exact B176 linked C/BIN/ELF

- Owner-linked B176 application: **347,152 B**, gap before protected BBD1 **4,816 B** (720 B above mandatory 4,096), static free RAM **10,592 B**.
- The **16 immutable factory u-law samples embedded in app code** total **188,498 B**, with exact symbol identities, lengths, mixed 12/16/24 kHz rate table and non-identity physical key map verified from owner-supplied native C.
- Their SHA-256 values are independently pinned in `scripts/beta177_fm821_rom_light_core.py`, and its exact B176 parent source SHA-256 is `b3203dd6533f37059a6b08455bc0a308867ce9346312125c568c6abdc3d2e8e5`.
- The ROM samples live in *application XIP flash*, not ~184 KiB allocated static RAM. Removing them does NOT add 184 KiB of physical flash capacity or extend RAM.
- The replacement `BBD1` image is still **229,376 B at 0x5A000–0x91FFF**, part of JLFS `app.bin`. It is **NOT a separately bootloader-independent user region**. B124 boot mount validates all 16 slots/CRC; when it fails, current firmware retains the 16 embedded ROM voices. B126 physical bank writer unmounts to ROM before first erase. Intermediate writes can invalidate app CRC; power-cut recovery is unproven.

## Implemented: B177 fail-closed ROM-light native SIZE pilot

New branch from B176 only; existing C, bootloader, BBD1 geometry and Companion all remain UNTOUCHED. The **only new application C candidate transform** is:

1. Remove the 16 original, SHA-pinned, full-sample `BB_DRUM_*` C definitions with their compile-time length assertions;
2. Declare **one 2-byte neutral `bb177_silent_sample[2] = {127u,127u}`** and alias the original 16 symbol names to it. Real `BB420_ULAW_DECODE[127]` is **exactly 0**, independently asserted by the source verifier;
3. Set all 16 *default mutable* `BB_SAMPLE_LENGTH` values to **2 frames** (safe for the existing `idx+1<frames` interpolator). Once a valid BBD1 bank boots, the **UNCHANGED** B124 mount overwrites all pointers and lengths with real bank audio;
4. Keep the original 16 sample-rate entries, drum-pad/key order, drum playback/render functions, original BBD1 mount, ROM pointer capture for safe unmount, B126 live NOR receiver, 20-item restore lease, FM synth, Timer5, LCD scheduling, project format and all protected source/flash-memory gates **byte-exact**.

The generated B177 candidate source has no independent recovery code. If BBD1 is missing/invalid **the device's drum pads are intentionally SILENT**, rather than playing old factory sounds. The rest of the synth/sampler code is unchanged. A silent fallback is a valid *research prototype*, NOT sufficient for real-device installation. Current B126 receiver still requires a **valid existing bank to BEGIN**, so it cannot independently provision an empty unit: this is a RELEASE-BLOCKING dependency.

`beta177_fm821_rom_light_core.py` validates all 16 original ROM bytes, per-pad SHA, lengths, pointer order, rates, `127u` neutral decode, startup capture/mount, one exact original native SHA, and strictly reversible source transformation. It refuses anything outside this exact original B176 source.

`beta177_fm821_rom_light_native_review.py` delegates native work to the **actual B176 SHA-pinned B170 original JieLi PI32V2 linker** and unchanged **4,096-byte BBD1 gap + 3,072-byte RAM** gates, and emits a read-only source/ELF/BIN/JSON review ZIP **only**; NEVER an FWSC.

**Native linked byte savings have NOT been measured yet.** The 188,498 B figure is the original raw source sample payload, *not a promise* that the linked binary shrinks by exactly that number. If native link fails, inspect the STOP diagnostic, never force it.

## Implemented: offline factory drum kit recovery archive exporter

`scripts/beta177_fm821_export_factory_drum_archive.py` accepts the exact B176 `Beta176_FM821_Snapshot_Native_Link_REVIEW_ONLY.zip` and creates a **new, non-overwriting** 16-pad factory `.bbdk` through existing `companion/bboy_beta124_drum_bank.py` `Kit.save` and verifies `Kit.load`. It requires source and all 16 sample hashes and asserts the exact original key-to-voice and sample-rate maps.

**No factory audio is committed to the public GitHub repository.** The user retains the kit alongside their other Companion recovery files. It is a factory-*sound* archive, **not** a backup of the user's installed custom drum bank, current project or entire NOR flash. It is NOT a `.fwsc` and has no device write path. The current Companion one-button recovery process is NOT yet integrated with this archive.

The owner-uploaded B176 native C already allowed an independent offline factory archive to be generated and checked outside GitHub. Its 16 samples contain **188,498 bytes** of u-law data. A factory BBD1 image could be constructed separately from the kit, but it still cannot safely live-program a blank/invalid app-tail bank using today's original receiver or stock bootloader.

## Owner Mac commands — REVIEW ONLY

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b177-rom-light-architecture-review
# Existing local branch: git switch feature/fm821-b177-rom-light-architecture-review
# then git pull --ff-only origin feature/fm821-b177-rom-light-architecture-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta177_rom_light_review.py' -q
python3 scripts/beta177_fm821_rom_light_native_review.py --source-only
python3 scripts/beta177_fm821_rom_light_native_review.py --link-review

find hardware/ac791n/build/beta177_fm821_rom_light_review -name '*.zip' -print
```

Expected native artifact (if link and original memory gates pass):
`Beta177_FM821_ROM_Light_Native_Link_REVIEW_ONLY_DO_NOT_FLASH.zip` under `hardware/ac791n/build/beta177_fm821_rom_light_review/source-*/`. Upload for independent actual app/BBD1/RAM/symbol audit. If the original resource gate instead fails, the inherited blocked diagnostic has the historical B170 filename within B177 folder.

Optional **separate offline factory-kit extraction**, using the existing B176 native ZIP already on the owner Mac and a NEW output filename:

```bash
python3 scripts/beta177_fm821_export_factory_drum_archive.py \
  --native-zip "/path/to/Beta176_FM821_Snapshot_Native_Link_REVIEW_ONLY.zip" \
  --out "$HOME/Documents/BBoy_Original_16_Drums_Recovery.bbdk"
```

## B177 release-blocking recovery design — NO device trial until resolved

1. **Project/user-kit preservation**: back up the currently installed custom 16-pad BBD1 (full **229,376 B**, with independent CRC/readback, metadata and per-pad IDs) and all ABC/DX7/project/FX state. The factory `.bbdk` does not substitute for this user backup.
2. **Bootloader-managed app CRC**: writing `0x5A000..0x91FFF` may corrupt JLFS app CRC while interrupted. Removing ROM sounds does NOT solve this and can leave a unit with neither a bootable app nor drums. Investigate recovery via a known compatible full image/loader, or an *independently safe* new bank layout with enough physical flash—not by lowering the original memory gap.
3. **Provisioning/blank bank**: original 0x05 B126 writer requires an existing valid BBD1 before BEGIN, so a new unit with no bank cannot be initialised using only this receiver. This is an explicit **STOP** to claiming the recovery archive can reinstall the sounds in the current protocol.
4. **User-visible physical consent, authentication, backup/retry/power-loss**: current B176 lease and Companion 1.3.11 job remain experimental; zero assumptions that a new `.bbdk` installer is ready.
5. **Software behaviour & CPU**: measure actual drum playback from BBD1, missing/corrupt BBD1 mute state, boot latency, audio FMUS polyphony, project save/load and USB batch restore after isolated on-device consent and recovery approval.
6. **Licensing**: keep original factory audio only in owner-derived recovery files until distribution rights are explicitly established. Do not commit original PCM/u-law blobs to a public GPL code tree by default.

**Decision rule:** If B177 native app genuinely shrinks by a meaningful amount and controls remain intact, use it as an *architectural proof*. Keep **B176** as the verified memory-pass and original sound fallback reference. Further release work must design a safe, independently recoverable BBD1 provisioning path first. Never flash this B177 ROM-light lab build.


## Owner B177 native PI32V2 linked ELF — 21 November 2026

**Independent read of owner-uploaded** `Beta177_FM821_ROM_Light_Native_Link_REVIEW_ONLY_DO_NOT_FLASH.zip` (four members: 371,674-B generated source, 158,656-B native app, 199,448-B ELF32, 2,570-B receipt) establishes:

| Actual native metric | B176 | **B177** | Delta |
| --- | ---: | ---: | ---: |
| Application `.bin` | 347,152 B | **158,656 B** | **−188,496 B** |
| Application-to-original BBD1 gap | 4,816 B | **193,312 B** | **+188,496 B** |
| Above mandatory 4,096-B BBD1 gap | 720 B | **189,216 B** | +188,496 B |
| Static RAM free | 10,592 B | **10,592 B** | 0 B |
| SRAM `.ram_text` | 10,572 B | **10,572 B** | 0 B |
| ELF `.text` | 336,112 B | **147,616 B** | −188,496 B |
| ELF `.data` / `.bss` | 468 B / 87,232 B | **468 B / 87,232 B** | 0 B |

The **188,498 original ROM source sample bytes** were actually represented by 16 separate ELF `BB_DRUM_*` symbols in B176. B177's actual ELF contains **none** of those 16 original ROM array symbols, and it has **one 2-byte** `bb177_silent_sample` symbol in `.text`. Thus the net 188,496-B saving exactly equals replacing the 188,498 ROM sample payload with 2 bytes. B177 keeps 16×2 frame-length defaults and all original pointer labels through `#define` aliases. B177 C source markers remain **source-only comments**, not linked app identity strings. The **FM-1_994** linked identity occurs exactly twice; the inherited B174 restore USB marker occurs exactly once.

Native ELF relevant function sizes: `b124_drum_boot_mount` 126 B, `b126_usb_service` 2,252 B, `b170_usb_service` 1,156 B, `bb71_restore_snapshot` 1,930 B, `bb_fm_render` 4,480 B; `.ram_text` 10,572 B. These observations confirm **presence and section placement**, not hardware behaviour or restore/provision correctness.

Independent archive byte SHA-256:
- Generated ROM-light source `77a71ab2601c631e24bc698f527519ae3946a305a58693182075df50b0b5c279` — matches receipt `native_source_sha256`.
- Linked native app `f71b5eb2f4ebc138293394d0421d594abbab737239d9bdeaa8b819e1081d8392` — matches `native_app_sha256`.
- Linked ELF `a965adb9ad55e15b76ffc8b355ecaf541cf50a94fdf7996a7d0af61009b3ee92`.
- Review receipt `ff092661847889a8111575f82345547cd68129eb8761ca79c3376c2ec59c6518`.

Owner's independent original factory `.bbdk` archive was also reopened: exactly **17 ZIP members** (manifest + 16 voices), **188,498 B** uncompressed u-law samples, all 16 sample hashes match their manifest, archive SHA-256 `e4fe45b8779147de57b36e414f1c1d4bd9e7643aa44d0554df61178b904899bf`. This does **not** back up the device's current user-customised BBD1 or prove on-device bank re-provisioning.

**Status: native linker passed and BOTH hard memory reserves PASSED, but FLASH APPROVAL = FALSE, FWSC GENERATED = FALSE, DEVICE TESTED = FALSE.** The live B126 USB05 bank writer **requires a pre-existing valid BBD1**; B177's empty/invalid bank leaves drums **silent**. App-tail bank writes can invalidate the stock JLFS app CRC while interrupted; recovery is unproven. The next engineering priority is an independent bank provisioning/recovery procedure with user-kit preservation, NOT more code-size optimisation or a B177 firmware update.

**Safety decision**: B176 remains the baseline for any approved real hardware trial; B177 remains ROM-light *architecture proof* only. DO NOT FLASH, even though it fits.
