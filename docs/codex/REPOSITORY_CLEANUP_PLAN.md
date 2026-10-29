# Safe repository decluttering — Codex implementation plan

**User request:** GitHub is extremely busy. Tidy it substantially while preserving the ability to build, test and recover the actual FM-1. **Never auto-delete on the basis of names alone.**

## Actual observed shape (2026-10-29, GitHub default branch)

- Root contained **206 entries**, including **124 README-prefixed files** and **28 `BETA*_OVERLAY.txt`** files. Directories: `FM1_BBoy_Companion_v1431_FM784_StageM_FIX2/`, `assets/`, `companion/`, `core/`, `desktop/`, `docs/`, `hardware/`, `sample_banks/`, `scripts/`, `tests/`, `third_party/`.
- Root `README.md` and `hardware/ac791n/README.md` still foreground early Beta 2.2 and do not reflect FM-1_793 hardware and Stages AP–AS. This should be fixed, preserving their historical context in a new archive/index.
- `scripts/` holds many `build-hardware-betaXX-macos.sh` and `build-betaXXX-...` scripts; `hardware/ac791n/tools/` includes many serial stage builders; `docs/` and root hold abundant obsolete-looking stage notes. `scripts/__pycache__/` and `companion/__pycache__/` are currently listed on GitHub; check tracked state and references.
- Root `.gitignore` currently lists `build/`, `.DS_Store`, `**/.DS_Store`; no comprehensive Python cache/venv/log rules. Extend carefully, not by ignoring authoritative source/test fixtures.

## Cleanup phases (perform non-destructively)

### Phase A — inventory and provenance

1. Run `python3 scripts/codex-repo-inventory.py --json docs/codex/repo-inventory.json` (read-only; writes only its requested *new report*). Also inspect `git ls-files`, `git status`, sizes, duplicates, test/dependency import graph, all `scripts/*.sh`, `hardware/ac791n/tools/*.py`, `companion/*.py`, `README` paths, binary artefacts and fixture references.
2. Identify the **only authoritative source/build chain** for the current hardware, plus firmware recovery tooling, pinned stock V15 and FM-1_793 images, stage AM/AR host tests and Stage AS asset code. Reproduce actual macOS JieLi link **before** deleting a single builder.
3. Classify each file as: `ACTIVE`, `REQUIRED HISTORICAL REPRODUCTION`, `REFERENCE / ARCHIVABLE`, `REGENERABLE`, `DUPLICATE`, or `UNKNOWN`. If uncertain, retain.

### Phase B — make a clean front door

1. Update root `README.md` with current build state, where to start, and link to Codex docs. Keep any substantial early history through archival links.
2. Create `docs/history/INDEX.md` with release/stage chronology, hashes or commit IDs, recovery checkpoints and canonical archived docs. Don't duplicate binaries into Git when storage/recovery is already externally handled.
3. Consolidate nearly duplicate root READMEs, root `BETA*_OVERLAY.txt` and old docs in a **staged archive** such as `docs/history/legacy-stages/`, preserving content and Git history via `git mv` when appropriate. Avoid blindly moving source files that build scripts rely on.
4. Introduce **one supported developer entrypoint** (`scripts/build-current-macos.sh`, for example) that dispatches to verified current implementation without silently rewriting or bypassing safety validations; retain referenced predecessor scripts until replacement is proven.
5. Extend `.gitignore` for `__pycache__/`, `*.pyc`, temporary logs/builds, `.venv/`, local host caches; don't ignore user-owned WAV/samples or the official stock source by accident.

### Phase C — remove only proven unused material

1. Provide the owner a **dry-run list of paths** and rationale in a PR. Separate pure source/docs cleanups from functional firmware changes.
2. Check exact file import/search references, auto-generated file names, shell `source` calls, dynamic imports and pipeline generation. Old shell scripts may call old Python modules by name even if no textual reference in the currently active files.
3. Only delete verified duplicate/reproducible outputs after confirming archived originals, SHA hashes and access to recovery inputs. Never delete sole user-provided sound banks, third-party dependencies, firmware fixtures, rollback images or full-flash backups.
4. Use Git commits/PRs for reversible deletion; no force push, mass Git history purge or `git clean -fdx`.
5. Run tests, linker, artifact-layout verification and a smoke test of Companion after each cleanup batch. If broken, revert that batch.

## Specific high-value cleanup candidates (not automatic deletions)

- Numerous top-level one-off `README_BETA*`, `README_Stage*`, `CHANGELOG_*`, `BETA*_OVERLAY` can be indexed and moved under `docs/history/` after checking references.
- Generated `__pycache__`, `*.pyc`, temporary reports, local `build/` and stray `.DS_Store` can be untracked/ignored after verifying they are not required source fixtures.
- Unused transient scripts and historical patch files **only** when every referenced build/test/recovery route is captured.
- Repeated self-contained Companion release copies vs active `companion/` and `desktop/` need actual diff/reference analysis before removing.
- Stage AS test fixtures include full `.fwsc` bytes; consider Git LFS or separately indexed reference artifacts later, but don't break reproducibility or lose stock/known-good images.

## Required deliverable from Codex

1. A short `docs/codex/CLEANUP_INVENTORY.md` listing active entrypoints, safe candidates, exact dependency checks and total bytes saved.
2. A distinct cleanup branch/commit set or PR, separate from firmware runtime changes.
3. A documented dry run and proof that supported Mac builds/tests still pass.
4. A clean root README explaining *current status*, safe run commands and where legacy files went.
