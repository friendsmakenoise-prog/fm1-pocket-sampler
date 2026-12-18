# B293 — Hardware-trial readiness inventory for CPU0 FM / CPU1 drums

**18 December 2026.** Review-only offline source and artifact inventory. NOT A NEW FIRMWARE BUILD. No device connection, USB/MIDI writes, firmware version change, Companion modification or flashing.

## Why move beyond the emulator?

The owner-uploaded B292 R4 review ZIP `B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip` SHA-256 `ae54285edc46ab23d3477ec7c7c9e6c3b9842720657c18ba9f7213728e3bab52` passed 3/3. Independently checked ZIP CRC and the hash of all three case logs.

- **Serial silent 32 blocks:** no CPU1 jobs, 0 first errors, zero nonzero audio samples.
- **CPU1 silent 32 blocks:** 128 actual mailbox sequence/ACK/joins, same stereo audio, FM and drum states, zero first failures and clean retirement.
- **CPU1 silent then flash-quiet:** again 128 ACKs; the native B265 flash-quiet returned 1, retired CPU1, reason changed to FLASH (2) before final test shutdown and AUDIO (3) afterward. No unexpected fatal audio fault and no trace-budget overflow.
- All three reproduce the exact B290 integrated native review image, SHA-256 `3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304`.

This is strong bounded correctness, **not** measured real-time physical performance. The older firmware's heavy-project crackling and intermittent STOP/SAVE/idle reset have not been demonstrated fixed.

## B293 preparation gates

The preflight runner re-opens, hash-pins and checks:
1. B288 genuine JieLi native ELF, 5,876 B free SRAM, 2,804 B above 3,072 B reserve, all seven CPU0 FM/Bass voice renders and 256 B drum-only CPU1 batch from the accepted native build.
2. B290 image's authentic 182,232 B parent plus 2,688 B B265 automatic-core and 228 B resonant-filter code, 9/9 exclusively changed CALL windows, and 166,820 B protected bank gap.
3. Actual B288 main source: 13 `b254_flash_guard()` calls from NOR wrapper source, the `FLASH SAVED` UI branch and B254 fail-closed CPU1 retirement/hold gate. The accepted B290 overlay contains B265 post-flash-restart policy, but the runner does **not** simulate that policy.
4. B292 exact 3/3 emulator logs: zero unexpected audio fault, silent output and 128 ACK/join per CPU1 mode, clean flash retirement.
5. **Exact FM854 rollback artifact** available locally, `FM854_Beta272_RESONANT_FAST.fwsc`, SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`. The previous untracked `scripts/b276/` folder may contain this source fixture; B293 reads it **without modifying, staging or deleting** anything. If absent/mismatched, preflight STOPs. Exact local presence is not proof that flashing rollback was attempted or that the device can accept it.

Importantly, the B290 executable still contains the native integration **placeholder `FM-1_994`**, which must not be mistaken for a complete FM855/Future device identity. There is no installable firmware package from B293. It does not rewrite the input application, nor does it assert that on-board project and NOR partitions will remain valid after installation. The exact UFW/JLFS wrapper and stock firmware bank bytes must be audited separately.

## Run on Mac

If clean, fetch and use this new branch:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b293-fm855-drum-only-hardware-trial-preflight
    python3 -m py_compile scripts/beta293_fm855_drum_only_hardware_preflight.py
    python3 -m unittest discover -s tests -p 'test_beta293*.py' -q
    python3 scripts/beta293_fm855_drum_only_hardware_preflight.py

If B293 branch already exists locally, switch to it and pull `--ff-only`. Do not clean `scripts/b276/`; it is a possible required pinned fixture. Exact B288, B290, B292 review archives must remain in their generated build folders, project build root, or Downloads. No substitution by matching filename but different SHA.

The runner prints the full path after `UPLOAD:` for

    B293_FM855_DRUM_ONLY_HARDWARE_TRIAL_PREFLIGHT_REVIEW_ONLY.zip

Upload the review ZIP whether PASS or STOP. A PASS means only *offline artifact and rollback inventory*. All device-specific risks remain unresolved.

## Do not bypass these next gates

Before authoring any new hardware firmware:

- Confirm Companion has complete drum ABC, synth DX7 and all projects backup, with an actual disposable restore acceptance.
- Audit the *exact* installable FWSC UFW/JLFS entry CRCs, preserved NOR flash-bank and journal contents, and CPU1 firmware identity/ABI; do not flash the raw B290 .bin or R/O ZIP.
- Preserve all voices, drum/sample tracks, reverse slice playhead, filters, FX, project compatibility and beta Companion protocol.
- Confirm natural B265 READY→PLAY auto-activation and clean post-FLASH re-activation (B292 only called flash quiet, not the entire SAVE→PLAY sequence).
- Plan direct hardware comparison of a **disposable backed-up light project** and the dense Overloaded project: measure CPU0/CPU1 render peaks, late/flip counts, audible pops, CPU footer and whether resets occur. No repeated SAVE attempts on valuable songs.
- Maintain exact FM854 rollback and an explicit user decision on **one exact SHA-pinned new firmware package**. A B293 PASS never authorises flash.

B293 is deliberately narrow: it ensures that the known-good emulator and native architecture evidence is intact before we proceed toward an actual, reviewable device image instead of another speculative firmware change.
