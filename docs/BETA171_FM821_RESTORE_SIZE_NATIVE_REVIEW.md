# B171 — FM821 restore lease code-size recovery (source/native review only)

## Baseline and cause
Owner's exact B170 failed native-link resource receipt reports **349,568 B** linked app, **10,528 B** free static RAM, and only **2,400 B** app-to-BBD1 gap. The unchanged safety limits are **3,072 B** RAM and **4,096 B** BBD1 gap. **At least 1,696 B of actual native application size must be recovered before a firmware can be considered.** The CPU hot-path B164 optimisations remain protected and unchanged.

B171 branches from `feature/fm821-b170-restore-lease-native-review` and retains the original B170 C modules, tests, host codec, documented protocol and link-review script byte-for-byte. It adds separate B171 shadow C modules (no current hardware change) and a size experiment driven by the original B170 SHA-locked Mac linker and ELF guards.

## What changed
- `beta171_restore_lease_core.h`: unchanged lease logic, with `b170_revoke` explicitly out of line so 0x03/04/05/06 callers may share one copy.
- `beta171_restore_shared.h`: one out-of-line 20-byte BEGIN CRC decoder and one fail-closed lease-vs-physical-chord permission gate. All services use the same `b170_probe` and `b170_revoke` checks; no NOR writing is implemented in the helpers.
- `beta171_{abc,dx7,drum}_restore_service.c`: swaps in the shared BEGIN/permission helpers and unchanged `b170_idle`, instead of repeating decoding and lease decision code. All legacy bank ownership/backup, receiver, erase/program, verify/readback and existing protected functions remain in their respective C adapters.
- `beta171_restore_auth_service.c`: exact original B170 USB06 source except changed include, unique marker and shared-helper include. Original physical HOME+SELECT ARM and on-wire format unchanged.
- `scripts/beta171_fm821_restore_lease_size_review.py`: selects the separate source variants and reuses B170's pinned B164 source, four exact reversibility gates, genuine PI32V2 Mac native link and fixed RAM/BBD1 gap minimums. Review-only; emits NO FWSC and contacts NO device.

## Owner Mac commands (safe to run, do not flash)
```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b171-restore-lease-size-recovery
# If this branch already exists locally: git switch feature/fm821-b171-restore-lease-size-recovery
# then: git pull --ff-only origin feature/fm821-b171-restore-lease-size-recovery

python3 -m unittest discover -s tests/beta124 -p 'test_beta170_restore_lease_native_review.py' -q
python3 -m unittest discover -s tests/beta124 -p 'test_beta171_restore_size_review.py' -q
python3 scripts/beta171_fm821_restore_lease_size_review.py --source-only
python3 scripts/beta171_fm821_restore_lease_size_review.py --link-review
```

If the genuine native link passes **both** reserves, the B171 runner writes a clearly labelled `Beta171_FM821_Restore_Size_Native_Link_REVIEW_ONLY.zip` under the SHA-named `hardware/ac791n/build/beta171_fm821_restore_size_review/source-*/` folder. Upload for independent C/ELF/app-bin verification. Link success alone does **not** authorise firmware packaging or flashing.

If the reserve still fails, the inherited B170 fail-closed linker writes a `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` inside the B171 build folder (the name reflects inherited proven audit code). Upload that diagnostic ZIP or terminal STOP; do not adjust limit thresholds. Native link can only be performed on a Mac with the original JieLi toolchain; GitHub/host tests do not prove an on-device binary size.

## Original protected behaviour stays mandatory
All 20 distinct ordered restore targets, physical HOME+SELECT consent, manifest CRC, old-bank proof, one-bank-at-a-time write/verify/readback, timeout/abort, original drum sector whitelist, original six-voice FM/DSP/Timer5, original bank gap, FM821/Companion 1.3.11 installation and rollback are unchanged.

**Not implemented:** complete Companion 1.3.12 live scheduler, device plan display/meaningful batch authorisation UI, atomic power-loss recovery, FMUS performance fix, new firmware packaging or actual hardware writes. Real B171 size saving remains **UNMEASURED** until the owner's native link result is inspected. Never claim this passes the 4KB margin from C-source line count alone.


## Owner Mac native-link result — 19 November 2026

Owner ran B171 `--source-only` successfully, then resolved a Docker-daemon startup issue and executed the **genuine PI32V2 native link**. The existing B170 inherited resource gate stopped, correctly, before creating any firmware image:

| Metric | B170 baseline | B171 native | Change / requirement |
| --- | ---: | ---: | --- |
| Linked application | 349,568 B | **348,992 B** | **576 B recovered** |
| Free static RAM | 10,528 B | **10,528 B** | 3,072 B minimum, passes |
| Gap to BBD1 | 2,400 B | **2,976 B** | 4,096 B minimum, fails |
| Gap shortfall | 1,696 B | **1,120 B** | additional reduction required |

The source SHA-derived review folder starts with `source-67fee96ccffd68379473076b343d10c2bd26bfe2cac480b6792cbda7f43650ae`.
The inherited reporting label says `B170 NATIVE MEMORY` even though the link uses the **B171** source and the `beta171_fm821_restore_size_review` build folder. The STOP diagnostic archive is named `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` for the same reason.

**Status: SOURCE PASS; Mac native link completed, resource gate BLOCKED; NO FWSC; NO FLASH.** The linked ELF diagnostic ZIP has not yet been independently uploaded/reviewed in this continuation. Do not claim complete independent binary verification from terminal output alone. Next: inspect B171 ELF function/section contributions and target at least 1,120 B further savings without reducing reserves or dropping CRC, readback, original NOR ownership or physical consent.
