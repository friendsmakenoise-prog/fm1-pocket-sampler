# B296 — Independent packaged FM856 binary and Companion regression acceptance

**18 December 2026.** B295 owner package independently inspected, B296 read-only runner staged for Mac. No new firmware; no flash, MIDI or physical USB. This is **not** approval of a hardware trial.

## Exact owner B295 upload independently checked

Uploaded file \`B295_FM856_DRUM_ONLY_FWSC_CANDIDATE_REVIEW_ONLY.zip\` SHA-256 \`384cb46efeb810c3d30d0d8dd946d0f8a666e2b9f8a01a5349c3517e76548f71\`, 1,056,683 B, ZIP CRC PASS, exactly four unique archive entries. The receipt reports \`guards_pass:true\` and \`flash_approved:false\`.

- FM856 review FWSC SHA-256 \`178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc\`, 699,956 B.
- Unmodified FM854 rollback SHA-256 \`6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf\`, 699,956 B.
- Two embedded new identity markers, both \`FM-1_856\`, along with the 20 outer interleaved identity markers \`FM-1_856\`. Exact original B290 app image after replacing the two eight-byte markers with the original placeholder must have SHA-256 \`3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304\`; full new relabelled app SHA-256 \`d95f88bbb5bd6679f4818861a86f6038bb0550c48b80cb2617f39616d8fd92a1\`.
- The complete UFW outer header and table, AC791N target, 8 entries, 0x93000-byte carried flash.bin, OTA and tail CRCs decode/verify. All **seven non-flash entries byte-identical** to FM854 (including \`USR\`, \`isd_config.ini\`, \`ota.bin\`, \`tail.bin\`).
- Independent SFC decrypt of old/new \`flash.bin\`, JLFS directory rows and content CRCs. **172,738 changed plaintext bytes total**, strictly within original JLFS app-area/app CRC/header bytes at \`0x4000–0x4003\` and \`0x4020–0x4023\`, or first 185,148 bytes of code at physical \`0x4120\`. All original code bytes after the new program, the factory bank from \`0x5A000\` onward, original boot/preflash, config and five protected JLFS directory rows are unchanged.
- \`app.bin\` slot 581,564 B; remaining after new native program 396,416 B. Physical start of new code \`0x4120\`, nominal separation between code end and protected bank \`0x5A000\` is 166,820 B.
- Manufacturer \`VM\` JLFS descriptor \`0x93000..0xE8FFF\` includes experimental B-Boy journal \`0xA0000..0xA3FFF\`. The firmware package's \`flash.bin\` **ends before** the VM region, which is *not proof of updater safety, current-device NOR contents or physical journal ownership*.

**Engineering distinction:** The new image is a full native rebuild from an earlier FM846-source base with rebased automation/filter and CPU0-synth/CPU1-drums. These 172,738 code/CRC differences are far beyond a nine-call patch of installed FM855. Native and bounded emulator correctness have passed, but physical deadline, current on-device feature equivalence, idling stability and recovery have **not**.

## B296 runner (new independent code path)

B296 accepts **only** the byte-exact uploaded B295 ZIP and its two included FWSC members. It has a standalone UFW header/member parser, SFC decoder, JLFS CRC checker and protected-region diff guard, not an import of the B295 package builder. It checks candidate→B290 native SHA after restoring exactly two placeholder identities; independently validates the 172,738 change mask; and tests that three deliberate malformed FWSC mutations (identity, UFW header, encrypted flash payload) are rejected.

Separately, it runs Node.js host tests against the updated **existing** Web Companion 0.3.32:

    web/tests/fm856-candidate-readiness.test.mjs
    web/tests/fm855-owner-trial.test.mjs
    web/tests/protocol.test.mjs
    web/tests/gate-stretch.test.mjs

These test exact FM856 allowlisting, continuing FM855 handling, bank/synth/drum gate selection, accepted slice-mode formats, and refusal of unknown identities and FM831-exclusive slice gates. **Host tests cannot prove physical Web MIDI timing or restore compatibility** until a backed-up experimental device has been examined.

The output ZIP includes \`receipt.json\`, \`READ_ONLY.txt\`, and \`companion_node_tests.log\` on full execution, or \`error_traceback.txt\` on STOP. It does not copy, emit or install FWSC firmware.

## Mac commands

The owner is on B295 at the previous turn. Check changes before switching; preserve untracked fixture folders:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b296-independent-fm856-package-companion-review

    python3 -m py_compile scripts/beta296_independent_fm856_fwsc_companion_audit.py
    python3 -m unittest discover -s tests -p 'test_beta296*.py' -q
    python3 scripts/beta296_independent_fm856_fwsc_companion_audit.py

If the branch already exists locally, switch and pull \`--ff-only\` rather than using \`--track\` again. The runner searches \`hardware/ac791n/build/B295_FM856_REVIEW_*/\`, the build root and Downloads for the exact accepted B295 ZIP. An explicit \`--package /absolute/path/B295...zip\` option exists for a non-standard folder; still requires the exact file SHA-256. A \`--package-only\` audit is possible without Node.js but is **not the complete Companion-checked gate**.

Upload \`B296_FM856_INDEPENDENT_FWSC_COMPANION_AUDIT_REVIEW_ONLY.zip\` whether it prints PASS or STOP. **Do not flash** \`FM856_B295_DRUM_ONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc\`.

## Before any future real-world test

1. Independently review the B296 output; preserve immutable exact FM856 candidate SHA-256 and FM854 rollback SHA-256 above. No substituted firmware allowed.
2. Verify complete existing FM855 project and sound A/B/C, DX7/Bass bank and 16 pad backups in Companion; verify backup/restore on a disposable project before considering an updater. Source-format validity alone does not demonstrate that the currently installed device data matches the FM854 rollback factory bank.
3. Confirm physical current installed baseline audio and reason/footer, CPU1/CPU0 timing and overload under a matched user project. Do not treat B292's 128 silent ACKs as physical 1ms/5ms proof.
4. Review manufacturer VM vs experimental journal overlap, on-device flash ownership/preservation, post-FLASH CPU1 reactivation, and intermittent STOP/SAVE/idle reset risks. No root cause or physical fix is proven.
5. Only after independent evidence and risk review may the owner **explicitly approve one exact candidate FWSC SHA-256** for a carefully controlled experiment; approval for installed FM855 did not automatically transfer to FM856.

No new DSP features, no intentional reduction of voices, no change to sound/project format and no Companion feature removal are authorised by this audit.
