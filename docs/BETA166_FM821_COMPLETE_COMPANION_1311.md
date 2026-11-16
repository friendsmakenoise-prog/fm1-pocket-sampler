# Beta166 — Separate COMPLETE FM821 Companion 1.3.11 (review / installer)

**Physical hardware is currently FM820**, while FM821 Beta165 is an **offline-reviewed, NOT FLASH-APPROVED** candidate. The owner requested a new full Mac Companion. No firmware or hardware writes occur in this stage.

## Source provenance and branch integration

B166 branches from B165 exact-parent firmware package and integrates B161's complete FM820 1.3.10 app-installer source chain. This matters: the firmware B165 branch lacked the independently verified B160 Companion scripts, so copying just the B160 top-level installer would have made a broken checkout. The integration commit adds the missing B137/B143/B149/B150/B151/B154/B157/B160 installer modules, tests and two complete Companion runtime source modules, while preserving B165's newer firmware/ELF tooling and unchanged shared content.

**Known-good installed Mac application (source):**

    ~/Applications/B-Boy Companion Beta 1.3.10 FM820 Complete.app

**New separate application (destination, never overwrite):**

    ~/Applications/B-Boy Companion Beta 1.3.11 FM821 Complete.app

New bundle suffix `.fm821complete1311`, new resource folder `fm821_verified`, isolated drum receipts `Beta166_FM821_Drum_Backups`. Only owner-installed 1.3.10 full app is cloned; old applications, backs-ups and ZIP archives remain intact.

**Firmwares:** FM820 source SHA `3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5`. FM821 B165 new reviewed FWSC SHA `3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2`, exactly 699,956 bytes, actual B164 Mac-linked native SHA `23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d`, 345,904 bytes and 6,064 B BBD1 gap. Original BBD1 bank SHA `93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`.

The installer checks original FM820 complete app's own bundled reviewed firmware, current FWSC hash/size, re-parses UFW, checks 16 drums, app retagging, JLFS CRC/geometry and **reconstructs the entire new FM821 FWSC from the original FM820 firmware with only the allowed app and checksum changes** (using the already independently audited pure B165 packaging function) before cloning.

## What retains all the existing features

The existing B160 PATCHED, LIVE and REQUIRED module sets are reused exactly. All 40+ full runtime Python modules AST-parsed. All modules not in the explicit source-patch contract must be byte-identical between 1.3.10 and 1.3.11. Active writer identity gates, drum firmware SHA, NOR consent string, BBD1 original ROM hash, UI/readback, session receipts, Profiles, A/B/C batch, DX7/Bass, 16 drums, Project `.bboyproj` RAM transport, recorder, Quick Compare and portable archive UI are validated.

Older backup/library readers support FM816–FM820 **offline** and create new current FM821 profiles. The prior FM817–FM820 embedded FWSC rollback resources are compared byte-for-byte during install/verification; inherited FM816 data also remains part of the full copied app. **Historical identities are never added to the FM821 live writer acceptance list.** FM821 writes still require confirmed correct device identity and explicit original writer consent; a physical FM820 will not accept FM821 write operations.

Old installed 1.3.10 is never modified or deleted. The new app is built in a unique temp directory under ~/Applications, signed with the same inherited native Mac signer, verified, and atomically renamed only when the final path is free. Do not bypass STOP on missing full runtime, source-version drift, firmware SHA mismatch, duplicate destination or code-signing failure.

## Offline tests and install (NO FIRMWARE FLASH)

On your Mac (preserve your ignored build products, stock firmware, original project/audio archives):

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b166-complete-companion-v1311

First reconstruct B165 image from SHA-pinned FM820 parent and your genuine B164 native Mac build. This never flashes:

    python3 scripts/beta165_fm821_reviewed_package.py --package-review-only

If the B159 FM820 image is not found automatically, do not substitute a random firmware; give the script its exact path from the installed complete 1.3.10 app via `--parent-fwsc`. `python3 -c 'import sys;sys.path.insert(0,"scripts");import install_beta160_fm820_complete_companion_v1310 as b;print(b.resource_path(b.DEST))'` prints the authenticated known location. SHA guard remains mandatory.

Then run host tests and the full Companion preflight, install into a separate app bundle and verify:

    python3 -m unittest discover -s tests/beta124 \
      -p 'test_beta166_fm821_complete_companion_v1311.py' -q && \
    python3 scripts/install_beta166_fm821_complete_companion_v1311.py --check && \
    python3 scripts/install_beta166_fm821_complete_companion_v1311.py --install && \
    python3 scripts/install_beta166_fm821_complete_companion_v1311.py --check

Do NOT run the `--install` line if `--check` fails or the existing app was unexpectedly changed. The install operation copies/signs the **Mac app only**; it never contacts the instrument or launches M-UPGRADE. If destination app already exists, `--check` verifies it; installer must never overwrite it.

## Release/test boundaries

- New 1.3.11 can be used to inspect the UI without a connected FM-1 and to browse prior libraries; its live-writer capability is only intended for an FM821 physical trial *after* independent approval.
- Host source tests or Mac app signing are NOT validation of live USB/MIDI on FM821.
- Firmware FM821 B165 remains `REVIEW_ONLY_DO_NOT_FLASH` and packaging CI/ELF correctness does not prove on-device FMUS reductions.
- Before any future physical firmware trial, confirm restored full sound/project backup, FM820 rollback image/Companion, exact firmware SHA, stable USB updater, no active transport/recording, and explicit owner approval for the specific image. FM821 sound/sidechain CPU performance must then be measured against the earlier 3,150us isolated and 5,721–6,040us busy FM820 readings.
- Preserve all FM819/FM820 versions and archive access. No device/flash action occurs from B166 itself.

**Status: separate COMPLETE Companion source and host tests; owner Mac installed-app preflight pending.**
