# B175 — Cold-path project-code size experiment (NO FWSC)

## Confirmed B174 native result

Owner-uploaded actual B174 Mac PI32V2 link ZIP contains ELF32, linked app, SHA-pinned generated C and blocked receipt. B174 application length **348,720 B**, free static RAM **10,544 B**, gap before the fixed original BBD1 bank **3,248 B**, leaving **848 B short** of mandatory **4,096 B** gap. B174 gained 32 B vs B172, and the real FM821 voice/Timer5 `.ram_text` is unchanged. The factory samples, NOR writer, original installed firmware, and Companion remain intact. **B174 is not flashable.**

Source SHA `736aee4b42921ffce0a91cf569ce55ea648cf7b14435c829c4ec2b272f91ca2b`; native BIN SHA `cc0b657147db880ce658a8e042d82f6380bab54649b162ea5f1b728e8a3e9d21`; ELF SHA `00879f86f7390d8fc57dbb29b6946c78ac6036bff73481d79ad4c319d8a26177`.

## B175 source experiment

**B175 starts from the smallest B174 baseline** (and B172's original USB handlers); no B173 receiver growth is carried forward.

The only additional modifications are **21 Clang `__attribute__((minsize))` function annotations** inside two *shadow* project-save/load codec files:

- `hardware/ac791n/project/beta175_bbp2_compact.c` — 17 cold BBP2 project encoding/decoding, compression and in-place rehydration helper functions.
- `hardware/ac791n/project/beta175_bb71_project_format.c` — four cold BBP1 project-format CRC/encode/decode/choose-latest functions.

The original `bbp2_compact.c` and `bb71_project_format.c` are preserved and no project format, CRC algorithm, backup policy, physical NOR writer, 20-item restore lease, device physical ARM, Timer5, six-voice FM render, sample audio or storage layout has changed.

The B175 script first regenerates and audits B174 from the exact owner-linked B164/FM821 source with SHA-locked provenance and all original four-service hard checks, then substitutes the two include filenames. It proves exact reversibility of those include substitutions and all 21 compiler attributes to the trusted original C file bytes. The original B170 JieLi Mac-native linker, 3,072 B RAM and 4,096 B BBD1 gap hard gates are unchanged. **No changes to `normal_loop`, `bb903_render_strip` or any other protected foreground/audio/display routine** (we specifically avoid treating source-only guard bypasses as optimisations).

**Purpose:** test whether the compiler can shrink less time-critical project/restore code without changing behaviour. The size difference is **UNKNOWN** until the real Mac link runs. If the compiler produces larger code, keep B174 rather than claiming a saving.

## Mac commands (no firmware flash or NOR access)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b175-cold-project-code-minsize-review
# If already local, use git switch feature/fm821-b175-cold-project-code-minsize-review
# followed by git pull --ff-only origin feature/fm821-b175-cold-project-code-minsize-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta175_cold_project_minsize_review.py' -q
python3 scripts/beta175_fm821_cold_project_minsize_review.py --source-only
python3 scripts/beta175_fm821_cold_project_minsize_review.py --link-review
```

The script stops immediately if it cannot verify its parent and shadow source, if the real native JieLi link fails, or if either RAM or BBD1 gap limit fails. If blocked, upload `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` from `hardware/ac791n/build/beta175_fm821_project_cold_minsize_review/source-*/`. The B170 label is inherited from the original trusted linker, but the generated source is B175. If both reserves pass, upload the read-only B175 native review ZIP. **Neither is a flashable firmware.**

Hardware-release blockers remain after any memory pass: meaningful physical batch consent UI and plan display, full Companion restore scheduler, interruption/recovery validation, and explicit separate owner hardware trial approval.


## Owner B175 PI32V2 native result — 21 November 2026

Independently inspected owner-uploaded `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` (inherited trusted auditor label), including generated C, linked BIN, ELF32 and full resource receipt.

| Actual resource | B174 | B175 | Change |
| --- | ---: | ---: | ---: |
| App size | 348,720 B | **348,240 B** | **−480 B** |
| Gap to original BBD1 | 3,248 B | **3,728 B** | **+480 B** |
| Shortfall versus protected 4,096 B | 848 B | **368 B** | **−480 B** |
| Static RAM free | 10,544 B | **10,544 B** | 0 B |
| `.ram_text` | 10,572 B | **10,572 B** | 0 B |

SHA-256 of generated source `08063d961d7951b8d9ea97d1400769a26f9bce7805ced3a383aec345e65f73f7`; native app `9313f9b555780f06faaca9c39e6844a43afca9414ae81a8e0193311d78692c1f`; ELF `dce3330d83e14e5c0991b5ea1e0f5a7c7c7d0f4c69db363244841ee8ebcb70a1`.
In B175 ELF, `bb_fm_render` remains 4,492 B and `b170_usb_service` remains 1,156 B; `bb71_restore_snapshot` is 2,942 B and `bbp2_decode_to_sections` 1,106 B. Original Timer5 fast SRAM section remains 10,572 B. The decoded app SHA matches the native receipt's `native_source_sha256` and app byte count; the source artifact and ELF have independently valid SHA and parsable ELF32 sections.

**Verdict: strong code-size gain, but B175 fails its original 4,096-B app-to-bank reserve by 368 B, correctly STOPped; NO FWSC / DO NOT FLASH.** B175 is the smallest audited link so far and is the recommended baseline for B176.
