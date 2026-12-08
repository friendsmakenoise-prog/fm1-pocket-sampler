> **Historical integration branch.** Current development and owner-tested status: [CURRENT_STATUS.md on active branch](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/blob/feature/fm831-gates-stretch-209/docs/CURRENT_STATUS.md). FM793 and FM808 references below are historical; all safety rules remain binding. Confirm actual installed firmware with owner.

# FM-1 B-Boy Edition — instructions for coding agents

**Read `docs/codex/START_HERE.md` and `docs/codex/ENGINEERING_HANDOVER.md` before touching firmware or Companion code.** For the currently requested task, read `docs/codex/CODEX_TASK_PROMPT.md`, `docs/codex/ACCEPTANCE_TESTS.md`, and `docs/codex/REPOSITORY_CLEANUP_PLAN.md`.

## Non-negotiable hardware safety

- This repository targets the **user's physical M-VAVE FM-1 (JieLi AC791N/WL82)**. This is not a generic emulator. Erroneous firmware previously caused a boot failure and required recovery.
- **FM-1_793 historically booted/played normally on the actual device**, confirmed by the owner on 2026-10-29 after restoration through M-UPGRADE. Retain it as a historical recovery reference; use the active checkpoint for functional baseline. Its original Stage AH release was REVIEW-ONLY; the successful recovery does **not** retroactively approve its experimental VM/journal writes.
- **FM-1_795 failed to boot when installed**; the owner recovered by reinstalling FM-1_793. **FM-1_794, _795 and _796, and all new experimental images are NOT APPROVED TO FLASH.** Stage AR/FM-1_796 is internally valid, not hardware-proven. Repartitioning/relocated `cfg_tool.bin`/shortened JLFS area is suspected but root cause remains **unknown**.
- Never flash, erase, run hardware-writing SysEx, enable an NOR writer, or initiate any device-side destructive test without the owner's fresh explicit approval **for the specific image and action**. Never confuse successful compilation, package CRC validation, or host simulation with hardware approval.
- Leave destructive BBX1/SFC/VM write gates **compiled OFF** until (a) boot layout is understood and tested using an agreed recovery procedure; (b) storage ownership is independently established; (c) old audio/project data is backed up and recoverable; (d) project/transport/nonce/CRC and interruption guards are tested; and (e) owner explicitly approves a narrowly scoped hardware test.
- Manufacturer-managed VM region is approximately `0x93000..0xE8FFF`. Existing experimental project journal at `0xA0000..0xA3FFF` **overlaps OEM VM**. This journal once persisted a project on the user's hardware (FM-1_790), but **do not treat it as safe**. Do not re-enable it; preserve current device data, and design an ownership-safe replacement with migration/backup.
- `0x80000..0x92FFF` Sample A slot is a **proposed repartition** in review-only images, not certified free space on FM-1_793. Never write it on that historical firmware or any firmware lacking proven ownership.
- Keep original official M-VAVE V15 firmware and verified full-flash recovery dumps untouched; never put their only copy at risk. M-UPGRADE OTA USB mode was observed as `4d4a:4155` and used to recover the instrument. The owner has an Ubuntu QEMU VM and JieLi unbricker tools as fallback.

## Development approach

- Work on a **new Git branch**. Inspect the actual current repo and `git status` before changing anything. Make clean, reviewable commits; no destructive Git history rewriting.
- **Implement working functionality, not endless staged audits.** User explicitly wants A/B/C live swaps, individual drum-pad swaps, `.syx` FM bank changes, bass banks and reliable project/audio backups. Fix the demonstrated boot-layout regression as a prerequisite; do not paper over it by skipping verification.
- Reuse existing source: BBX1 transport/receiver, Stage AM transaction engine, Stage AP integration tests, Stage AQ/AR firmware bridge, Stage AS Companion asset staging and the earlier project-sync/proven hardware code. Do not reinvent transport or drop working functionality.
- Prioritise correct, robust **device-side** functionality; aesthetics/retro redesign and longer/flexible sample pools are deferred. Keep current on-device UI/control/LED behaviour unless the task requires a minimal change.
- For every change, show clear status: `HOST TESTED`, `JIELI LINKED`, `PACKAGED REVIEW ONLY`, or `PHYSICAL HARDWARE VERIFIED`. Never use `flashable` as a synonym for `builds`.
- Test actual linked ELF/app limits, image integrity, original A/B/C sound preservation, boot layout, flash ownership, USB operation, audio timing, and interruption recovery. Do not silently relax safety tests to achieve a PASS.
- On failures, stop the unsafe part, document the exact blocker and implement the largest *safe* functional portion possible; don't claim tasks done based solely on fixtures/mocks.
- Preserve manufacturer's boot/recovery/USB updater identity, sample sounds, 27-key controls, sequencers, FX, project sync and sound. Never change release identity strings blindly; historical source linker emits `FM-1_994` identities that the packager promotes.
- Firmware is compiled using the actual macOS JieLi `pi32v2` toolchain/Docker, on the owner's Mac. Tests on other systems are helpful but not equivalent. Never invent successful hardware results.

## Repo hygiene / cleanup

- The repo has a large number of historic `README_BETA*.txt`, `BETA*_OVERLAY.txt`, build scripts, generated reports and test fixtures. **Do not bulk-delete these.** Map build imports, dynamic references, entrypoints and recovery dependencies first. See `docs/codex/REPOSITORY_CLEANUP_PLAN.md`.
- `build/` is ignored by `.gitignore`; verify tracked/generated status rather than assuming a directory is expendable. Some historical binaries, vendor dependencies, sample packs and patches may be required for reproducible builds or recovery.
- Create a non-destructive cleanup inventory, propose archive moves with a dry-run diff and staged commits, then remove only provably unused material. Preserve Git history; keep a clearly identified reproducible baseline and README entrypoint.
- **Never run** a blanket `rm -rf`, `git clean -fdx`, `git reset --hard`, or repository history rewrite. Don't remove user projects, sound banks or backups.

## Definition of success for each feature

- Real hardware proof requires owner's explicit authorisation and a device test of playback and persistence over power cycle. Host tests, mocked USB and packaging tests must be labelled as such.
- Every proposed device write must check proper region ownership, actual verified backup containing audio, project eligibility, stopped transport, bounded erase/program, checksum/nonce/order, power-cut recovery and readback after commit. A failed partial swap must not expose corrupted audio.
- Each device swap preserves chops/steps/mutes/FX/tempo and relevant mappings, unless the user explicitly approves a documented migration.
- Summarise changes, tests run, unresolved risks and exact next human action in plain English. No automatic hardware flashing.
