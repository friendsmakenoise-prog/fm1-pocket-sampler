# B176 — Restore project snapshot cold-code size experiment (REVIEW ONLY)

## Exact parent measurements from owner's uploaded B175 ELF/BIN

B175's actual link using native JieLi PI32V2 is **348,240 bytes** (B174 348,720), a further **480 B recovery**. The app gap to original BBD1 is **3,728 bytes**, with **368 bytes remaining to the exact hard 4,096-byte limit**. Static RAM free **10,544 B**, well above the unchanged minimum **3,072 B**.

Owner B175 artifact SHA-256 (21 November 2026):
- source: `08063d961d7951b8d9ea97d1400769a26f9bce7805ced3a383aec345e65f73f7`
- linked app BIN: `9313f9b555780f06faaca9c39e6844a43afca9414ae81a8e0193311d78692c1f`
- linked ELF32: `dce3330d83e14e5c0991b5ea1e0f5a7c7c7d0f4c69db363244841ee8ebcb70a1`

The `bb_fm_render` symbol is 4,492 bytes, `b170_usb_service` 1,156 bytes, `bb71_restore_snapshot` 2,942 bytes. `.ram_text` stays 10,572 bytes. Native marker and parent B164/FM821 validation remain mandatory. **B175 is NOT flash approved, even though the linker succeeded.**

## B176 isolated source change

B176 branches from the proven smaller **B175**, retaining:
- The B170-B174 physical HOME+SELECT restore ARM, bounded 20-item plan, protected BBD1 offset and original 4-KiB gap, original 0x03/0x04/0x05 NOR writers, old-bank CRC, backup/readback checks.
- B175's exact 21 `minsize` annotations on BBP1/BBP2 save/load and project-compression codecs, which gained 480 B on the real owner Mac link.
- The original B164 FM821 audio path, Timer5 ISR and LCD scheduler, unchanged in source and protected by inherited SHA/path guards.

Adds **one new shadow file** `hardware/ac791n/project/beta176_bb71_stage_d.c` that is byte-for-byte the B175/ B164 `bb71_stage_d.c` *after removing exactly 17 Clang `__attribute__((minsize))` annotations*, focused entirely on cold project snapshot pack/unpack, validation, take and restore. **No change to project structure, project bytes, copy/restore logic, timing or bank erases**. The `bb71_restore_snapshot` function was measured at 2,942 B on B175's actual ELF; size shrink is a hypothesis, not a claim. Cold-path performance still needs testing before release.

`scripts/beta176_fm821_snapshot_cold_minsize_review.py` reuses B175's exact SHA-pinned parent project codec + all B170-B174 USB/backup/hardware writer/Timer5/audio guards, the genuine owner Mac native linker, and unchanged RAM/BBD1 resource safety gates. It changes only the include `bb71_stage_d.c` -> `beta176_bb71_stage_d.c` after B175's existing four USB and two codec includes, and verifies exact source reversal. **No FWSC, device, USB, MIDI, physical writes or NOR access**.

## Mac commands (source and native review only)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b176-snapshot-cold-minsize-review
# If this branch already exists locally, use git switch feature/fm821-b176-snapshot-cold-minsize-review
# followed by git pull --ff-only origin feature/fm821-b176-snapshot-cold-minsize-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta176_snapshot_cold_minsize_review.py' -q
python3 scripts/beta176_fm821_snapshot_cold_minsize_review.py --source-only
python3 scripts/beta176_fm821_snapshot_cold_minsize_review.py --link-review
```

If native link fails or either reserve fails, the unchanged original B170 budget assessor outputs `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` **inside B176's own content-addressed build folder** `hardware/ac791n/build/beta176_fm821_snapshot_cold_review/source-*/`. That does not mean the B170 code was linked; B170 refers to the original trusted assessor. Upload the new ZIP for independent source/ELF comparison.

If both reserves pass, it only yields `Beta176_FM821_Snapshot_Native_Link_REVIEW_ONLY.zip`, **not a flashable image**. Before any device update: verify flash bank ownership, backup/snapshot recovery, power-loss and physical consent UI plus full Companion scheduler, evaluate save/load performance, independent ELF comparison, and get separate explicit owner approval. Always retain original installed FM821 and the 4-KiB minimum gap.
