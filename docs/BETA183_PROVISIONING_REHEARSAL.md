# B183 custom bank provisioning and rollback rehearsal
Native link PASS: 159728 bytes, 188144 bytes usable above reserve. This stage uses the exact SHA-pinned B165 FM821 package, all five independently audited combined B183 native members, and an explicitly owner-selected B179–B182 sound snapshot. Reuse original snapshot SHA/CRC and 16-pad checks. Rehearse BOTH new app and original FM821 app with the exact captured custom BBD1, without calling a writer or changing the archive. Preserve boot, CFG, app-tail remainder and seven other UFW members; recompute both JLFS CRCs and round-trip encrypted UFW in memory, including equality to captured raw encrypted BBD1. Only digests and report printed. Same FM821 identity used for rehearsal only; no new release ID, no FWSC output. Backup ABC/DX7/Bass validated but not placed into VM/NOR by this stage. Project/FX, live VM preservation and independent recovery remain unresolved. Do not repeat M-Flasher without new evidence; owner nonstandard bootloader previously refused that route. Original known-good package is not proof of independent recovery.
Mac:
```
python3 -m unittest discover -s tests/beta124 -p 'test_beta183*.py' -q
python3 scripts/beta183_fm821_provisioning_rehearsal.py --discover
```
Choose the most recent intended sound snapshot from the numbered list. If outside the discovery roots, use --snapshot "/exact/backup/snapshot/folder". Optional --parent-fwsc and --native accept exact original files only. No new package or device operation is permitted. Physical proof remains gated on separate verified recovery route and approval.
