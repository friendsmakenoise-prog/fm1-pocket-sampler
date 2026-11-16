# Beta165 — FM821 SHA-pinned reviewed firmware package, NOT FLASH-APPROVED

**16 November 2026. Current physical FM-1 firmware: FM820.** No hardware action performed.

## Real owner native linked inputs and independent audits

- B162 FM821 DSP pilot and B164 exact drum velocity optimisation were compiled with the user's real Mac PI32v2 toolchain.
- Owner-uploaded B164 source/native/ELF ZIP SHA: `22381d1c22ef13361737aeb2b8b3e1398e2297a09bd649a10e9cbed9c97fff9f`.
- Independent B164 native source/ELF/linked binary read-only review: **52/52 checks PASS**, including exact B162 source reversal and native `.text`+`.ram_text`+`.data` byte equality.
- Original B162 source SHA `772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e`, FM820 owner physical source SHA `a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e`.
- Current B164 linked C SHA `37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12`.
- B164 linked native SHA `23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d`, **345,904 bytes**.
- B164 genuine Mac ELF SHA `1ee16958b668384dce405bf01cfdc5dc3d6da2769875c3afea9976c78367d4fe`.
- Free static RAM 10,800 B; native-to-original-BBD1 drum bank 6,064 B; Timer5 and input scanner `.ram_text` unchanged at 10,572 B; B163 relocation error absent because renderer stays in XIP flash.

## Exact parent and offline new review image

From physical FM820/Complete Companion 1.3.10 verified B159 FWSC:

    Parent FM820 fwsc SHA256:
    3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5

and the B164 native binary above, we reconstructed the original eight-member AC791N UFW firmware: only the old FM820 native app plus the FF pad within `[0x4120, 0x5A000)` becomes the new `FM-1_821` retagged native; exactly two 8-byte product identities changed; only the two necessary JLFS checksum/header CRC rows at 0x4020 and 0x4000 were updated; outer flash UFW wrapper CRC/identity updated.

    Candidate FM821 review-only SHA256:
    3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2
    FWSC size: 699,956 bytes

The reconstructed firmware was parsed again, decrypted, verified against the exact intended plaintext and confirmed to retain **all seven other UFW members byte-for-byte**. The complete original 16-pad BBD1 sample-bank SHA remains
`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`.
All plaintext flash bytes outside the app+its two CRC header pairs are identical to the known FM820 image: boot, CFG, VM, NOR sound regions, project storage, and other member data are unchanged *in the package* (the vendor updater's behaviour on physical storage is a separate hardware concern). Native app shrinks 112 bytes versus FM820; its original drum gap increases by 112 bytes.

The resulting review-only ZIP is attached to this conversation as `Beta165_FM821_Review_Only_Package.zip`. Its two payloads are the B165 `.fwsc` and the review JSON. The `.fwsc` is explicitly marked **REVIEW_ONLY_DO_NOT_FLASH**. Neither the standalone firmware nor this ZIP is an approved physical update.

## Reproducibility in the owner's Mac checkout

`scripts/beta165_fm821_reviewed_package.py` uses the exact linked B164 C+BIN+ELF+receipt from the existing ignored beta164 build and the exact FM820 B159 .fwsc retained either in the B159 build or Complete Companion 1.3.10. It rebuilds the candidate and refuses any result with different SHA from the independently prepared image above. It cannot open device connections or install firmware. CLI:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b165-review-only-fwsc-parent-splice

    python3 -m unittest discover -s tests/beta124 \
      -p 'test_beta165_fm821_reviewed_package.py' -q && \
    python3 scripts/beta165_fm821_reviewed_package.py --package-review-only

If the B159 old image isn't discoverable, explicitly pass `--parent-fwsc` with its actual verified FM820 .fwsc path; never bypass SHA checking. The script creates a content-addressed ZIP under ignored `hardware/ac791n/build/beta165_fm821_reviewed_package/` and refuses conflicts.

## Next release gates; NOT YET COMPLETE

1. New separate **COMPLETE Companion** for FM821 (rather than editing the tested FM820 1.3.10 app): update current live read/write identity, user-facing version, firmware SHA, writer consent and receipt folders; preserve FM816–FM820 offline archives; verify full project/sample/Bass/DX7/drum workflows. The existing FM820 Companion must not send writes to a hypothetical FM821.
2. Independent cross-tool full FWSC audit of this candidate plus an owner-controlled rollback/recovery plan. A valid FWSC package is **not** proof the manufacturer updater will preserve physical sound banks.
3. Only with specific owner authorisation: controlled M-UPGRADE installation of the exact SHA-pinned candidate, then FMUS peak comparison on the same busy project (delay on/off), one/two/four/six FM notes and project/sound playback. Baseline on actual FM820 was ~3,150us single note and 5,721–6,040us under full load. No CPU improvement is claimed in advance. If slower or glitchy, stop and use existing FM820 rollback process.

**Status: PACKAGED REVIEW ONLY; NOT FLASH APPROVED.** No change to physical device, Companion or project storage.
