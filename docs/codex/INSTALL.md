FM-1 B-BOY EDITION — CODEX HANDOVER, 29 OCTOBER 2026

PURPOSE
This ZIP unpacks relative paths directly into the repo
~/Documents/GitHub/fm1-pocket-sampler

It contains ONLY documentation and a read-only inventory helper.
It contains NO firmware binary, NO hardware writes, NO deletion script.

CONTENTS
AGENTS.md                                 Root rules for Codex
docs/codex/INSTALL.md                     This file

docs/codex/START_HERE.md                  Reading order and first actions
docs/codex/ENGINEERING_HANDOVER.md         Full project handover
docs/codex/ACCEPTANCE_TESTS.md            Definition of functional/hardware acceptance
docs/codex/REPOSITORY_CLEANUP_PLAN.md     Safety-first decluttering plan
docs/codex/CODEX_TASK_PROMPT.md           First prompt to paste into Codex
scripts/codex-repo-inventory.py           Read-only repo statistics

INSTALL (run in Mac Terminal):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Codex_Complete_Handover_2026-10-29.zip
git status --short
git add AGENTS.md docs/codex scripts/codex-repo-inventory.py && git commit -m "docs: add Codex FM-1 handover and safe cleanup plan" && git push

If git status shows other unrelated changes, these git add paths are intentional
and will not stage unrelated modifications. Check before committing.
If pushing fails or a new branch is preferable, resolve Git state first.

Open your repo folder in Codex, ask it to read AGENTS.md and docs/codex,
then paste docs/codex/CODEX_TASK_PROMPT.md as the starting task.

IMPORTANT: FM-1_793 is currently the working device firmware.
FM-1_795 failed to boot. FM-1_796 and later builds are NOT FOR FLASH
until separately approved and physically validated.
