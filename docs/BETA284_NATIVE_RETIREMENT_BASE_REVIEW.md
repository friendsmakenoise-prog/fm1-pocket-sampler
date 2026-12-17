# B284 — Native CPU1 pad-retirement diagnostic base integration

**Status: REVIEW ONLY / NO FWSC / NO FLASH.**

This is the first authentic JieLi-native *base integration* step after B283 and the B282 RAM comparison, not a ready-to-install FM855 replacement.

## Why

The owner reported that touching a physical drum pad while the Overloaded project plays on FM855 can change DUAL CORE to SINGLE / WORK, followed by severe audio glitches. That is a measured hardware regression (TOT 6461 us / LATE232 / FLIP274), but does not identify the retirement source.

B254 wrappers protect raw NOR including read paths. The B276 verified rebase calls B265 flash-quiet at the guard's original b251_quiet call (0x0201f112), which may lead to SINGLE / WORK when retirement is safe but strict restart criteria are not clean. This is a **plausible specific source path**, not proof a physical pad press performs an FL_FAR read.

B283 R1 adds a proposed WORK/FLASH source label, alongside JOB/HALF/ACK/DIGEST/SEQ and safety/fault indicators, without changing fault handling. The original B283 R0 ZIP SHA-256 6776103cbf41b5fc247e5d83d9caadb6ca765b765a0de1f4fdc1d9d09127c686 passed integrity checks.

## What B284 actually builds

The script reuses the previously tested B275 native-compiler/linker workflow and its pinned B254 archive. It inserts the B283 R1 diagnostic transport and render sources **before** B275 drum-offload transform, links the actual modified FM846/B275 native base with JieLi's target toolchain, and checks B283 output symbols, worker sources, SRAM reserve and selected protocol guards.

It also compiles the revised B265 footer/guard-overlay source with host C syntax checks. This overlay is **not target-linked, rebased or packaged** in B284. B271 resonant-filter overlay is **not** linked. No FM855 candidate, no FWSC, no device changes, no flash authorization. Report explicitly says fm855_rebase_complete false.

## Mac commands

Run from a clean checkout; inspect git status before switching:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b284-native-retirement-source-gate
    python3 -m unittest discover -s tests -p 'test_beta284*.py' -q
    python3 scripts/beta284_fm855_retirement_native_review.py

If already on the branch locally, use git switch feature/b284-native-retirement-source-gate followed by git pull --ff-only origin feature/b284-native-retirement-source-gate.

The native runner requires the earlier exact B254 source/review ZIP and original B242 include directories, Docker and the JieLi pi32v2 toolchain. It should print an UPLOAD path ending B284_CPU1_RETIREMENT_NATIVE_BASE_REVIEW_ONLY.zip and either PASS or STOP. Upload even on STOP, preserving native compiler diagnostics. Do not unzip anything from the output over repo sources.

## Strict acceptance

A passing B284 base link does **not** prove that the actual FM855 rebase is correct, that WORK/FLASH is physically reachable, that six-FM or drums-only placement is better, that the worker meets 1 ms/5 ms limits, or that DSP is audibly stable. Before a new owner-approved physical trial, the exact native symbols must be audited, B265/B271 overlays compiled against B284 symbols, all hooks independently revalidated, preserved protected flash/rollback checked, and emulator timing/fallback exercises completed.

The eventual hardware test should isolate a single physical drum-pad press, record exact first retirement reason, and compare matched workloads against FM854 and FM850; no further stress run on unstable FM855 is required now.

References: BETA282_CPU1_TASK_PLACEMENT_REVIEW.md, BETA283_CPU1_PAD_RETIREMENT_DIAGNOSTIC_REVIEW.md, BETA276_FM854_DUAL_CORE_DRUM_REBASE_REVIEW.md.
