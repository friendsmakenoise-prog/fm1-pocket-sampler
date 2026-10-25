# B-Boy Companion — FM-1_783 FX-complete Project Sync

**Status: repository-source update + installed-app fingerprint audit.** Not a rebuilt macOS `.app`. No firmware flash, no NOR writes/erases, and no USB transfer is run by this package. Do not use the old Companion to transfer projects to FM-1_783.

## What has changed

- An authenticated **FM-1_783** firmware identity is accepted by the revised source; former FM-1_751 and FM-1_752 remain available for compatible legacy projects.
- Read-only inspection distinguishes legacy **36-byte BBP1 tag 5** mixer blocks from FM-1_783 **78-byte blocks** containing 42 bytes of FX settings. These are preserved *verbatim* by the existing `.bboyproj` save/open and SysEx transfer protocol.
- Incomplete or out-of-range FM-1_783 FX blocks are refused.
- The upload path rejects FX-complete records on the older firmwares before USB BEGIN, which can invalidate the prior RAM snapshot.
- `.bboyproj` archives gain factual `fx_snapshot.in_bbp1` and `section_bytes` manifest fields; older archives without these fields still open. The existing empty `desktop_extensions.effects` placeholder is not mistaken for saved hardware FX.
- Project Sync GUI source now reports if a project contains FX and explains that FM-1_783 uses HOME → tap **SAVE**, while earlier 751/752 use REC.
- The snapshot remains **RAM-only**; power-off persistence has not been added.

## Important deployment distinction

The installed macOS Companion v0.14.29 `.app` carries its **own runtime**, and it may not be identical to the repository's original `companion/` source. The included updater is strictly pinned to the three public repository source files. It refuses a modified copy; it never guesses, forcibly overwrites, or changes an installed `.app`. A separate read-only report fingerprints the bundled `.app` modules (if present) so we can prepare an exact, safe app update next.

## Standard Mac commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Companion_FM783_FXSync_Source_Foundation.zip
python3 -m unittest discover -s tests -p 'test_companion_fm783*.py' -v
python3 scripts/report-companion-fm783-environment.py
```

Upload `hardware/ac791n/build/Companion_FM783_InstalledApp_Audit.txt` to check the installed app fingerprint and choose the safe update. **No firmware update** required from this ZIP.

To update *only* the repository's existing `companion/*.py` files later, after source tests and fingerprint checks:

```bash
python3 scripts/install-companion-fm783-projectsync.py --check
python3 scripts/install-companion-fm783-projectsync.py --apply
```

The repo update creates copies in `companion/fm783_projectsync_backup/`, but it does **not** rebuild or modify the installed app. If the pinned source fingerprints differ, the update stops without touching the files. The installed app and any user projects remain untouched by this package.

## Intended eventual physical test after macOS app update

1. Confirm FM-1_783 identity (do not work around identity gating).
2. Stop transport, release notes, HOME → tap SAVE on FM-1_783.
3. Read the snapshot to Mac; verify `.bboyproj` reports **FX captured (78 bytes)**.
4. Save a disposable test beat; change FX on the unit; reopen that archived song and send it to FM-1_783 after confirming that current RAM state can be replaced. Check the old FX values return.
5. Check a legacy 36-byte project restores with neutral FX. Do not test uploads to FM-1_781 or older with a 78-byte project.

Physical USB transfer and in-app behaviour still require real hardware testing. No claims of successful USB transfer are implied by the offline test suite.
