# B172 — Native FM821 restore reply-code sharing, REVIEW ONLY

## Owner B171 binary evidence, 19 November 2026
Independent inspection of the owner's uploaded B170 + B171 *actual PI32V2 linked* ELF/BIN/JSON archives:
- B170 linked app **349,568 B**, .text 0x52A60 B, .ram_text **10,572 B**, RAM free **10,528 B**, BBD1 gap **2,400 B**.
- B171 linked app **348,992 B**, .text 0x52820 B, same .ram_text **10,572 B**, RAM free **10,528 B**, BBD1 gap **2,976 B**.
- Confirmed **576 B** native saving from the first optimisation. Existing **4,096 B** protected drum-bank gap still lacks **1,120 B**; hard RAM reserve stays 3,072 B.
- B170→B171 ELF function-size decreases: `b126_usb_service` 2512→2298 (−214), `stagebi_usb_service` 1394→1192 (−202), `bk11j_usb_service` 856→692 (−164), `b170_usb_service` 1342→1268 (−74). Out-of-line helper growth offsets some reductions. The linked B171 ELF SHA-256 is `953ff68b20e8acfc9899927d6a1655360364852cd53036b6d47d1150d59240ab`.
- No change in `.ram_text`, `.data`, or `.bss` sizes between B170 and B171.

## B172 experimental source change
A separate branch from B171; leaves **all B170/B171 source modules untouched**. New shadow adapter files:
- `beta172_restore_shared.h` includes exact B171 BEGIN CRC + physical-chord permission helper, then adds **one out-of-line, noinline, fail-closed post-reply observer** for all USB03 A/B/C, USB04 DX7/Bass, and USB05 drums.
- `beta172_{abc,dx7,drum}_restore_service.c` call the existing original bank/flash receivers first and then share the device-observed commit, readback, activity, invalid ACK and abort transitions. They retain their original physical NOR operations/backup CRC and bank-target checks.
- `beta172_restore_auth_service.c` is byte-identical to B171 except the new shared header include and experimental marker. Real HOME+SELECT ARM and full USB06 protocol are unchanged.
- DX7's VERIFY/ABORT/READ_END **non-BEGIN opcode decoding** is explicitly preserved after its receiver; do not drop this when refactoring.
- `scripts/beta172_fm821_restore_lease_reply_review.py` selects these isolated variants and reuses B170/B171's SHA-locked real FM821/B164 C ancestry, exact four source reversibility gates, protected audio/Timer5 symbol/section checks, genuine owner-Mac JieLi linker and **unchanged** RAM and 4KiB BBD1 hard gates.
- New host-compiled C state-machine regression tests exercise ABC readback slot mismatch, DX7 verification/error/abort, drum READ progress, nonce mismatch and fail-closed transitions.

**No claim of sufficient savings until the owner's real native link reports actual B172 application bytes.** Unlike the previous 576 B result, the new B172 size is not yet measured. The scope is NOT to alter the audio engine, original flash bank, old project/backup format, drum sample data or Companion.

## Mac review commands (no device actions)
```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b172-lease-reply-code-sharing
# If branch already exists locally:
# git switch feature/fm821-b172-lease-reply-code-sharing
# git pull --ff-only origin feature/fm821-b172-lease-reply-code-sharing

python3 -m unittest discover -s tests/beta124 -p 'test_beta172_restore_reply_size.py' -q
python3 scripts/beta172_fm821_restore_lease_reply_review.py --source-only
python3 scripts/beta172_fm821_restore_lease_reply_review.py --link-review
```

If both resource gates PASS, upload the content-addressed `Beta172_FM821_Reply_Native_Link_REVIEW_ONLY.zip` inside `hardware/ac791n/build/beta172_fm821_lease_reply_review/source-*/`. This is **not** a flashable firmware package.

If the RAM or BBD1 budget gate fails, the inherited B170 native budget assessor prints the exact deficits and retains `Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip` under the *B172* source folder. The inherited `B170 NATIVE MEMORY` prefix does not mean the B170 code was rebuilt. Upload the diagnostic ZIP; never change the hard limits to force success.

## Remaining release blockers
Even if a future size target succeeds: this is a destructive, one-copy NOR protocol. On-device clear batch consent, real Companion 1.3.12 scheduler, capability/identity binding, interrupted-write recovery and independent FWSC/rollback audit still have to pass before asking the owner for firmware trial approval. The physically working FM821/Companion 1.3.11 must stay installed.


## Actual owner B172 Mac-native diagnostic — 19 November 2026

Owner uploaded the B172 failed-budget ZIP with source, linked BIN, ELF and the original fail-closed receipt. Independent local ELF32 and SHA-256 validation found:

| Resource | B170 | B171 | B172 |
| --- | ---: | ---: | ---: |
| App length | 349,568 B | 348,992 B | **348,752 B** |
| App-to-BBD1 gap | 2,400 B | 2,976 B | **3,216 B** |
| Shortfall to hard 4,096 B reserve | 1,696 B | 1,120 B | **880 B** |
| Free static RAM | 10,528 B | 10,528 B | **10,528 B** |
| .ram_text | 10,572 B | 10,572 B | **10,572 B** |
| .data / .bss | 468 / 87,296 B | 468 / 87,296 B | **468 / 87,296 B** |

B172's linked source SHA-256 `39ea88d9cfffdc2f925237dbde292ae7e42a6b432073e5b5c1d9ede94f8a7643`, linked native BIN SHA-256 `0c242939bfa7df01d91fad4b69505f59e89b6fab7d48f6a3a77f2e207ac65278`, linked ELF SHA-256 `d2756f63bb64a88bb057e32e63f312c4ec9d896e2fcdb6027a3682b0c429ccba`. FM-1_994 dual identity markers and unique B172 USB06 marker present in the native app.

B171 → B172 linked C function sizes: A/B/C `stagebi_usb_service` 1,192→1,030 B; DX7 `bk11j_usb_service` 692→550 B; drums `b126_usb_service` 2,298→2,246 B. Shared `b172_note_reply` is 302 B; previously separate `b170_observe_commit` 100 B and `b170_observe_readback` 86 B are inlined/absorbed into the shared receiver, **net application reduction 240 B**. `b170_usb_service` stayed 1,268 B, and `bb_fm_render` stayed 4,492 B.

**Result: genuine Mac link completed, budget gate failed closed, NO FWSC, NO FLASH, 880 B remaining.** The existing 4 KB reserve must not be reduced. Next targeted study should inspect the unchanged 1,268-byte USB06 receiver and remaining non-critical lease framing overhead while preserving all ACK/CRC, consent, timeout and NOR protections; no further saving is yet claimed.
