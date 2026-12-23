# B315 — FM858 owner-visible CPU0 TIMER, offline FWSC wrapper review

**Date:** 23 December 2026  
**Branch:** `feature/b315-fm858-telemetry-fwsc-review`  
**Status:** B314 offline performance readout PASS. B315 FWSC packaging implementation is **source-only pending an exact owner input run**, then independent binary audit. **This is NOT a hardware-flash approval.**

## Objective

Finish the firmware packaging work **before** an explicitly authorised physical FM-1 timing experiment. No automatic or accidental device transfer is allowed.

B314 is a complete independent offline acceptance: 9/9 native dual-core emulator scenarios; 45/45 hash parity directly compared to B308 and B313; nine original native hook patches; byte-identical parent/CPU1 mailbox 64-byte geometry; 20-byte transport ABI; 5,856 bytes of native static RAM; `C0PK` raw first-FM-voice TIMER peak on Synth → Performance while preserving FMUS and TOT/LATE/FLIP. No physical timing or sample C distortion improvement is asserted.

## Why a new FM858 identity

The installed production/tested device is **FM857**. The proposed telemetry firmware must identify as **`FM-1_858`**, distinct from FM857 so Companion and backups can distinguish it. Never silently keep `FM-1_857` for a different app. **Companion Web 0.3.35 has not yet been independently cleared for FM858**; B315 records this as a blocking gate for any future hardware trial. A separate Companion compatibility update and end-to-end backup/restore verification are required.

## Exact immutable source inputs

| Source | SHA-256 | Gate |
| --- | --- | --- |
| Owner B314 ZIP `B314_OWNER_VISIBLE_TIMER_NATIVE_EMULATOR_REVIEW_ONLY.zip` | `cf02b5b73a1d80ef832093848df5445fadf68923ba689aa9f1148777eae2784e` | 9/9 emulator receipt and 9 call sites |
| B314 native program (`FM-1_994` placeholders) | `31fdf5640117b1aa5291557f23225e924649eb8f97b058580c4f26c755e451ca` | Exactly 185,368 bytes, two unique 8-byte labels |
| Historically accepted B304 FM857 candidate ZIP | `e5882a3896187f5b31af5fa562f99321c61a53298227abaa33dc1e41430afd48` | Contains previous exact firmware and historical rollback |
| Independently audited FM857 FWSC (B305) | `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2` | Exact 699,956 bytes |
| Historical FM854 rollback FWSC | `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf` | Separate, historical program fallback; not a project backup |
| B313 parent source program | `e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e` | Byte-for-byte native CPU0/CPU1 parent |

Use `scripts/beta315_fm858_timer_fwsc_candidate_review.py`, not M-UPGRADE. The runner searches existing Mac build folders and Downloads for SHA-pinned ZIPs, or accepts `--b314-zip /exact/file.zip` and `--b304-zip /exact/file.zip`.

## Safe Mac **offline** staging

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b315-fm858-telemetry-fwsc-review 2>/dev/null || git switch --track origin/feature/b315-fm858-telemetry-fwsc-review
git pull --ff-only origin feature/b315-fm858-telemetry-fwsc-review
python3 -m py_compile scripts/beta315_fm858_timer_fwsc_candidate_review.py && python3 -m unittest discover -s tests -p 'test_beta315*.py' -q && python3 scripts/beta315_fm858_timer_fwsc_candidate_review.py
```

Expected review artifact:

`B315_FM858_TIMER_DIAGNOSTIC_FWSC_CANDIDATE_REVIEW_ONLY.zip`

If prerequisites are missing or any CRC/structural gate fails, the runner returns **STOP**, emits a receipt and traceback, and generates **no candidate FWSC**. The ZIP itself remains usable to diagnose the STOP.

## Immutable flash preservation gates

B315 authenticates and decrypts the **exact saved FM857 firmware**, not the older FM854 rollback wrapper. It decodes all eight UFW entries, original 7 JLFS rows and app/area CRCs. The new 185,368-byte B314 program extends FM857's 185,180-byte program by **188 bytes** into the original application suffix; **all 188 must be `0xff`** or the build refuses to overwrite it. No arbitrary "find free space" or audio feature removals.

It replaces *exactly two* `FM-1_994` markers with `FM-1_858` and updates only the application code prefix and the two required JLFS app/area header CRCs. The pre-app boot region, all seven nonflash UFW members, other five JLFS descriptors, CFG, VM, PRCT, BTIF, USR, the old code suffix and all protected sample/sound-bank sectors remain byte-identical **relative to the exact supplied FM857 firmware file**. The valid FWSC is reopened and independently checked with B294 SFC/JLFS decoder. The first protected bank is still **166,600 bytes beyond** the candidate program.

**Critical warning:** saved FM857 firmware bytes are NOT proven identical to **current physical FM857 custom NOR banks/journal**. The owner has since restored/edited Sample C. A firmware wrapper test cannot guarantee that the current project, DX7 banks, drum kits or A/B/C NOR samples survive the updater's flash behaviour. This is why the B315 candidate remains `DO_NOT_FLASH` until current-banks readback, independent complete-project/sound backups and rollback have been verified.

## Still blocking any hardware trial

1. **B315 owner archive:** explicit package PASS with exact FM858 FWSC SHA and independent B316 read-only binary audit (outer UFW/JLFS/SFC all CRCs, protected bytes and independent segment comparison), including three negative mutation tests.
2. **Companion:** independently validate FM858 identity support, all three sample banks, DX7/Bass/drum banks, complete-project upload/download with correct restore/backup behaviour, compatible with the original Companion Web port 8765.
3. **Current unit backup:** two independent whole-project captures, every custom NOR region and sound, and physical readback vs exact SHAs where possible. Verify the exact saved **FM857** firmware file and historical **FM854** rollback exist. Make an explicit recovery plan for firmware and separate mutable audio banks.
4. **Hardware consent:** owner explicitly approves one immutable, independently verified `FM-1_858` FWSC SHA before any actual flash. Respect VM/journal overlap and stop conditions. No automatic firmware installation.
5. **Physical baseline:** match FM857's loaded busy project on Sample C muted/unmuted, low/original summed gains, Legacy/other filters, and manual drum retriggers. Record `C0PK`, FMUS/TOT/LATE/FLIP and audible crackling/distortion. Distinguish amplitude clipping from missed deadlines; extra two-voice scheduling remains **OFF** (WCET=0).

B315 is a **review-only packaging step**, not an instruction to install anything.
