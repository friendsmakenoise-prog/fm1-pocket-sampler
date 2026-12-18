# B297 — FM856 hardware-trial backup readiness (read-only)

**18 December 2026.** The exact FM856 package has passed the independent B296 FWSC audit and Companion 0.3.32 host tests. The next prerequisite is a **fresh, validated complete project backup from the currently installed FM855**. B297 is NOT firmware packaging, flashing, a backup transfer, a physical reset fix, or approval.

## Accepted uploaded B296 evidence

Archive: \`B296_FM856_INDEPENDENT_FWSC_COMPANION_AUDIT_REVIEW_ONLY.zip\` SHA-256 \`d407bd59abec061d5bb5dce5650453ed50679649364551413f506008a301b1a4\`, 2,416 bytes; three unique ZIP members, ZIP CRC PASS. The 2,767-byte raw Companion TAP log has SHA-256 \`1d8a4c856b0420488e9cafaa8832738ebb85c4ffbf7640afdd5104f0663e98a3\` matching receipt.

- Receipt status \`PASS B296 INDEPENDENT FM856 FWSC AND COMPANION HOST REVIEW - NO FLASH\`, \`guards_pass:true\`, \`companion_host_tests_passed:true\`, Node 15/15 tests passed, return code 0.
- Exactly three negative FWSC mutations (outer identity, UFW header and flash payload) were rejected.
- Candidate FM856 FWSC SHA-256 \`178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc\` (699,956 B), from previously uploaded B295 archive. Independent B295 SHA verified: \`384cb46efeb810c3d30d0d8dd946d0f8a666e2b9f8a01a5349c3517e76548f71\`. Exact FM854 rollback SHA \`6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf\`.
- B296 independent checks: full package UFW/JLFS CRC and AC791N identity, 172,738 changed plaintext bytes only within new B290 native code prefix and JLFS CRC/header, both identity markers correct, protected factory bank, app suffix, nonapp JLFS rows, boot/preflash, seven non-flash UFW members byte-identical to FM854 rollback.
- B296 explicitly says \`flash_approved:false\`, \`device_access:false\`, \`live_device_storage_read_back:false\`, \`physical_companion_restore_proven:false\`, \`hardware_1ms_5ms_audio_deadlines_proven:false\`, \`idle_reset_fixed:false\`. Do not misrepresent acceptance as current device backup or hardware stability proof.

**A B296 PASS validates the offline package and host-side Companion.** It does not guarantee existing FM855 sound-bank persistence during a firmware update, or that FM856 performs more efficiently under physical load. The B290 application remains an FM846-source native rebuild with two rebased overlays, not a byte-preserving patch of installed FM855. The owner's intermittent long-idle and STOP/SAVE/reset observations remain unresolved.

## B297 backup-check stage

The B297 script imports the **existing** \`web/archive.mjs\` complete-project inspector rather than creating a new archive format. The owner should first use the existing B-Boy Web Companion to make a fresh complete project on the **currently running FM-1_855** while transport is stopped and stable. A complete project includes:
- song \`.bboyproj\` (valid nested BBP1/CRC),
- A/B/C μ-law sound banks (76,800 bytes each),
- DX7/Bass bank (8,192 bytes),
- 16 drum pad backup components \`drums_raw_encrypted.bin\`, \`drums.bbd1\` and \`drums.bbdk\`.

The current Companion \`inspectProject\` checks the outer \`BBOY_PROJECT_V2\` archive, exact member roster, SHA-256 manifests, captured source identity, project pairing metadata, nested song record/CRC, all sound-bank content and components. The B297 CLI requires \`result.kind === "Complete project"\` and \`result.identity === "FM-1_855"\`; a song-only project, a sample-bank-only backup, a stale FM854 archive or an FM856 archive **must fail closed**. It prints SHA-256 and sizes, with no private raw audio.

**Still not proved by offline validation:** backup recency, equality to the *currently attached* FM855 after the capture, a second copy, restoration to FM856 and power-cycle persistence. No tool can silently certify those from a local file.

## Mac instructions

On the currently installed FM855, launch the existing complete Companion (if not running already):

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    bash scripts/start-bboy-companion-fm855.sh

Open \`http://localhost:8765/\` in Chrome or Edge, connect/identify exact \`FM-1_855\`, stop playback, choose a library folder, and select **Projects → Save complete project** for the current song and sound banks. Ensure its backup/manifest reads succeed; keep an independent copy outside the repository. Existing saved project files can also be tested, but only a *fresh* complete archive constitutes relevant hardware-trial protection.

On the B297 branch (after safely stopping the web server / not while writing backups):

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b297-fm856-owner-backup-readiness
    node --test web/tests/fm856-preflash-backup.test.mjs web/tests/fm856-candidate-readiness.test.mjs web/tests/fm855-owner-trial.test.mjs web/tests/protocol.test.mjs

Then run the **read-only**, standalone file validator with the owner's actual archive path (replace the example string with an existing file path):

    node scripts/beta297_fm856_complete_backup_check.mjs "/absolute/path/to/Complete Project.bboyproj"

Optional for sharing **only diagnostic hashes** rather than private music:

    node scripts/beta297_fm856_complete_backup_check.mjs "/absolute/path/to/Complete Project.bboyproj" > "$HOME/Desktop/B297_FM855_BACKUP_CHECK.txt"

Do not send the full project ZIP to GitHub or attach it to issue/PR discussions unless intentionally chosen. Never flash a firmware simply because this checker says PASS.

## Then the owner-controlled FM856 hardware trial decision

If B297 validates a fresh backup and a second copy is retained, present the exact FM856 candidate SHA-256 and FM854 rollback SHA-256 for separate owner acceptance. The firmware should remain uninstalled until the owner **explicitly approves this exact FM856 SHA**, understanding that CPU1 timing, FM855 feature parity, current sound/project preservation and intermittent resets are unproved.

A cautious owner-approved trial would begin with stable USB/power and a disposable project, verify fresh boot and exact identity, then compare 4/16 drum density and seven synth voices, filter, delay and known overloaded project FMUS/TOT/LATE/FLIP with installed FM855. Stop on reset, distortion, content loss or errors; retain rollback and prior backup. This document does not authorise flash or guarantee recovery.
