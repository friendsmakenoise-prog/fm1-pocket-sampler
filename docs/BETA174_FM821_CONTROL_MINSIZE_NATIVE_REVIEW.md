# B174 — isolated control-function `minsize` review after B173 native regression

## Exact owner Mac resource evidence

On 21 November 2026, an independently inspected owner-uploaded B173 native diagnostic ZIP contained the complete linked source, ELF, app BIN and B170 inherited stop receipt. The source SHA-256 is `0862238780c7a424656ade400c802942e856f9594efcd4b86a20c6e248600d0c`, ELF SHA-256 `56f6d520c69067d4ac759394257c0088f543aaab6522217bded57bb5ce6206f7`, and BIN SHA-256 `6994e77585600229ce453947a6e96a21a7d22edbab8a78f9e8b5ef57484684d1`.

| Actual native linked | B170 | B171 | B172 | B173 |
|---|---:|---:|---:|---:|
| Application bytes | 349,568 | 348,992 | **348,752** | 348,768 |
| Gap before protected BBD1 | 2,400 | 2,976 | **3,216** | 3,200 |
| Shortfall from REQUIRED 4,096 B | 1,696 | 1,120 | **880** | 896 |
| Static RAM free | 10,528 | 10,528 | 10,528 | 10,528 |

B173's new USB06 switch increased the receiver from 1,268 to 1,292 B. It passed functional host differential tests but added 16 B to the actual application. **B174 branches from the smaller B172 source, not B173.** The hard **4,096-B app/BBD1 gap**, **3,072-B free static RAM**, BBD1 offset and legacy flash ownership/readback must remain intact. The actual B174 saving is *unmeasured* until the owner performs native JieLi link.

## Hypothesis: per-function minimum-size compilation instead of source rewriting

A read-only examination of M-VAVE FM1 Open's SDK `Build.ps1`, Optimist/Felucca and foma indicated dedicated size/tuning compiler and modular builds. Do **not** import the third-party bootloader, binary SDK, linker layout, or rewrite the audio engine to address B172's 880 B gap.

B174 adds *shadow files only* under `hardware/ac791n/project/beta174_*`:
- `beta174_restore_lease_core.h`: exactly B171's lease core and state transitions with Clang `__attribute__((minsize))` on its control helpers; no edits to logic.
- `beta174_begin_shared.h`: B171's packet CRC/physical permission helpers, both marked minsize; identical wire semantics and anti-forgery rules.
- `beta174_restore_shared.h`: B172's actual-device ACK observer, marked minsize; no edits to state machine.
- `beta174_restore_auth_service.c`: B172's original smaller USB06 receiver, marked minsize; identity marker and includes updated. The B173 switch regression is **not** carried forward.
- `beta174_{abc,dx7,drum}_restore_service.c`: B172’s exact protected NOR service bodies, marked minsize **only for the high-level USB control function**, not erase, program, audio mixer, timer or physical HAL functions.

The native build script `scripts/beta174_fm821_control_minsize_review.py` requires every shadow file to reverse byte-for-byte to its trusted B172 predecessor by removing only the new attributes, marker and header names. It delegates to the existing source SHA-locked B164/FM821 parent and the original B170/B171 **genuine Mac PI32V2 linker** and hard reserves. Regression tests compile the actual lease core with Clang and check transition behaviours.

**Compiler compatibility caveat**: the local host Clang 17 accepts `__attribute__((minsize))`, but the owner's JieLi PI32V2 Clang support and actual resulting size have NOT been established. If unsupported, the native build must STOP; never suppress compiler warnings or alter reserve thresholds to force a link.

## Owner Mac commands (safe / non-flashable)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b174-control-minsize-native-review
# If the branch already exists locally:
# git switch feature/fm821-b174-control-minsize-native-review
# git pull --ff-only origin feature/fm821-b174-control-minsize-native-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta174_control_minsize_review.py' -q
python3 scripts/beta174_fm821_control_minsize_review.py --source-only
python3 scripts/beta174_fm821_control_minsize_review.py --link-review
```

Upload `Beta174_FM821_Control_Minsize_Native_Link_REVIEW_ONLY.zip` from `hardware/ac791n/build/beta174_fm821_control_minsize_review/source-*/` **only** if the real native linker and BOTH resource gates pass. If either hard memory gate fails, upload `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` from the **B174** folder; the archive retains the inherited B170 name because the original trusted auditor emits it.

NO FWSC, firmware installation, device write or NOR operation is performed by this review. Even a size-gate pass is NOT approval for a hardware trial: one-copy NOR restore still needs consent UI/plan display, completed Companion scheduler, recovery/power-loss audit and explicit owner permission. The working FM821 remains installed.

## Bootloader path — separate research

[m-bootloader](https://github.com/jvitkauskas/m-bootloader) offers genuine open-source FM-1 recovery (checked start, physical recovery keys and ROM download mode) but is not an 880-B drop-in recovery: it occupies a different flash region and would require separate chip-ID, boot/key/CFG backup, recovery compatibility and per-firmware hardware validation. Do not install it during B174.


## Owner B174 genuine JieLi native link — 21 November 2026

Reviewed the owner-uploaded blocked-budget ZIP with exact B174 generated source, link BIN, ELF and receipt.

| Metric | B172 (previous best) | B174 |
| --- | ---: | ---: |
| Linked app size | 348,752 B | **348,720 B** |
| Gap to original BBD1 | 3,216 B | **3,248 B** |
| Shortfall to original hard 4-KiB reserve | 880 B | **848 B** |
| Free static RAM | 10,528 B | **10,544 B** |
| `.ram_text` | 10,572 B | **10,572 B** |

B174 source SHA-256: `736aee4b42921ffce0a91cf569ce55ea648cf7b14435c829c4ec2b272f91ca2b`; native app SHA-256: `cc0b657147db880ce658a8e042d82f6380bab54649b162ea5f1b728e8a3e9d21`; ELF SHA-256: `00879f86f7390d8fc57dbb29b6946c78ac6036bff73481d79ad4c319d8a26177`.

ELF32 `.text` = 337,680 B, `.ram_text` = 10,572 B, `.data` = 468 B, `.bss` = 87,280 B. The original FM synth `bb_fm_render` remains 4,492 B and Timer5 SRAM-code size did not change.

Size-only annotation did reduce `b170_usb_service` to **1,156 B** (B172: 1,268 B), but other code-generation effects offset most of that reduction, leaving a real **32-byte net app saving**. This is a useful negative result for broad attribute-only attempts.

**Verdict: native linker passed, hard BBD1 gap FAILED closed, NO FWSC, DO NOT FLASH.** B174 is now the smallest audited native-linked B170–B174 candidate, but remains 848 B over budget. Further source/format changes require an isolated new branch, independent offline tests, native link and complete flash/CPU/performance guards.
