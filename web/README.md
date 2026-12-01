# B-Boy Companion Web — development preview 0.1

Working baseline: FM823 and Companion 1.3.22 B194, owner reports a successful sample restore in less than a minute on 29 Nov 2026. Baseline commit 8b93c0acbb1ba189ecc968175fe50e6fb4771c1e remains unchanged on the existing branch.

Local browser preview (no deployment): from repo root run
```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory web
```
Open http://localhost:8765 in Chrome or Edge desktop. Close the Python Companion. Connect with explicit MIDI permission and matching input/output, then check sound-bank checksums. No write-capable MIDI requests are implemented. Event-driven, one outstanding request, no automatic retry. Actual Web MIDI delivery and compatibility on Windows/Linux still require verification.

Library migration: `python3 scripts/bboy_library_migrate.py` scans the known backup roots if present. Repeat `--source PATH` for other roots. Add `--copy` to create a new ~/Documents/B-Boy Library. All regular files and original directory structure are preserved under Legacy Imports; convenience copies of unique complete/song project archives, kits and firmware are listed in their respective folders. Content hashes checked on copy, not a semantic verification of every legacy archive. No old folder deletion, no symlink following, no overwrites. Index records duplicates and original source paths. User should inspect skipped entries and verify key archives before deleting anything. Never commit the private library or index.

Next: share one event-driven transport, verified ZIP/project/profile reader, B194 equivalent selective restoration (one CRC-verified backup + guarded write + device CRC), full independent audit as advanced option, sample editor, kit/DX7 tools, project capture and persistent user-selected library. Keep Python recovery available until hardware parity is demonstrated. Browser local files never uploaded; no analytics or external scripts. No public deploy until licensing, private assets, and recovery procedures are reviewed. GitHub Pages may require separate public sanitized repository or appropriate plan/access settings; do not change repository visibility.
