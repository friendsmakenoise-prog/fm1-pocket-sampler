# B173 — USB06 compact receiver pilot + external firmware/bootloader research

## Grounded B172 checkpoint
Owner-uploaded actual B172 JieLi BIN/ELF and guard receipt:
- FM821/B164 linked app 345,904 B and untouched running device + Companion 1.3.11.
- B170 349,568 B / gap 2,400 B; B171 348,992 B / gap 2,976 B; B172 348,752 B / gap 3,216 B.
- **Still 880 B short** of exact **4,096 B** minimum app-to-BBD1 gap (max app 347,872 B). 10,528 B static RAM remains free. Do not reduce either reserve.

## B173 limited source change (NOT a firmware package)
- Add `hardware/ac791n/project/beta173_restore_auth_service.c` — shadow of the B172 0x06 service; its HAL, real HOME+SELECT arming, header and original B172 bank adapters are unchanged.
- Compact frame parsing and switch dispatch using a single 7-bit/checksum scan, separate nibble validation and default invalid status. Preserve 0/4/12-byte payload commands, 20-item manifest, actual physical chord, 60-minute/120-second timeouts, order, nonce, original bank readback and exact 15-byte reply even on malformed 0x06 frames. It performs no NOR writes.
- `scripts/beta173_fm821_usb06_compact_review.py` selects only that shadow auth receiver, retaining exact B170-B172 source reversal, B164 parent C/native provenance and genuine JieLi PI32V2 link and protected 4-KiB drum bank / 3-KiB RAM budgets.
- `tests/beta124/test_beta173_usb06_compact_review.py` compiles **both** B172 and B173 actual USB06 receiver C implementations with mock hardware inputs and requires identical full wire reply transcripts for physical ARM, STATUS, START, ITEM, NEXT, ABORT, wrong nonce, non-7-bit, bad checksum, bad nibble, invalid index, truncated and overlong packets. No system USB/MIDI/NOR calls.

This is a *code size experiment only*: no promise of 880-byte saving without measured Mac native ELF. The SHA-addressed output and B170 inherited blocked-budget ZIP name may again show older B170 labels but the build directory is B173. Do not flash.

### Owner Mac commands (read-only)
```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b173-usb06-compact-receiver-review
# If already local, use git switch feature/fm821-b173-usb06-compact-receiver-review
# then git pull --ff-only origin feature/fm821-b173-usb06-compact-receiver-review
python3 -m unittest discover -s tests/beta124 -p 'test_beta173_usb06_compact_review.py' -q
python3 scripts/beta173_fm821_usb06_compact_review.py --source-only
python3 scripts/beta173_fm821_usb06_compact_review.py --link-review
```
Upload review ZIP under `hardware/ac791n/build/beta173_fm821_usb06_compact_review/source-*/`; if reserve fails, upload `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` *from that B173 folder*. No FWSC is created on either path.

## Read-only survey of other FM-1 firmware, 20 November 2026

**Goal is architecture ideas, not swapping flash layouts or third-party boot images during B173.**

1. [M-VAVE's FM1 Open](https://github.com/m-vave/fm1_open) uses GPLv3 application sources plus a binary JieLi/M-VAVE SDK under additional terms; its SDK Build.ps1 applies `-flto`, `-ffunction-sections`, `-fdata-sections`, `--gc-sections`, interprocedural allocation/optimisation linker flags. Potential experiment: **source-only, separate branch** compare `-Oz` for non-audio control code and toolchain-supported dead-code elimination or LTO on the *actual original FM821 source*. No copying proprietary SDK binaries or changing B164 audio/Timer5 before independent CPU profiling. Not compatible by simply linking the entire SDK into this app; the binary SDK and platform use a different flash budget/layout and licensing.
2. [Optimist](https://github.com/w0ts/optimist), based on [SLOOP](https://github.com/isod89/sloop-fm1)/[Felucca](https://github.com/hugelton/Felucca), has a modular configuration with a live per-module flash/RAM budget. Strong architectural inspiration for optional FM-1 build profiles, not evidence we can remove the existing fixed 16-pad drum data. [foma](https://github.com/konsumer/foma) likewise enumerates compile-time optional Bluetooth, USB audio, MIDI clock, etc. Keep required musical features and per-platform memory constraints transparent.
3. [m-bootloader](https://github.com/jvitkauskas/m-bootloader) is a real MIT-licensed clean-room replacement bootloader with checked app boot, recovery menu, keyheld USB ROM download and its own separate M-Flasher loader. Its first-party README describes hardware tests but also caveats for newer flash chips and legacy configuration compatibility. This is a *recovery path research subject*, NOT an 880B drop-in memory optimization. The boot area is separate from the app region, and the existing BBD1 bank starts at a fixed physical offset within app area. A smaller bootloader alone will not alter the BBD1 boundary or release app code budget.
4. [Felucca app.ld](https://github.com/hugelton/Felucca/blob/main/firmware/app.ld) exposes larger XIP and RAM/POOL regions using another flash data map; importing its linker script is **not** safe: our software has app-tail BBD1 and separate backup sectors whose offsets are part of the identity/protocol and safety contracts.
5. Investigate an independent, read-only boot-chip check before any future bootloader change, especially because newer FM-1 builds use UC25HQ80 flash as described in [m-bootloader's README](https://github.com/jvitkauskas/m-bootloader). Require full per-device *physical* backup, original boot/key/config preservation, reliable reset/recovery route and test of the exact flashed chip model, and explicit owner consent **separately from firmware installation**.

**Priority:** current 880B recovery from application code first; source-level compiler optimisations and optional module budgeting second; bootloader recovery research third. Never change the drum bank address, raw flash whitelist, original 4KiB gap or current installed firmware to make a review build pass.

## Owner B173 genuine Mac native result (21 November 2026)

Inspected owner-uploaded `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` and independently read its receipt and ELF/bin:

- Actual source SHA-256 `0862238780c7a424656ade400c802942e856f9594efcd4b86a20c6e248600d0c`; ELF SHA-256 `56f6d520c69067d4ac759394257c0088f543aaab6522217bded57bb5ce6206f7`; BIN SHA-256 `6994e77585600229ce453947a6e96a21a7d22edbab8a78f9e8b5ef57484684d1`.
- Linked application **348,768 B**, up **16 B** versus B172's 348,752 B. Fixed bank gap now **3,200 B**, **896 B short** of 4,096-B requirement. Static RAM free **10,528 B** (PASS); no firmware package.
- `b170_usb_service` grew to **1,292 B** versus B172 **1,268 B**. `b126_usb_service`, `stagebi_usb_service`, `bk11j_usb_service` sizes remain **2,246 / 1,030 / 550 B**, and `.ram_text` remains 10,572 B. New receiver rewrite does not meet B173's flash-saving objective.
- Outcome **DO NOT FLASH**; carry forward the smaller, functionally equivalent **B172** source as the best native size baseline. Other-firmware recovery and compiler ideas remain separate from bootloader replacement.
