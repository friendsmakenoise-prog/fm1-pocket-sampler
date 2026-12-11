# START HERE — FM-1 B-Boy Codex handover

**Historical snapshot:** 2026-10-29. Read [CURRENT_STATUS.md](../CURRENT_STATUS.md) first for the current branch, native/physical status, and command. The following steps are historical, not today's task. **Repo:** `friendsmakenoise-prog/fm1-pocket-sampler` (`main`), private. **Mac working tree:** `~/Documents/GitHub/fm1-pocket-sampler`. **Physical device:** M-VAVE FM-1, AC791N/WL82. **Then-installed known-working firmware:** `FM-1_793` (user-confirmed restored after `_795` boot failure).

## Reading order

1. Root [`AGENTS.md`](../../AGENTS.md): mandatory safety and development rules.
2. [`ENGINEERING_HANDOVER.md`](ENGINEERING_HANDOVER.md): detailed product features, history, exact storage/transport design, project architecture, source entrypoints, failure details.
3. [`ACCEPTANCE_TESTS.md`](ACCEPTANCE_TESTS.md): shipping criteria and status distinctions.
4. [`REPOSITORY_CLEANUP_PLAN.md`](REPOSITORY_CLEANUP_PLAN.md): inventory / archival / deletion rules.
5. [`CODEX_TASK_PROMPT.md`](CODEX_TASK_PROMPT.md): paste into first Codex task.

## First Codex actions (in order)

- `git status --short` and `git switch -c codex/swap-integration` (or a unique branch if that name exists). Inspect actual branch HEAD and installed local sources rather than assuming older chat snapshots are complete.
- Read latest `hardware/ac791n/tools` build scripts, `scripts/run-stagea{m,n,o,p,q,r,s}-macos.sh` if present, `hardware/ac791n/project` and `companion` files; confirm which stage ZIP changes made it into Git. Stage AS was supplied via unzip and may be on the owner's machine before the push.
- Run **read-only** baseline tests and authentic linker build on Mac; capture failures. Keep the current FM-1 physically untouched.
- Trace FM-1_793 (known boots) vs FM-1_795/_796 (repartitioned) linker, boot/XIP and JLFS semantics. The 2026-10-29 Stage AS structural test only proved the layouts differ, not why the newer one failed. Correct the root cause with evidence; don't assume restoring a CRC alone fixes it.
- Then integrate **functional** live swapping, one verified capability at a time in the same coherent branch, beginning with verified Sample A, and build out B/C, drum pads, `.syx` and bass. Add real Companion UI controls on existing UI, not a redesign.
- Create a read-only cleanup inventory and archive plan in parallel; don't delete historical files until dependencies and recovery provenance are protected.

## What this handover is and is not

This is a **source-oriented handover**, not an approved flash image, firmware patch, certificate of flash-region ownership or device-side backup. It does **not** package binary firmware or user audio. Stages reported as passing were host tests or prior user hardware observations as marked. Ask owner explicitly before any physical flash test.

A useful read-only inventory utility is `python3 scripts/codex-repo-inventory.py`, generating a summary and optional JSON report. It does not change files.
