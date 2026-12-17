# B285 — FM855 diagnostic native overlay rebase (review only)

**Source:** independently inspected owner-uploaded B284 review ZIP, SHA-256 `d9c969f871c5f5961bd5d608a5eced28c8b9e41b03bca3db0ee0ba774a0ba858`.
**Stage:** native reviewer for the FM851 automatic-core and FM854 resonant-filter overlays on a B284 diagnostic base. **No FWSC, no flash or hardware write.**

## B284 independently accepted as native base
- ZIP CRC and 50 members valid, ELF SHA `e4fa405da38b7e8447115885cdd97fccc9526c3902c9026ab0a91129b82a3b40` matches receipt.
- JieLi pi32v2 native main/transport/link completed. Native host drum test 1,280,000 output samples / 20,000 randomised blocks / 2,858 quiet fallbacks passed; 12 nonfatal compiler warnings.
- Native code `.text` 189,816 bytes; `_bss_end=0x01c1f29c`; 3,428 B free; 356 B beyond required 3,072 B minimum.
- Real native `b275_worker`, `b275_snapshot`, `b251_compute`, `b251_quiet`, `b283_note_digest` found in linked ELF. The B283 R1 `WORK/FLASH` footer source passed host syntax but **is not yet linked**.
- Exact B284 contains full FM846-derived B275 worker, not FM855 complete automatic-core/filter overlays. It has no physical pad-edge data.

## Displaced hooks in B284

Reusing B276's nine old addresses would be unsafe: e.g., prior show-normal hook at 0x0201cf1e is now at 0x0201cf22; prior flash-guard quiet call at 0x0201f112 is now at 0x0201f1aa. Verified with B284's actual `text_disassembly.txt`:

| Role | Exact B284 address |
|---|---|
| `show_normal` to `b265_prepare` | 0x0201cf22 |
| `bb_audio_service` to `b265_poll` | 0x0201b162 |
| `b251_quiet` to `b265_flash_quiet` | 0x0201f1aa |
| `b251_quiet` to `b265_audio_quiet` | 0x02000ce4 |
| Four footer text hook calls | 0x0200b8d4, 0x0200b8ea, 0x0200b900, 0x0200b914 |
| `b237_run` to `b271_filter` | 0x02001988 |

B285 reuses B276's independently audited native overlay architecture, but swaps only the exact B284 parent, audited hook addresses and the R1 diagnostic overlay source. A proposed composite binary is REVIEW ONLY and not a firmware package.

## Safe Mac commands

From a clean working tree:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b285-retirement-overlay-native-review
    python3 -m unittest discover -s tests -p 'test_beta285*.py' -q
    python3 scripts/beta285_fm855_retirement_overlay_native_review.py

If the branch already exists locally use `git switch feature/b285-retirement-overlay-native-review` followed by `git pull --ff-only origin feature/b285-retirement-overlay-native-review`. Do not discard local changes.

Prerequisites are exact prior B265 and B271 native review ZIPs, FM854 rollback firmware and B284 ZIP from the latest Mac runner; B285 checks their SHA-256. Existing JieLi Docker and native compiler required. If a fixture is missing, upload the resulting diagnostic report/console output rather than substituting a similar file.

Expected PASS only if the real target overlay linker checks no new static RAM, confirms all nine original calls and rebuilt destinations, restores the original FM851 core policy and FM854 fast filter, and maintains B284's 3,428 B RAM floor. Output: `B285_FM855_RETIREMENT_OVERLAY_NATIVE_REVIEW_ONLY.zip` from the printed UPLOAD path. Upload even on STOP.

## What B285 cannot prove

- No new owner-approved experimental image or firmware installer is generated.
- No actual first-pad retirement cause or timing is observed.
- No physical USB/sound restore confirmation, DAC/DMA deadline, CPU1 stack high water or filter performance measurement.
- No guarantee that the diagnostic has negligible time impact or that it repairs pad-trigger retirement.
- B282's six-FM versus drum/sample decision remains open.

After native rebase review, separately validate the emulated worker/pad-event lifecycle and any proposed firmware geometry/rollback before asking owner approval for a new exact-hash hardware diagnostic.
